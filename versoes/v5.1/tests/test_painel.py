"""Painel e hooks de verdade, por HTTP: perguntas com resposta, link de falha, entrega e PR com um gh falso."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

V = Path(__file__).resolve().parent.parent
Q = [{"question": "Vale quem?", "header": "Regra", "multiSelect": False,
      "options": [{"label": "Jurídico (Recomendado)", "description": "a"}, {"label": "Financeiro", "description": "b"}]}]
ABRIR = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Painel(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.raiz = Path(t.name)
        self.p = self.raiz / "proj"
        self.p.mkdir()
        self.env = {k: x for k, x in os.environ.items() if not k.startswith(("SQUAD_", "CLAUDE"))}
        self.env.update(CLAUDE_PROJECT_DIR=str(self.p), PATH=f"{self.raiz}/bin{os.pathsep}{os.environ['PATH']}")
        (self.raiz / "bin").mkdir()
        self.sh("git", "init", "-q", "-b", "main")
        self.sh("git", "config", "user.email", "a@b")
        self.sh("git", "config", "user.name", "x")
        (self.p / "a.sql").write_text("select 1\n")
        self.sh(sys.executable, "-B", str(V / "install.py"), ".")
        pm = self.p / ".squad/project.md"
        pm.write_text(pm.read_text(encoding="utf-8").replace("- Airflow: <PREENCHER ou apague a linha>", "- Airflow: http://air.local/x"), encoding="utf-8")
        self.sh("git", "add", "-A")
        self.sh("git", "commit", "-qm", "i")
        self.srv = subprocess.Popen([sys.executable, "-B", ".squad/bin/squad_painel.py", "--sem-navegador", "--sem-retomar"],
                                    cwd=self.p, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (self.srv.terminate(), self.srv.wait()))
        for _ in range(60):
            try:
                self.url = "http://127.0.0.1:" + (self.p / ".squad/painel/porta").read_text()
                self.token = re.search(r'const TOKEN = "([^"]+)"', self.get("/", bruto=True)).group(1)
                break
            except (OSError, AttributeError):
                time.sleep(0.05)

    def sh(self, *c, check=True):
        return subprocess.run(c, cwd=self.p, env=self.env, check=check, capture_output=True, text=True, encoding="utf-8")

    def get(self, c, bruto=False):
        with ABRIR.open(self.url + c, timeout=5) as r:
            t = r.read().decode()
        return t if bruto else json.loads(t)

    def post(self, c, corpo, token=True):
        r = urllib.request.Request(self.url + c, data=json.dumps(corpo).encode(), headers={"X-Squad-Token": self.token} if token else {})
        try:
            with ABRIR.open(r, timeout=30) as x:
                return x.status, json.load(x)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def hook(self, nome, esperar=True, **d):
        h = subprocess.Popen([sys.executable, "-B", f".claude/hooks/{nome}.py"], cwd=self.p, env=self.env, text=True, encoding="utf-8",
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        h.stdin.write(json.dumps(d))
        h.stdin.close()
        h.stdin = None
        if not esperar:
            return h
        out, err = h.communicate(timeout=15)
        return h.returncode, out, err

    def perguntar(self):
        h = self.hook("squad_perguntas", esperar=False, hook_event_name="PreToolUse", tool_name="AskUserQuestion", tool_use_id="t/1",
                      tool_input={"questions": Q})
        self.addCleanup(lambda: (h.kill(), h.wait(), h.stdout.close(), h.stderr.close()))
        for _ in range(60):
            a = self.get("/api/eventos?run=&pos=0&visivel=1")["abertas"]
            if a:
                return h, a[0]
            time.sleep(0.05)
        self.fail("a pergunta não chegou ao painel")

    def inicio(self):
        r = self.sh(sys.executable, "-B", ".squad/bin/squad.py", "inicio", "x").stdout.split()[1]
        return r, self.p / ".squad/runs" / r


class Perguntas(Painel):
    def test_sem_pagina_visivel_vai_para_o_terminal(self):
        self.get("/api/eventos?run=&pos=0")
        t = time.time()
        r = self.hook("squad_perguntas", tool_name="AskUserQuestion", tool_input={"questions": Q})
        self.assertEqual(r[:2], (0, ""))
        self.assertLess(time.time() - t, 3)

    def test_resposta_do_painel_vira_resposta_da_ferramenta(self):
        self.get("/api/eventos?run=&pos=0&visivel=1")
        h, p = self.perguntar()
        self.assertEqual(p["questions"], Q)
        self.assertEqual(self.post("/api/resposta", {"id": p["id"], "answers": {}})[0], 409)
        self.assertEqual(self.post("/api/resposta", {"id": p["id"], "answers": {"Vale quem?": "x"}}, token=False)[0], 403)
        self.assertEqual(self.post("/api/resposta", {"id": p["id"], "answers": {"Vale quem?": "Financeiro"}})[0], 200)
        s = json.loads(h.communicate(timeout=5)[0])["hookSpecificOutput"]
        self.assertEqual(s["updatedInput"], {"questions": Q, "answers": {"Vale quem?": "Financeiro"}})
        self.assertEqual(s["permissionDecision"], "allow")
        self.assertEqual(self.get("/api/eventos?run=&pos=0")["abertas"], [])

    def test_devolver_ao_terminal(self):
        self.get("/api/eventos?run=&pos=0&visivel=1")
        h, p = self.perguntar()
        self.post("/api/resposta", {"id": p["id"], "terminal": True})
        self.assertEqual(h.communicate(timeout=5)[0], "")

    def test_esc_no_terminal_tira_da_tela(self):
        self.get("/api/eventos?run=&pos=0&visivel=1")
        h, p = self.perguntar()
        h.kill()
        time.sleep(5.2)
        self.assertEqual(self.get("/api/eventos?run=&pos=0")["abertas"], [])
        self.assertEqual(self.post("/api/resposta", {"id": p["id"], "answers": {"Vale quem?": "x"}})[0], 409)

    def test_agente_nao_responde_no_lugar_do_humano(self):
        for c in ("curl -X POST http://127.0.0.1:8765/api/resposta -d x", "curl localhost:8765/api/pr", "echo x > .squad/painel/perguntas/t.resposta.json"):
            self.assertEqual(self.hook("squad_guard", tool_name="Bash", tool_input={"command": c})[0], 2, c)
        self.assertEqual(self.hook("squad_guard", tool_name="Bash", tool_input={"command": "ls sql"})[0], 0)
        w = {"file_path": str(self.p / ".squad/painel/perguntas/t.resposta.json"), "content": "x"}
        self.assertEqual(self.hook("squad_ownership", tool_name="Write", tool_input=w)[0], 2)


class Atividade(Painel):
    def eventos(self):
        return [json.loads(x) for x in (self.p / ".squad/painel/atividade.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_link_da_execucao_que_falhou(self):
        self.hook("squad_atividade", hook_event_name="PostToolUseFailure", tool_name="Bash",
                  error="Exit code 1\nRun: http://air.local/dags/d/grid?run=7\nhttp://outro.com/x")
        self.hook("squad_atividade", hook_event_name="PostToolUse", tool_name="Bash", tool_response={"stdout": "http://air.local/ok"})
        self.assertEqual([(e["url"], e["falhou"]) for e in self.eventos()], [("http://air.local/dags/d/grid?run=7", True), ("http://air.local/ok", False)])

    def test_relatorio_de_subagente_nao_vira_fala_do_humano(self):
        for texto in ('<agent-message from="a1">\n[Subagent hand-back] feito', "<task-notification>\nx", "[SYSTEM NOTIFICATION - NOT USER INPUT] x", "pode seguir"):
            self.hook("squad_atividade", hook_event_name="UserPromptSubmit", prompt=texto)
        self.assertEqual([e["texto"] for e in self.eventos()], ["pode seguir"])

    def test_pergunta_e_resposta_na_linha_do_tempo(self):
        self.hook("squad_atividade", hook_event_name="PreToolUse", tool_name="AskUserQuestion", tool_input={"questions": Q}, session_id="s")
        self.hook("squad_atividade", hook_event_name="PostToolUse", tool_name="AskUserQuestion", tool_response={"answers": {"Vale quem?": "Financeiro"}})
        a, b = self.eventos()
        self.assertEqual((a["ev"], a["texto"], a["pergunta"]), ("aguardando", "Vale quem?", True))
        self.assertEqual((b["agente"], b["texto"]), ("humano", "Vale quem? → Financeiro"))


class Entrega(Painel):
    GH = """#!/bin/sh
echo "$@" >> "{r}/gh.log"
while [ $# -gt 0 ]; do [ "$1" = "--body-file" ] && cat "$2" > "{r}/corpo.md"; shift; done
echo https://github.com/dono/repo/pull/42
"""

    def pronta(self, resultado="APROVADO", remoto=True):
        run, d = self.inicio()
        (self.p / "a.sql").write_text("select 2\n")
        (self.p / "novo é.sql").write_text("select 'fulano@exemplo.com'\n", encoding="utf-8")
        (d / "99-final.md").write_text("# Resultado\n\n## Tarefa\nCriar a tabela x\n", encoding="utf-8")
        self.sh("git", "add", "-A")
        self.sh("git", "commit", "-qm", "build")
        e = json.loads((d / "estado.json").read_text())
        e.update(status="concluido", resultado=resultado)
        (d / "estado.json").write_text(json.dumps(e))
        if remoto:
            self.sh("git", "init", "-q", "--bare", str(self.raiz / "o.git"))
            self.sh("git", "config", f"url.{self.raiz}/o.git.insteadOf", "https://github.com/dono/repo.git")
            self.sh("git", "remote", "add", "origin", "https://github.com/dono/repo.git")
        return run

    def gh(self):
        p = self.raiz / "bin/gh"
        p.write_text(self.GH.format(r=self.raiz))
        p.chmod(0o755)

    def test_arquivos_e_diff(self):
        run = self.pronta(remoto=False)
        e = self.get("/api/entrega?run=" + run)
        self.assertEqual([(a["caminho"], a["mais"], a["menos"]) for a in e["arquivos"]], [("a.sql", 1, 1), ("novo é.sql", 1, 0)])
        self.assertIn("não tem um repositório remoto", e["motivo"])
        self.assertIn("+select 2", self.get(f"/api/diff?run={run}&arquivo=a.sql")["diff"])
        d = self.get(f"/api/diff?run={run}&arquivo=novo%20%C3%A9.sql")["diff"]
        self.assertNotIn("fulano@", d)
        for ruim in (f"/api/diff?run={run}&arquivo=.squad/project.md", f"/api/diff?run={run}&arquivo=../../etc/passwd", "/api/entrega?run=../x"):
            with self.assertRaises(urllib.error.HTTPError) as c:
                self.get(ruim)
            c.exception.close()

    def test_cria_pr_uma_vez(self):
        run = self.pronta()
        self.gh()
        self.assertIn("ainda não está no GitHub", self.post("/api/pr", {"run": run})[1]["msg"])
        self.sh("git", "push", "-q", "origin", "main")
        self.assertEqual(self.post("/api/pr", {"run": run}, token=False)[0], 403)
        r = self.post("/api/pr", {"run": run})[1]
        self.assertEqual((r["ok"], r["url"]), (True, "https://github.com/dono/repo/pull/42"))
        log = (self.raiz / "gh.log").read_text()
        self.assertIn(f"--base main --head squad/{run} --title Criar a tabela x", log)
        self.assertNotIn("--draft", log)
        self.assertIn("Criar a tabela x", (self.raiz / "corpo.md").read_text(encoding="utf-8"))
        self.assertIn(f"squad/{run}", self.sh("git", "ls-remote", "--heads", "origin").stdout)
        self.post("/api/pr", {"run": run})
        self.assertEqual(len((self.raiz / "gh.log").read_text().splitlines()), 1)

    def test_nao_aprovado_vira_rascunho(self):
        run = self.pronta("MUDANCAS_SOLICITADAS")
        self.gh()
        self.sh("git", "push", "-q", "origin", "main")
        self.assertIn("rascunho", self.post("/api/pr", {"run": run})[1]["msg"])
        self.assertIn("--draft", (self.raiz / "gh.log").read_text())

    def test_run_em_andamento_nao_cria(self):
        run, _ = self.inicio()
        self.assertFalse(self.post("/api/pr", {"run": run})[1]["ok"])



class Demo(unittest.TestCase):
    def test_simulacao_fecha_com_o_gasto_do_run(self):
        codigo = """
import json, shutil, sys, time
sys.path[:0] = [sys.argv[1] + "/bin", sys.argv[1] + "/hooks"]
import squad_painel as P, squad_painel_demo as D
time.sleep = lambda s: None
D.perguntar = lambda *a: None
P.ROOT = D.preparar()
D.rodar(P.ROOT)
s = P.estado_run(D.RUN)
print(json.dumps([s["custo"], s["resultado"], [r["situacao"] for r in s["riscos_lista"]], s["tem_branch"]]))
shutil.rmtree(P.ROOT, ignore_errors=True)
"""
        r = subprocess.run([sys.executable, "-B", "-c", codigo, str(V / "plugin/scripts")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        custo, resultado, riscos, branch = json.loads(r.stdout)
        self.assertEqual({k: round(v, 2) for k, v in custo["partes"].items()}, {"agentes": 9.01, "interrompidos": 1.59, "lider": 3.22})
        self.assertEqual((round(custo["total"], 2), custo["completo"], resultado, branch), (13.82, True, "APROVADO", True))
        self.assertEqual(riscos, ["aceito", "aceito", "tecnico", "aceito"])


if __name__ == "__main__":
    unittest.main()
