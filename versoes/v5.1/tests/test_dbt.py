import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
BIN = Path(__file__).resolve().parent.parent / "plugin/scripts/bin"
sys.path[:0] = [str(BIN), str(Path(__file__).parent)]
import squad_dbt as D  # noqa: E402

SCHEMA = """version: 2
# comentário
sources:
  - name: erp
    schema: raw
    tables:
      - name: vendas
        identifier: tb_vendas
        columns:
          - name: id
            tests: [unique, not_null]

models:
  - name: stg_vendas
    description: >
      Vendas limpas: uma linha
      por venda
    columns:
      - name: id
        data_tests:
          - unique
          - not_null
  - name: fct_vendas
    config:
      alias: vendas_dia
    columns:
    - name: dia
      tests:
      - unique:
          config: {severity: warn}

exposures:
  - name: painel
    label: "Painel: vendas"
    type: dashboard
    owner: {name: Ana}
    depends_on:
      - ref('fct_vendas')
"""


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.r = Path(t.name)
        self.g("dbt_project.yml", "name: loja\nversion: '1.0'\nprofile: loja\nmodel-paths: [\"models\"]\n")
        self.g("models/schema.yml", SCHEMA)
        self.g("models/stg_vendas.sql", "select id, dia, valor, loja from {{ source('erp', 'vendas') }}\n")
        self.g("models/fct_vendas.sql", "{# ref('nada') #}\nselect dia, sum(valor) as total from {{ ref('stg_vendas') }} group by dia\n")
        self.g("models/dim_loja.sql", "select distinct loja from {{ ref('loja', 'stg_vendas') }}\n")
        self.g("models/rel_mes.sql", "select max(total) as maior from {{ ref(\"fct_vendas\") }}\n")
        self.g("tests/total_positivo.sql", "select * from {{ ref('fct_vendas') }} where total < 0\n")

    def g(self, rel, t):
        p = self.r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8")

    def cli(self, *a, entrada="", env=None):
        return subprocess.run([sys.executable, "-B", str(BIN / "squad_dbt.py"), "--raiz", str(self.r), *a], input=entrada, capture_output=True,
                              text=True, encoding="utf-8", env=env)


COMPACTO = """models:
  - name: a   # nota
    description: 'com: dois pontos # e cerquilha'
    config: {materialized: table, tags: [x, "y,z"]}
    data_tests:
      - dbt_utils.unique_combination_of_columns:
          combination_of_columns:
            - x
            - y
      - relationships: {to: ref('b'), field: id}
    columns:
      - {name: id, tests: [unique, not_null]}
      - name: st
        tests:
          - accepted_values:
              values: ['a', 'b,c']
        description: |
          linha 1
          linha 2
  - name: b
    meta: {}
    docs: []
"""


class Yaml(unittest.TestCase):
    def test_forma_compacta(self):
        m = D.yaml_simples(COMPACTO)["models"]
        self.assertEqual(m[0]["columns"][0], {"name": "id", "tests": ["unique", "not_null"]})
        self.assertEqual(m[0]["config"], {"materialized": "table", "tags": ["x", "y,z"]})
        self.assertEqual(m[0]["data_tests"][1], {"relationships": {"to": "ref('b')", "field": "id"}})
        self.assertEqual(m[0]["columns"][1]["tests"], [{"accepted_values": {"values": ["a", "b,c"]}}])
        self.assertEqual((m[1]["name"], m[1]["meta"], m[1]["docs"]), ("b", {}, []))
        try:
            import yaml
        except ImportError:
            return
        for t in (COMPACTO.replace("|\n          linha 1\n          linha 2", "linha 1 linha 2"), SCHEMA.replace(">\n      Vendas limpas: uma linha\n      por venda", "x")):
            self.assertEqual(D.yaml_simples(t), {k: str(v) if k == "version" else v for k, v in yaml.safe_load(t).items()})

    def test_leitor_proprio_igual_ao_pyyaml(self):
        y = D.yaml_simples(SCHEMA)
        self.assertEqual(y["sources"][0]["tables"][0]["columns"][0]["tests"], ["unique", "not_null"])
        self.assertEqual([m["name"] for m in y["models"]], ["stg_vendas", "fct_vendas"])
        self.assertEqual(y["models"][1]["columns"][0]["name"], "dia")
        self.assertEqual(y["exposures"][0]["depends_on"], ["ref('fct_vendas')"])
        self.assertEqual(y["exposures"][0]["label"], "Painel: vendas")
        with self.assertRaises(ValueError):
            D.yaml_simples("a: 1\n  solto\nsem dois pontos\n")


class Linhagem(Base):
    def test_impacto_desce_ate_exposure_e_teste(self):
        i = D.impacto(D.carregar(str(self.r)), "raw.tb_vendas")
        self.assertEqual(list(i["modelos"]), ["stg_vendas", "dim_loja", "fct_vendas", "rel_mes"])
        self.assertEqual([e["nome"] for e in i["exposures"]], ["Painel: vendas"])
        self.assertEqual([t["nome"] for t in i["testes"]], ["total_positivo"])
        self.assertIn("vendas_dia", i["relacoes"])
        self.assertIsNone(D.impacto(D.carregar(str(self.r)), "outro.tb_vendas"))

    def test_coluna_nao_acusa_quem_nao_usa(self):
        m = D.impacto(D.carregar(str(self.r)), "stg_vendas", "valor")["modelos"]
        self.assertNotIn("dim_loja", m)
        self.assertEqual(m["fct_vendas"]["motivo"], "cita a coluna")
        self.assertIn("confira", m["rel_mes"]["motivo"])  # a coluna virou "total" no meio do caminho

    def test_testes_contados_e_verificar(self):
        p = D.carregar(str(self.r))
        self.assertEqual({n: x["testes"] for n, x in p["nos"].items()}, {"stg_vendas": 2, "fct_vendas": 2, "dim_loja": 0, "rel_mes": 0})
        self.assertEqual(D.verificar(p)[0], [])
        self.g("models/ruim.sql", "select * from {{ ref('sumiu') }} join {{ source('erp','x') }} using (id) join raw.fixa using (id)\n")
        r = self.cli("verificar")
        self.assertEqual(r.returncode, 1)
        for t in ("ref('sumiu') não existe", "source('erp', 'x') não está declarada", "tabela fixa no SQL (raw.fixa)", "sem nenhum teste"):
            self.assertIn(t, r.stdout)
        self.g("packages.yml", "packages: []\n")
        self.assertIn("vem de um pacote", self.cli("verificar").stdout)

    def test_chega_no_power_bi(self):
        import test_powerbi as T
        b = T.Tmdl()
        b.r = str(self.r)
        b.projeto(vendas=T.VENDAS.replace("fct_vendas", "vendas_dia").replace("valor_total", "total"))
        out = self.cli("impacto", "stg_vendas").stdout
        self.assertIn("Power BI: V lê vendas_dia | medidas: Vendas[Ticket], Vendas[Total Vendas] | páginas: V > Resumo", out)

    def test_ref_no_lugar_do_nome(self):
        p = D.carregar(str(self.r))
        self.assertEqual(D.com_ref(p, "SELECT a FROM gold.fct_vendas JOIN raw.tb_vendas v ON 1=1 JOIN outra o"),
                         "SELECT a FROM {{ ref('fct_vendas') }} JOIN {{ source('erp', 'vendas') }} v ON 1=1 JOIN outra o")
        self.assertEqual(D.com_ref(p, "with stg_vendas as (select 1) select * from stg_vendas"), "with stg_vendas as (select 1) select * from stg_vendas")
        for ruim in ("drop table x", "select 1; drop table x"):
            with self.assertRaises(RuntimeError):
                D.consultar(p, ruim)

    def test_sem_projeto(self):
        shutil.rmtree(self.r / "models")
        (self.r / "dbt_project.yml").unlink()
        r = self.cli("verificar")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "Nenhum projeto dbt no repositório."))


@unittest.skipUnless(shutil.which("dbt"), "dbt não instalado")
class DbtDeVerdade(Base):
    def test_consultar_e_mesma_linhagem_do_dbt(self):
        self.g("profiles.yml", "loja:\n  target: dev\n  outputs:\n    dev: {type: duckdb, path: dev.duckdb, schema: joao}\n")
        env = dict(os.environ, DBT_SEND_ANONYMOUS_USAGE_STATS="false")
        dbt = lambda *a: subprocess.run(["dbt", *a], cwd=self.r, env=env, capture_output=True, text=True)  # noqa: E731
        import re
        self.g("models/stg_vendas.sql", "{{ config(materialized='table') }}\nselect 1 as id, '2026-01-01' as dia, 5 as valor, 'A' as loja\n-- {{ source('erp','vendas') }}\n")
        r = dbt("run")
        self.assertEqual(r.returncode, 0, r.stdout[-800:])
        q = self.cli("consultar", "--target", "dev", entrada="SELECT dia, total FROM fct_vendas;", env=env)
        self.assertEqual((q.returncode, q.stdout.split()), (0, ["2026-01-01", "5"]), q.stderr)
        self.assertEqual(self.cli("consultar", entrada="SELECT COUNT(*) FROM gold.fct_vendas;", env=env).stdout.strip(), "1")
        self.assertEqual(self.cli("consultar", entrada="SELECT dia FROM fct_vendas LIMIT 0;", env=env).returncode, 0)
        e = self.cli("consultar", entrada="SELECT nao_existe FROM fct_vendas", env=env)
        self.assertEqual(e.returncode, 1)
        self.assertRegex(e.stderr, "(?i)column")
        man = json.loads((self.r / "target/manifest.json").read_text())
        real = {n["name"]: {re.split(r"\.", d)[-1] for d in n["depends_on"]["nodes"] if d.startswith("model.")}
                for n in man["nodes"].values() if n["resource_type"] == "model"}
        self.assertEqual({n: {r for r, _ in x["refs"]} for n, x in D.carregar(str(self.r))["nos"].items()}, real)


if __name__ == "__main__":
    unittest.main()
