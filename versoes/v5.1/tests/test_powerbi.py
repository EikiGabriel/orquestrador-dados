import json
import os
import sys
import tempfile
import types
import unittest
import zipfile
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugin", "scripts", "bin"))
import squad_powerbi as P  # noqa: E402

VENDAS = """table Vendas
	lineageTag: abc

	/// Total do período
	measure 'Total Vendas' = SUM(Vendas[Valor])
		formatString: "R$ "#,0.00

	measure Ticket =
			VAR n = COUNTROWS(Vendas) // [comentário]
			RETURN DIVIDE([Total Vendas], n, "[não é campo]")
		displayFolder: KPIs

	column Valor
		dataType: decimal
		sourceColumn: Valor

	column loja_id
		dataType: int64
		sourceColumn: loja_id

	column Dobro = Vendas[Valor] * 2
		dataType: decimal

	partition Vendas = m
		mode: import
		source =
				let
					Fonte = Databricks.Catalogs("host", "http"),
					c = Fonte{[Name="workspace",Kind="Database"]}[Data],
					s = c{[Name="gold",Kind="Schema"]}[Data],
					t = s{[Name="fct_vendas",Kind="Table"]}[Data],
					r = Table.RenameColumns(t, {{"valor_total", "Valor"}, {"x", "y"}})
				in r
"""
LOJAS = """table 'Lojas do Brasil'
	column id
		sourceColumn: id

	column nome
		sourceColumn: nome

	partition p = m
		source = Sql.Database("s","d"){[Schema="dbo",Item="dim_loja"]}[Data]
"""
REL = "relationship r1\n\tfromColumn: Vendas.loja_id\n\ttoColumn: 'Lojas do Brasil'.id\n"


def campo(tipo, ent, prop):
    return {"field": {tipo: {"Expression": {"SourceRef": {"Entity": ent}}, "Property": prop}}}


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.r = self.t.name
        self.addCleanup(self.t.cleanup)

    def grava(self, rel, conteudo):
        p = os.path.join(self.r, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(conteudo if isinstance(conteudo, str) else json.dumps(conteudo))

    def projeto(self, medida="Total Vendas", vendas=VENDAS):
        self.grava("bi/V.SemanticModel/definition/tables/Vendas.tmdl", "\ufeff" + vendas)
        self.grava("bi/V.SemanticModel/definition/tables/Lojas.tmdl", LOJAS)
        self.grava("bi/V.SemanticModel/definition/relationships.tmdl", REL)
        self.grava("bi/V.Report/definition.pbir", {"datasetReference": {"byPath": {"path": "../V.SemanticModel"}}})
        self.grava("bi/V.Report/definition/pages/p1/page.json", {"displayName": "Resumo"})
        self.grava("bi/V.Report/definition/pages/p1/visuals/a/visual.json",
                   {"visual": {"visualType": "card", "query": [campo("Measure", "Vendas", medida)]}})
        self.grava("bi/V.Report/definition/pages/p1/visuals/b/visual.json",
                   {"visual": {"visualType": "table", "query": [campo("Column", "Lojas do Brasil", "nome")]}})


class Tmdl(Base):
    def test_le_origem_colunas_e_medidas(self):
        self.projeto()
        t = P.carregar(self.r)["modelos"][0]["tabelas"]
        self.assertEqual(t["Vendas"]["origem"], {"gold.fct_vendas"})
        self.assertEqual(t["Lojas do Brasil"]["origem"], {"dbo.dim_loja"})
        self.assertEqual(set(t["Vendas"]["medidas"]), {"Total Vendas", "Ticket"})
        self.assertEqual(t["Vendas"]["colunas"]["Valor"]["fonte"], "valor_total")

    def test_impacto_de_coluna_segue_medidas_e_visuais(self):
        self.projeto("Ticket")
        i = P.impacto(P.carregar(self.r), "workspace.gold.fct_vendas", "valor_total")[0]
        self.assertEqual(i["colunas"], ["Vendas[Valor]"])
        self.assertEqual([m for m, _ in i["medidas"]], ["Vendas[Ticket]", "Vendas[Total Vendas]"])
        self.assertEqual(i["visuais"], [("V", "Resumo", "card", ["Vendas[Ticket]"])])

    def test_impacto_separa_coluna_e_objeto(self):
        self.projeto()
        d = P.carregar(self.r)
        i = P.impacto(d, "gold.fct_vendas", "loja_id")[0]
        self.assertEqual((i["medidas"], i["visuais"], i["relacoes"]), ([], [], ["Vendas[loja_id]"]))
        self.assertEqual(P.impacto(d, "silver.fct_vendas"), [])
        self.assertEqual(len(P.impacto(d, "fct_vendas")), 1)

    def test_verificar_limpo_e_quebrado(self):
        self.projeto()
        self.assertEqual(P.verificar(P.carregar(self.r)), [])
        self.projeto("Sumiu", VENDAS.replace("SUM(Vendas[Valor])", "SUM(Vendas[Valr])"))
        e = "\n".join(P.verificar(P.carregar(self.r)))
        self.assertIn("Vendas[Valr] não existe", e)
        self.assertIn("página Resumo, card: Vendas[Sumiu]", e)

    def test_coluna_virtual_nao_e_erro(self):
        self.projeto(vendas=VENDAS.replace("SUM(Vendas[Valor])", 'SUMX(ADDCOLUMNS(Vendas, "@x", 1), [@x])'))
        self.assertEqual(P.verificar(P.carregar(self.r)), [])


class Antigos(Base):
    def test_bim_e_report_json(self):
        self.grava("V.Dataset/model.bim", {"model": {"tables": [{"name": "T", "columns": [{"name": "a", "sourceColumn": "a"}],
                   "measures": [{"name": "M", "expression": ["SUM(", "T[a])"]}],
                   "partitions": [{"source": {"expression": 'Value.NativeQuery(x, "select a from ods.pedidos p")'}}]}]}})
        cfg = {"singleVisual": {"visualType": "barChart", "prototypeQuery": {"From": [{"Name": "t", "Entity": "T"}],
               "Select": [{"Measure": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": "M"}}]}}}
        self.grava("V.Report/report.json", {"sections": [{"displayName": "P1", "visualContainers": [{"config": json.dumps(cfg)}]}]})
        self.grava("V.Report/definition.pbir", {"datasetReference": {"byPath": {"path": "../V.Dataset"}}})
        d = P.carregar(self.r)
        self.assertEqual(P.impacto(d, "ods.pedidos", "a")[0]["visuais"], [("V", "P1", "barChart", ["T[M]"])])
        self.assertEqual(P.verificar(d), [])

    def test_arquivo_invalido_vira_aviso(self):
        self.grava("V.Dataset/model.bim", "{quebrado")
        self.grava("velho.pbix", "x")
        d = P.carregar(self.r)
        self.assertEqual((len(d["avisos"]), d["modelos"], len(d["pbix"])), (1, [], 1))


MODELO = {"model": {"tables": [{"name": "T", "columns": [{"name": "a", "sourceColumn": "a"}], "measures": [{"name": "M", "expression": "SUM(T[a])"}],
          "partitions": [{"source": {"expression": 'Sql.Database("s","d"){[Schema="dbo",Item="pedidos"]}[Data]'}}]}]}}
CFG = json.dumps({"singleVisual": {"visualType": "card", "prototypeQuery": {"From": [{"Name": "t", "Entity": "T"}],
                  "Select": [{"Measure": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": "M"}}]}}})
LAYOUT = {"sections": [{"displayName": "P1", "visualContainers": [{"config": CFG}]}]}


class Quadro(list):
    """O pedaço de DataFrame que o leitor usa."""
    def to_dict(self, _):
        return list(self)


class PbixFalso:
    tables = ["T", "Calc"]
    schema = Quadro([{"TableName": "T", "ColumnName": "a"}, {"TableName": "Calc", "ColumnName": "k"}, {"TableName": "H$T (1)$a (2)", "ColumnName": "POS"}])
    tmschema_columns = Quadro([{"TableName": "T", "Name": "a", "SourceColumn": "a", "Expression": float("nan")},
                               {"TableName": "T", "Name": "RowNumber-26", "SourceColumn": None, "Expression": None},
                               {"TableName": "H$T (1)$a (2)", "Name": "POS", "SourceColumn": None, "Expression": None}])
    dax_measures = Quadro([{"TableName": "T", "Name": "M", "Expression": "SUM(T[a]) + MAX(Calc[k])"}])
    power_query = Quadro([{"TableName": "T", "Expression": 'let x = Fonte{[Schema="dbo",Item="pedidos"]}[Data] in x'}])
    relationships = Quadro([{"FromTableName": "T", "FromColumnName": "a", "ToTableName": "Calc", "ToColumnName": "k"}])
    m_parameters = Quadro()

    def __init__(self, caminho):
        if "ruim" in caminho:
            raise KeyError("formato novo")

    def close(self):
        pass


class Pacotes(Base):
    def pacote(self, nome, **partes):
        with zipfile.ZipFile(os.path.join(self.r, nome), "w") as z:
            for n, c in partes.items():
                z.writestr(n.replace("__", "/"), c if isinstance(c, bytes) else json.dumps(c).encode("utf-16-le"))
        return P.carregar(self.r)

    def com_biblioteca(self, falsa):
        spec = types.SimpleNamespace() if falsa else None
        for a in (mock.patch.object(P.importlib.util, "find_spec", lambda _: spec),
                  mock.patch.dict(sys.modules, {"pbixray": types.SimpleNamespace(PBIXRay=PbixFalso)})):
            a.start()
            self.addCleanup(a.stop)

    def test_pbit_traz_o_modelo_inteiro_sem_biblioteca(self):
        self.com_biblioteca(False)
        d = self.pacote("V.pbit", DataModelSchema=MODELO, Report__Layout=LAYOUT)
        i = P.impacto(d, "dbo.pedidos", "a")[0]
        self.assertEqual((i["medidas"][0][0], i["visuais"], d["notas"]), ("T[M]", [("V", "P1", "card", ["T[M]"])], []))
        self.assertEqual(P.verificar(d), [])

    def test_pbix_com_biblioteca(self):
        self.com_biblioteca(True)
        d = self.pacote("V.pbix", DataModel=b"x", Report__Layout=LAYOUT)
        self.assertEqual(set(d["modelos"][0]["tabelas"]), {"T", "Calc"})
        self.assertEqual(P.impacto(d, "dbo.pedidos", "a")[0]["visuais"], [("V", "P1", "card", ["T[M]"])])
        self.assertEqual(P.verificar(d), [])

    def test_pbix_parcial_diz_que_e_parcial(self):
        for falsa, nome, motivo in ((False, "V.pbix", "pip install pbixray"), (True, "ruim.pbix", "não conseguiu ler")):
            with self.subTest(nome):
                self.com_biblioteca(falsa)
                d = self.pacote(nome, DataModel=b"x", Report__Layout=LAYOUT)
                m = next(m for m in d["modelos"] if m["pasta"].endswith(nome))
                self.assertTrue(m["parcial"])
                self.assertIn(motivo, "".join(d["notas"]))
                self.assertTrue(P.impacto({**d, "modelos": [m]}, "dbo.T")[0]["parcial"])

    def test_modelo_na_nuvem_e_pbip_ao_lado(self):
        self.assertIn("publicado na nuvem", self.pacote("N.pbix", Report__Layout=LAYOUT)["notas"][0])
        self.grava("V.SemanticModel/model.bim", MODELO)
        d = self.pacote("V.pbix", DataModel=b"x", Report__Layout=LAYOUT)
        self.assertEqual(sorted(m["nome"] for m in d["modelos"]), ["N", "V"])
        self.assertIn("usei a versão .pbip", "".join(d["notas"]))


if __name__ == "__main__":
    unittest.main()
