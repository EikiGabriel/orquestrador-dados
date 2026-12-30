"""squad.py num projeto de verdade (instalado), sem LLM: aprovação do plano, estimativa e 99-final."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

V = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PLANO = """## Plano
- I-1 eng-dados (alta)
<!-- squad:contrato
objeto: gold.fct_x | dono: eng-dados | consumo: interno | colunas: id, valor
-->
<!-- squad:escopo
eng-dados: sql/**, tests/**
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
riscos: R-1>Marta>2027-01-10>chargeback tardio>tecnico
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
    def test_aprende_ja_na_primeira_tarefa(self):
        # custos reais da 1ª tarefa pequena; a 2ª, no mesmo projeto, custou US$ 1,70 no total, com um conserto
        antes = self.plano() and self.estado()["estimativa"]
        self.assertLess(antes["min"], 1.53)
        custos = {"eng-dados": 0.21, "revisor": 0.23, "seguranca": 0.16, "regras-negocio": 0.15, "testador-adversarial": 0.17, "documentador": 0.08}
        with open(os.path.join(self.p, ".squad", "quality", "events.jsonl"), "a") as fh:
            for ag, usd in custos.items():
                fh.write(json.dumps({"event": "SubagentStop", "ts": "2020-01-01", "agent": ag, "agent_id": ag, "modelo": "claude-opus-5-6",
                                     "tokens_out": int(usd / 20 * 1e6)}) + "\n")
        self.plano()
        e = self.estado()["estimativa"]
        self.assertEqual(e["base"], "histórico deste projeto")
        self.assertTrue(e["min"] < 1.70 < e["max"] < 5, e)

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


class Custo(Projeto):
    def orcamento(self, modelo):
        self.plano(SQUAD_APROVAR_PLANO="nao")
        with open(os.path.join(self.p, ".squad", "quality", "events.jsonl"), "a") as fh:
            fh.write(json.dumps({"event": "SubagentStop", "ts": self.estado()["criado_em"], "agent": "eng-dados", "agent_id": modelo,
                                 "modelo": modelo, "tokens_out": 2_000_000}) + "\n")
        r = subprocess.run([sys.executable, "-B", ".squad/bin/squad_finops.py", "orcamento", "--run", self.run_id], cwd=self.p,
                           capture_output=True, text=True, env=self.env)
        return r.returncode, r.stdout

    def test_versao_nova_usa_o_preco_da_familia_e_estoura_o_orcamento(self):
        rc, out = self.orcamento("claude-opus-9-9")
        self.assertEqual(rc, 11, out)
        self.assertIn("gasto=40.00", out)
        self.assertIn("aproximado: claude-opus-9-9", out)

    def test_versoes_da_tabela_sao_exatas(self):
        rc, out = self.orcamento("claude-opus-5-6")
        self.assertIn("gasto=40.00", out)
        self.assertNotIn("aproximado", out)

    def test_modelo_desconhecido_nao_vira_zero_calado(self):
        self.assertIn("INCOMPLETO: falta o preço de modelo-x", self.orcamento("modelo-x")[1])
        self.squad("final", "--run", self.run_id)
        self.assertIn("INCOMPLETO", Path(self.dir, "99-final.md").read_text(encoding="utf-8"))


class Interrompido(Projeto):
    """1M de tokens de saída do opus = US$ 20."""
    def setUp(self):
        super().setUp()
        self.casa = tempfile.TemporaryDirectory()
        self.addCleanup(self.casa.cleanup)
        self.env["CLAUDE_CONFIG_DIR"] = self.casa.name
        self.plano(SQUAD_APROVAR_PLANO="nao")
        self.t0 = self.estado()["criado_em"]

    def evento(self, tipo, agente_id, **k):
        with open(os.path.join(self.p, ".squad", "quality", "events.jsonl"), "a") as fh:
            fh.write(json.dumps({"event": tipo, "ts": self.t0, "session_id": "s1", "agent": "eng-dados", "agent_id": agente_id, **k}) + "\n")

    def transcript(self, nome, *usos):
        p = Path(self.casa.name, "projects", "x", nome)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(json.dumps({"type": "assistant", "timestamp": ts, "message": {"role": "assistant", "id": f"m{i}", "model": "claude-opus-5-6",
                                         "usage": {"output_tokens": n}}}) + "\n" for i, (ts, n) in enumerate(usos)))
        return p

    def gasto(self):
        return subprocess.run([sys.executable, "-B", ".squad/bin/squad_finops.py", "orcamento", "--run", self.run_id], cwd=self.p,
                              capture_output=True, text=True, env=self.env).stdout

    def test_soma_quem_caiu_e_o_lider_e_guarda_no_fim(self):
        self.evento("SubagentStart", "a1")
        self.evento("SubagentStop", "a1", modelo="claude-opus-5-6", tokens_out=100_000)
        self.evento("SubagentStart", "a2")
        antes = (datetime.fromisoformat(self.t0) - timedelta(minutes=2)).isoformat()  # o líder lendo o pedido
        caiu = self.transcript("s1/subagents/agent-a2.jsonl", (self.t0, 50_000))
        lider = self.transcript("s1.jsonl", ("2020-01-01T00:00:00Z", 900_000), (antes, 5_000), (self.t0, 20_000))  # 2020 é de outra conversa
        esperado = "agentes 2.00 + agentes que não terminaram 1.00 + líder 0.50"
        out = self.gasto()
        self.assertIn("gasto=3.50", out)
        self.assertIn(esperado, out)
        self.squad("final", "--run", self.run_id)
        caiu.unlink()
        lider.unlink()
        self.assertIn("gasto=3.50", self.gasto())  # os transcripts sumiram, o registro ficou
        t = Path(self.dir, "99-final.md").read_text(encoding="utf-8")
        self.assertIn("US$ 3.50 = " + esperado, t)

    def test_quem_retomou_e_terminou_conta_uma_vez(self):
        self.evento("SubagentStart", "a1")
        self.transcript("s1/subagents/agent-a1.jsonl", (self.t0, 50_000))
        self.assertIn("gasto=1.00", self.gasto())
        self.evento("SubagentStop", "a1", modelo="claude-opus-5-6", tokens_out=60_000)
        self.assertIn("gasto=1.20", self.gasto())

    def test_sem_transcript_avisa_que_esta_incompleto(self):
        self.evento("SubagentStart", "a1")
        self.assertIn("INCOMPLETO: sem registro do gasto de eng-dados", self.gasto())


class ComGates(Projeto):
    """Projeto com gates de verdade: o build e o teste leem arquivos, então dá para quebrar cada um."""
    GATES = {"data.build": "python3 build.py", "data.test": "python3 testar.py"}

    def setUp(self):
        super().setUp()
        import re
        p = Path(self.p, ".squad/project.md")
        t = p.read_text(encoding="utf-8")
        for g in ("infra.format", "infra.validate", "data.build", "data.test", "data.test.adv", "adv.exec_sql", "data.query", "orq.validate"):
            t = re.sub(rf"^(\| {re.escape(g)} \|).*?(\| [\w -]+ \| [^|]+ \|)$", lambda m: f"{m[1]} {self.GATES.get(g, '-')} {m[2]}", t, flags=re.M)
        p.write_text(t, encoding="utf-8")
        Path(self.p, "build.py").write_text("open('n.log','a').write('b')\n")
        Path(self.p, "testar.py").write_text("import sys\nif 'bug' in open('sql/x.sql').read(): sys.exit('ERRO: soma_lojas difere do total_vendas em 2 linhas')\n")
        g = Path(self.p, ".gitignore")
        g.write_text(g.read_text(encoding="utf-8") + "\nn.log\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "gates")
        self.run_id = self.squad("inicio", "y").stdout.splitlines()[0].split()[1]
        self.dir = os.path.join(self.p, ".squad", "runs", self.run_id)
        self.plano(SQUAD_APROVAR_PLANO="nao")
        self.grava("01-brief.md", "- CA-1 soma bate\n- CA-2 sem canceladas\n")
        self.codigo("select 1")
        self.relatorio("| CA-1 | sql/x.sql:1 | tests/soma.sql |\n| CA-2 | sql/x.sql:3 | tests/canceladas.sql |")
        self.grava("05-revisao-iter1.md", REV)

    def codigo(self, sql):
        for a, t in (("sql/x.sql", sql), ("tests/soma.sql", "-- 1"), ("tests/canceladas.sql", "-- 2")):
            Path(self.p, a).parent.mkdir(exist_ok=True)
            Path(self.p, a).write_text(t + "\n")

    def relatorio(self, texto, it=1):
        self.grava(f"03-dados-iter{it}.md", texto + "\n")

    def conf(self):
        return self.squad("conferencia", "--run", self.run_id, "--iter", "1").stdout

    def fim(self, it=1):
        r = self.squad("fim-iteracao", "--run", self.run_id, "--iter", str(it))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout


class Conferencia(ComGates):
    def test_tudo_certo_segue_para_a_revisao_e_nao_repete(self):
        out = self.conf()
        self.assertIn("CONFERENCIA OK | critérios com verificação: 2 de 2", out)
        self.assertIn("PROXIMO: REVISAR", out)
        self.assertIn("PROXIMO: ENCERRAR", self.fim())
        self.assertEqual(Path(self.p, "n.log").read_text(), "b")  # o build rodou uma vez só

    def test_gate_falhando_barra_mesmo_com_revisor_aprovando(self):
        self.codigo("bug")
        out = self.conf()
        self.assertIn("FALHA CF-101 (eng-dados): gate data.test falhou (exit 1): ERRO: soma_lojas", out)
        self.assertIn("CORRIGIR_ANTES_DA_REVISAO (eng-dados)", out)
        self.assertIn("continua reprovando", self.conf())
        out = self.fim()
        self.assertIn("ITERACAO 1: APROVADO", out)
        self.assertIn("CONFERENCIA: REPROVADA", out)
        self.assertRegex(out, r"PROXIMO: NOVA_ITERACAO 2\n  eng-dados \(modelo opus\): CF-101 \[ALTA\] gate data.test")
        self.assertIn("NAO_APROVADO_CONFERENCIA", self.squad("final", "--run", self.run_id).stdout)
        self.assertIn("**FALHA** gate data.test", Path(self.dir, "99-final.md").read_text(encoding="utf-8"))

    def test_codigo_mudado_depois_da_conferencia_roda_de_novo(self):
        self.conf()
        self.codigo("bug")
        out = self.fim()
        self.assertIn("o código mudou depois da última", out)
        self.assertIn("CONFERENCIA: REPROVADA", out)

    def test_documentacao_depois_nao_invalida(self):
        self.conf()
        Path(self.p, "docs/squad").mkdir(parents=True, exist_ok=True)
        Path(self.p, "docs/squad/a.md").write_text("x")
        self.assertNotIn("rodando de novo", self.fim())
        self.assertIn(": APROVADO |", self.squad("final", "--run", self.run_id).stdout)
        t = Path(self.dir, "99-final.md").read_text(encoding="utf-8")
        self.assertIn("| data.test | passou |", t)
        self.assertIn("com verificação: 2 de 2", t)

    def test_criterio_sem_teste_ou_com_teste_inventado(self):
        self.relatorio("| CA-1 | sql/x.sql:1 | tests/nao_existe.sql |".replace("sql/x.sql:1", "-"))
        out = self.conf()
        self.assertIn("CA-1: aponta para tests/nao_existe.sql, que não existe", out)
        self.assertIn("CA-2: nenhum teste ou verificação aponta para ele", out)
        Path(self.p, "tests/soma.sql").write_text("-- CA-1 e CA-2\n")  # o próprio teste diz o que garante
        self.assertIn("2 de 2", self.conf())

    def test_fora_do_plano_pergunta_ao_humano(self):
        Path(self.p, "infra.tf").write_text("x")
        out = self.conf()
        self.assertIn("FORA_DO_PLANO infra.tf", out)
        self.assertIn("PERGUNTAR_ESCOPO", out)
        self.assertIn("PERGUNTAR_ESCOPO", self.fim())
        self.assertIn("nada mais fora", self.squad("aceitar-escopo", "--run", self.run_id, "--arquivo", "infra.tf", "--motivo", "pedido").stdout)
        self.assertIn("PROXIMO: ENCERRAR", self.fim())

    def test_alargar_o_plano_depois_do_sim_nao_vale(self):
        self.squad("aprovar", "--run", self.run_id, "--decisao", "aprovado")
        Path(self.p, "infra.tf").write_text("x")
        self.grava("02-plano.md", PLANO.replace("tests/**", "tests/**, *.tf"))
        self.squad("passo", "--run", self.run_id, "--passo", "2")
        self.assertIn("FORA_DO_PLANO infra.tf", self.conf())

    def test_so_o_lider_registra_decisao_do_humano(self):
        def guard(cmd, **quem):
            return subprocess.run([sys.executable, "-B", ".claude/hooks/squad_guard.py"], cwd=self.p, capture_output=True, text=True,
                                  input=json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": cmd}, **quem}),
                                  env=dict(self.env, CLAUDE_PROJECT_DIR=self.p)).returncode
        for cmd in ("python3 .squad/bin/squad.py aprovar --run r --decisao aprovado", "cd . && python3 .squad/bin/squad.py aceitar-escopo --run r --arquivo x",
                    "python3 .squad/bin/squad.py decidir-risco --run r --id R-1 --decisao aceito --motivo x"):
            self.assertEqual((guard(cmd), guard(cmd, agent_id="a1", agent_type="eng-dados")), (0, 2), cmd)
        self.assertEqual(guard("python3 .squad/bin/squad.py erro listar", agent_id="a1", agent_type="eng-dados"), 0)

    def test_ferramenta_que_falta_e_nao_verificado(self):
        p = Path(self.p, ".squad/project.md")
        p.write_text(p.read_text(encoding="utf-8").replace("python3 testar.py", "naoexiste123 test"), encoding="utf-8")
        out = self.conf()
        self.assertIn("NÃO VERIFICADO gate data.test: `naoexiste123` não está instalado", out)
        self.assertIn("CONFERENCIA OK", out)

    def test_plano_sem_escopo_ou_com_escopo_aberto(self):
        for troca, motivo in (("", "falta o bloco <!-- squad:escopo"), ("eng-dados: **", "escopo sem limite")):
            self.grava("02-plano.md", PLANO.replace("<!-- squad:escopo\neng-dados: sql/**, tests/**\n-->", f"<!-- squad:escopo\n{troca}\n-->" if troca else ""))
            r = self.squad("passo", "--run", self.run_id, "--passo", "2")
            self.assertEqual(r.returncode, 4)
            self.assertIn(motivo, r.stdout)


class Riscos(ComGates):
    TECNICO = "R-1>eng-dados>2027-01-03>consulta lenta em mês cheio>tecnico"
    NEGOCIO = "R-2>Bruno>2027-01-03>dezembro pode não fechar no dia 4>negocio"

    def revisao(self, *riscos, it=1):
        self.grava(f"05-revisao-iter{it}.md", REV.replace("R-1>Marta>2027-01-10>chargeback tardio>tecnico", "; ".join(riscos)))
        self.squad("passo", "--run", self.run_id, "--passo", "6", "--iter", str(it))

    def decidir(self, decisao, *extra):
        return self.squad("decidir-risco", "--run", self.run_id, "--id", "R-2", "--decisao", decisao, "--motivo", "pode seguir", *extra)

    def final(self):
        self.squad("final", "--run", self.run_id)
        return Path(self.dir, "99-final.md").read_text(encoding="utf-8")

    def test_tecnico_segue_sozinho_e_e_informado(self):
        self.revisao(self.TECNICO)
        self.assertIn("PROXIMO: ENCERRAR", self.fim())
        t = self.final()
        self.assertIn("**Veredito:** APROVADO", t)
        self.assertIn("## Riscos técnicos assumidos pelo squad\n- **R-1**", t)
        self.assertNotIn("aceitos por você", t)

    def test_negocio_espera_o_humano(self):
        self.revisao(self.TECNICO, self.NEGOCIO)
        out = self.fim()
        self.assertIn("PERGUNTAR_RISCO", out)
        self.assertIn("  R-2: dezembro pode não fechar", out)
        self.assertNotIn("  R-1:", out)
        t = self.final()
        self.assertIn("NAO_APROVADO_RISCO_SEM_ACEITE", t)
        self.assertIn("(ninguém aceitou)\n- **R-2**", t)

    def test_aceito_fecha_com_as_palavras_do_humano(self):
        self.revisao(self.NEGOCIO)
        self.assertEqual(self.decidir("aceito").returncode, 0)
        self.assertIn("PROXIMO: ENCERRAR", self.fim())
        t = self.final()
        self.assertIn("**Veredito:** APROVADO", t)
        self.assertIn("Você disse: pode seguir", t)

    def test_aceite_nao_vale_para_outro_texto(self):
        self.revisao(self.NEGOCIO)
        self.decidir("aceito")
        self.revisao(self.NEGOCIO.replace("dezembro pode não fechar", "cobrança em dobro"))
        self.assertIn("PERGUNTAR_RISCO", self.fim())

    def test_recusado_vira_ticket(self):
        self.revisao(self.NEGOCIO)
        self.assertIn("--dono", self.decidir("recusado").stderr)
        self.decidir("recusado", "--dono", "eng-dados")
        self.assertRegex(self.fim(), r"NOVA_ITERACAO 2\n  eng-dados \(modelo \w+\): R-2 \[ALTA\] risco recusado")
        self.assertIn("NAO_APROVADO_RISCO_SEM_ACEITE", self.final())

    def test_na_duvida_e_do_humano(self):
        for risco in ("R-2>Bruno>2027-01-03>sem tipo", "R-2>Bruno>2027-01-03>muda a BR-017>tecnico", "R-2>Bruno>2027-01-03>CPF no log>tecnico"):
            self.revisao(risco)
            self.assertIn("PERGUNTAR_RISCO", self.fim(), risco)

    def test_kit_sem_humano_nao_trava_mas_nao_diz_aceito(self):
        self.revisao(self.NEGOCIO)
        self.assertIn("PROXIMO: ENCERRAR", self.squad("fim-iteracao", "--run", self.run_id, "--iter", "1", SQUAD_APROVAR_PLANO="nao").stdout)
        self.squad("final", "--run", self.run_id, SQUAD_APROVAR_PLANO="nao")
        self.assertIn("(ninguém aceitou)", Path(self.dir, "99-final.md").read_text(encoding="utf-8"))


class Memoria(ComGates):
    BLOCO = """<!-- squad:erro
sintoma: soma_lojas difere do total_vendas
causa: join com cadastro duplicado
tentou: DISTINCT no final, que escondeu a diferença
solucao: deduplicar o cadastro antes do join
trava: {}
-->"""

    def test_grava_uma_vez_e_lembra_no_retrabalho(self):
        self.relatorio("| CA-1 | - | tests/soma.sql |\n| CA-2 | - | tests/canceladas.sql |\n" + self.BLOCO.format("tests/soma.sql"))
        self.assertIn("MEMORIA: E-001 gravado", self.fim())
        self.assertNotIn("MEMORIA", self.fim())
        self.codigo("bug")
        out = self.conf()
        self.assertIn("JA_ACONTECEU E-001: soma_lojas difere", out)
        self.assertIn("não funcionou: DISTINCT", out)
        self.assertIn("Nada parecido", self.squad("erro", "buscar", "permission denied no bucket").stdout)

    def test_volta_sem_trava_vira_aviso(self):
        a = ["erro", "registrar", "--sintoma", "timezone invalido em dt_venda", "--causa", "c"]
        self.assertIn("falta solucao", self.squad(*a).stderr)
        self.assertIn("E-001 novo", self.squad(*a, "--solucao", "usar UTC", "--run", "r1").stdout)
        self.relatorio(self.BLOCO.format("nenhuma").replace("soma_lojas difere do total_vendas", "ERRO: timezone invalido em dt_venda (linha 9)"))
        out = self.fim()
        self.assertIn("E-001 voltou e não tem trava", out)
        e = self.squad("erro", "listar").stdout
        self.assertIn("(2x)", e)
        self.assertIn("em r1: usar UTC", e)

    def test_segredo_nao_entra(self):
        self.squad("erro", "registrar", "--sintoma", "login falhou para ana@empresa.com senha=Abc12345xyz", "--causa", "c", "--solucao", "s")
        t = Path(self.p, ".squad/quality/erros.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("ana@", t)
        self.assertNotIn("Abc12345xyz", t)

    def test_hook_lembra_uma_vez_por_agente(self):
        self.squad("erro", "registrar", "--sintoma", "soma_lojas difere do total_vendas", "--causa", "c", "--solucao", "deduplicar")

        def hook(erro, agente="a"):
            return subprocess.run([sys.executable, "-B", ".claude/hooks/squad_lembrete.py"], cwd=self.p, capture_output=True, text=True,
                                  input=json.dumps({"hook_event_name": "PostToolUseFailure", "session_id": "s", "agent_id": agente, "error": erro}),
                                  env=dict(self.env, CLAUDE_PROJECT_DIR=self.p)).stdout
        erro = "Exit code 1\nTraceback (most recent call last):\n  File x.py\nERRO: soma_lojas difere do total_vendas em 2 linhas"
        self.assertIn("deduplicar", json.loads(hook(erro))["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(hook(erro), "")
        self.assertIn("deduplicar", hook(erro, "b"))
        self.assertEqual(hook("Exit code 1\nTraceback (most recent call last): KeyError: 'loja'", "c"), "")

    def test_hook_ve_falha_escondida_em_comando_que_terminou_bem(self):
        self.squad("erro", "registrar", "--sintoma", "soma_lojas difere do total_vendas", "--causa", "c", "--solucao", "deduplicar")

        def hook(agente, cmd, saida):
            return subprocess.run([sys.executable, "-B", ".claude/hooks/squad_lembrete.py"], cwd=self.p, capture_output=True, text=True,
                                  input=json.dumps({"hook_event_name": "PostToolUse", "session_id": "s", "agent_id": agente, "tool_input": {"command": cmd},
                                                    "tool_response": {"stdout": saida, "stderr": ""}}), env=dict(self.env, CLAUDE_PROJECT_DIR=self.p)).stdout
        erro = "carga ok\nERRO: soma_lojas difere do total_vendas em 2 linhas\nfim"
        self.assertIn("deduplicar", hook("a", "python3 testar.py; echo fim", erro))
        self.assertEqual(hook("b", "cat .squad/runs/x/03-dados-iter1.md", erro), "")
        self.assertEqual(hook("c", "ls", "soma_lojas.sql\ntests/total_vendas.sql\nleia.md"), "")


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
