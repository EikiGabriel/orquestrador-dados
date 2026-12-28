"""squad.py num projeto de verdade (instalado), sem LLM: aprovação do plano, estimativa e 99-final."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

V = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PLANO = """## Plano
- I-1 eng-dados (alta)
<!-- squad:contrato
objeto: gold.fct_x | dono: eng-dados | consumo: interno | colunas: id, valor
-->
## Modos de falha
| cenário | comportamento | teste | dono |
|---|---|---|---|
| a | b | c | eng-dados |
| a | b | c | eng-dados |
| a | b | c | eng-dados |
"""
REV = """VEREDITO
<!-- squad:resumo
veredito: APROVADO
abertos: C=0 A=0 M=1 B=0
tickets: RT-1>eng-dados>MEDIA>REV-2
riscos: R-1>Marta>2027-01-10>chargeback tardio
-->"""


class Projeto(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.p = t.name
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("SQUAD_")}
        for c in (["git", "init", "-q", "-b", "main"], ["git", "config", "user.email", "a@b"], ["git", "config", "user.name", "x"]):
            subprocess.run(c, cwd=self.p, check=True)
        Path(self.p, "a.sql").write_text("select 1\n")
        subprocess.run([sys.executable, "-B", os.path.join(V, "install.py"), self.p], check=True, capture_output=True)
        self.git("add", "-A")
        self.git("commit", "-qm", "i")
        self.run_id = self.squad("inicio", "tarefa x").stdout.splitlines()[0].split()[1]
        self.dir = os.path.join(self.p, ".squad", "runs", self.run_id)

    def git(self, *a):
        return subprocess.run(["git", *a], cwd=self.p, check=True, capture_output=True, text=True).stdout

    def squad(self, *a, **env):
        return subprocess.run([sys.executable, "-B", ".squad/bin/squad.py", *a], cwd=self.p, capture_output=True, text=True,
                              env=dict(self.env, **env))

    def grava(self, nome, texto):
        with open(os.path.join(self.dir, nome), "w", encoding="utf-8") as fh:
            fh.write(texto)

    def plano(self, modo="G", **env):
        self.squad("triagem", "--run", self.run_id, "--modo", modo)
        self.grava("02-plano.md", PLANO)
        return self.squad("passo", "--run", self.run_id, "--passo", "2", **env)

    def modelo(self, agente="eng-dados"):
        return self.squad("modelo", "--run", self.run_id, "--agente", agente)

    def estado(self):
        return json.loads(Path(self.dir, "estado.json").read_text(encoding="utf-8"))


class Aprovacao(Projeto):
    def test_engenheiro_so_depois_do_ok(self):
        r = self.plano()
        self.assertIn("PEDIR_APROVACAO", r.stdout)
        self.assertRegex(r.stdout, r"ESTIMATIVA: mais US\$ [\d,]+ a [\d,]+")
        self.assertNotEqual(self.modelo().returncode, 0)
        self.assertEqual(self.modelo("perfilador-dados").returncode, 0)
        self.squad("aprovar", "--run", self.run_id, "--decisao", "aprovado")
        self.assertEqual(self.modelo().stdout.strip(), "opus")
        self.assertNotIn("PEDIR_APROVACAO", self.squad("passo", "--run", self.run_id, "--passo", "2").stdout)

    def test_ajustar_continua_bloqueado(self):
        self.plano()
        self.squad("aprovar", "--run", self.run_id, "--decisao", "ajustar")
        self.assertNotEqual(self.modelo().returncode, 0)

    def test_cancelar_encerra(self):
        self.plano()
        self.assertIn("git switch main", self.squad("aprovar", "--run", self.run_id, "--decisao", "cancelado").stdout)
        self.assertEqual(self.estado()["status"], "concluido")

    def test_sempre_inclui_o_modo_p(self):
        r = self.plano("P", SQUAD_APROVAR_PLANO="sempre").stdout
        self.assertIn("PEDIR_APROVACAO", r)
        self.assertIn("perto do mínimo", r)

    def test_modo_p_e_kit_nao_param(self):
        self.assertNotIn("PEDIR_APROVACAO", self.plano("P").stdout)
        self.assertNotIn("PEDIR_APROVACAO", self.plano("G", SQUAD_APROVAR_PLANO="nao").stdout)
        self.assertEqual(self.modelo().returncode, 0)

    def test_project_md_desliga(self):
        p = Path(self.p, ".squad", "project.md")
        t = p.read_text(encoding="utf-8")
        self.assertIn("aprovar_plano: sim", t)
        p.write_text(t.replace("aprovar_plano: sim", "aprovar_plano: não"), encoding="utf-8")
        self.assertNotIn("PEDIR_APROVACAO", self.plano().stdout)


class Estimativa(Projeto):
    def test_historico_do_projeto_substitui_o_benchmark(self):
        antes = self.plano() and self.estado()["estimativa"]
        self.assertEqual(antes["base"], "medições do benchmark")
        self.assertLess(antes["min"], antes["max"])
        with open(os.path.join(self.p, ".squad", "quality", "events.jsonl"), "a") as fh:
            for ag in ("eng-dados", "revisor", "seguranca", "regras-negocio", "testador-adversarial", "documentador"):
                for i in range(2):
                    fh.write(json.dumps({"event": "SubagentStop", "ts": "2020-01-01", "agent": ag, "agent_id": f"{ag}{i}",
                                         "modelo": "claude-opus-5-5", "tokens_out": 1000}) + "\n")
        self.plano()
        e = self.estado()["estimativa"]
        self.assertEqual(e["base"], "histórico deste projeto")
        self.assertLess(e["max"], antes["max"])


class Final(Projeto):
    def test_grava_99_final(self):
        self.plano(SQUAD_APROVAR_PLANO="nao")
        self.grava("00-tarefa.md", "# Tarefa\n\nFazer x para fulano@exemplo.com\n")
        self.grava("05-revisao-iter1.md", REV)
        self.grava("98-acoes-humanas.md", "- Ativar o job: `databricks jobs ...`\n")
        r = self.squad("final", "--run", self.run_id)
        self.assertEqual(r.returncode, 0, r.stderr)
        t = Path(self.dir, "99-final.md").read_text(encoding="utf-8")
        for esperado in ("APROVADO", "`gold.fct_x`: id, valor", "chargeback tardio (dono: Marta, prazo: 2027-01-10)",
                         "**RT-1** [MEDIA]", "Ativar o job"):
            self.assertIn(esperado, t)
        self.assertNotIn("fulano@", t)
        self.assertIn("99-final.md", self.git("show", "--stat", "--name-only", "HEAD"))


if __name__ == "__main__":
    unittest.main()
