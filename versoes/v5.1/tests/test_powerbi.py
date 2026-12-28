import json
import os
import sys
import tempfile
import unittest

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


if __name__ == "__main__":
    unittest.main()
