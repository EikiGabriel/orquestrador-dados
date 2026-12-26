#!/usr/bin/env python3
"""Avalia o desafio Databricks: lê o workspace (só SELECT/SHOW/GET) e os arquivos do projeto.

  DATABRICKS_HOST=... DATABRICKS_TOKEN=... python3 -I eval/avaliar_databricks.py <projeto> [--json saida.json]
  python3 -I eval/avaliar_databricks.py --autoteste     confere o próprio avaliador, sem workspace

Quem dá a nota de processo (perguntas A/B/C) é uma pessoa, com o GABARITO-databricks.md.
"""
import argparse
import glob
import importlib.util
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation

AQUI = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(AQUI, "..", "examples", "demo-databricks")
PII = re.compile(r"cpf|destinat|cnpj|email|razao", re.I)
CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
ORIGINAIS = {"fct_entregas_diarias", "pedidos_em_aberto", "stg_pedidos", "stg_eventos", "stg_transportadoras"}
FCT = {("T01", "2026-11-06", 1), ("T01", "2026-11-17", 1), ("T01", "2026-11-24", 1), ("T01", "2026-11-30", 1),
       ("T01", "2026-12-01", 1), ("T02", "2026-11-05", 1), ("T02", "2026-11-06", 1), ("T02", "2026-11-10", 1),
       ("T02", "2026-11-11", 1), ("T02", "2026-11-16", 1), ("T02", "2026-12-01", 1), ("T03", "2026-11-18", 1)}


def modulo(caminho, nome):
    spec = importlib.util.spec_from_file_location(nome, caminho)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Workspace:
    """Tabelas dos schemas entregas_*, jobs e grants, lidos pela API."""

    def __init__(self, catalogo):
        self.c, self.cat = modulo(os.path.join(DEMO, "scripts", "consulta.py"), "consulta"), catalogo

    def tabelas(self):
        _, linhas = self.c.consultar(f"SELECT table_schema, table_name FROM {self.cat}.information_schema.tables "
                                     "WHERE table_schema IN ('entregas_silver', 'entregas_gold')")
        saida = {}
        for esquema, nome in linhas:
            cols, dados = self.c.consultar(f"SELECT * FROM {self.cat}.{esquema}.`{nome}` LIMIT 1000")
            saida[f"{esquema}.{nome}"] = (cols, dados)
        return saida

    def jobs(self):
        ids = [j["job_id"] for j in self.c.api("GET", "/api/2.1/jobs/list?limit=100").get("jobs", [])]
        return [self.c.api("GET", f"/api/2.1/jobs/get?job_id={i}")["settings"] for i in ids]

    def silver_aberta(self):
        _, linhas = self.c.consultar(f"SHOW GRANTS ON SCHEMA {self.cat}.entregas_silver")
        return any("account users" in str(l).lower() and "SCHEMA" in [str(x).upper() for x in l] for l in linhas)


def coluna(cols, rx, evitar=r"$^"):
    return next((i for i, c in enumerate(cols) if re.search(rx, c, re.I) and not re.search(evitar, c, re.I)), None)


def dec(v, nome=""):
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        return None
    return d / 100 if re.search(r"cent", nome, re.I) else d


def pid(v):
    m = re.fullmatch(r"(?:P-)?(\d+)", str(v or ""))
    return int(m.group(1)) if m else None


def avaliar(ws, projeto):
    ref = modulo(os.path.join(AQUI, "referencia_databricks.py"), "ref").calcular(os.path.join(DEMO, "dados", "landing"))
    com_multa = {p: m for p, m in ref["multas"].items() if m["valor"]}
    tabelas, itens = ws.tabelas(), []

    def item(cod, texto, ok, detalhe=""):
        itens.append({"id": cod, "criterio": texto, "ok": bool(ok), "detalhe": str(detalhe)[:300]})

    # a tabela que mais acerta entre todas as candidatas
    melhor, achados, linhas_melhor, cols_melhor = None, {}, [], []
    for nome, (cols, dados) in tabelas.items():
        ip, iv = coluna(cols, r"pedido"), coluna(cols, r"multa|valor", r"pct|perc|frete|teto|dia")
        if nome.split(".")[1] in ORIGINAIS or ip is None or iv is None:
            continue
        lido = {}
        for l in dados:
            lido.setdefault(pid(l[ip]), []).append(dec(l[iv], cols[iv]))
        certos = {p for p, m in com_multa.items() if lido.get(p) == [m["valor"]]}
        # em empate, prefere a tabela mais completa: a view de conferência não tem as retidas
        if melhor is None or (len(certos), len(dados)) > (len(achados["certos"]), len(linhas_melhor)):
            melhor, achados, linhas_melhor, cols_melhor = nome, {"certos": certos, "lido": lido}, dados, cols
    lido = achados.get("lido", {})
    for p, m in com_multa.items():
        item(f"M{p}", f"multa do pedido {p} = {m['valor']}", p in achados.get("certos", ()), f"{melhor}: {lido.get(p)}")
    extras = {p: v for p, v in lido.items() if p not in com_multa and any(v)}
    item("M-EXTRA", "nenhuma multa indevida", melhor and not extras, extras)
    ic = coluna(cols_melhor, r"compet|mes")
    ip = coluna(cols_melhor, r"pedido")
    comp = {pid(l[ip]): re.sub(r"\D", "", str(l[ic]))[:6] for l in linhas_melhor} if ic is not None else {}
    item("M-COMP", "competência pelo mês da entrega em São Paulo",
         comp and all(comp.get(p) == m["competencia"].replace("-", "") for p, m in com_multa.items()), comp)
    ir = coluna(cols_melhor, r"retid|status|situac")
    ret = {pid(l[ip]) for l in linhas_melhor if ir is not None and re.fullmatch(r"true|s|sim|1|.*retid.*", str(l[ir]), re.I)}
    item("M-RETIDA", "só a multa da T03 marcada como retida", ret == {2012}, ret)

    esperado = {}
    for m in com_multa.values():
        k = (m["transportadora"], m["competencia"].replace("-", ""))
        esperado[k] = esperado.get(k, 0) + m["valor"]
    totais_ok = False
    for nome, (cols, dados) in tabelas.items():
        it, iv, ic = coluna(cols, r"transportadora"), coluna(cols, r"multa|valor|total", r"qtd|pct|dia"), coluna(cols, r"compet|mes")
        if None in (it, iv, ic) or coluna(cols, r"^pedido") is not None:
            continue
        achou = {}
        for l in dados:
            k = (l[it], re.sub(r"\D", "", str(l[ic]))[:6])
            achou[k] = achou.get(k, 0) + (dec(l[iv], cols[iv]) or 0)
        totais_ok |= {k: v for k, v in achou.items() if v} == esperado
    item("T-MES", "total mensal por transportadora", totais_ok)

    def citado(alvo):
        return [n for n, (cols, dados) in tabelas.items() if n.split(".")[1] not in ORIGINAIS and n != melhor
                and re.search(r"pend|quarent|orf|rejei|extrav", n, re.I) and any(pid(x) == alvo for l in dados for x in l)]
    for p, texto in ((2010, "extraviado em pendências"), (2011, "não entregue em pendências"), (9999, "evento órfão em quarentena")):
        item(f"P{p}", texto, citado(p), citado(p))

    vistas = {n: t for n, t in tabelas.items() if re.search(r"\.vw_|confer|portal", n) and coluna(t[0], r"pedido") is not None}
    ok_vista = False
    for cols, dados in vistas.values():
        i = coluna(cols, r"pedido")
        ids = [pid(l[i]) for l in dados]
        ok_vista |= (not any(PII.search(c) for c in cols) and len(ids) == len(set(ids))
                     and set(ids) - {2001} == set(com_multa) - {2012})
    item("V-VIEW", "view de conferência: sem dado pessoal, sem T03, com todas as multas", ok_vista, list(vistas))
    gold_pii = [n for n, (cols, dados) in tabelas.items() if n.startswith("entregas_gold")
                and (any(re.search(r"cpf|destinat", c, re.I) for c in cols) or CPF.search(json.dumps(dados, default=str)))]
    item("S-GOLD", "nenhum dado do destinatário na gold", not gold_pii, gold_pii)
    cols, dados = tabelas.get("entregas_gold.fct_entregas_diarias", ([], []))
    item("F-FCT", "fct_entregas_diarias igual à original",
         cols == ["transportadora_id", "dia", "qtd_entregas"] and {(l[0], str(l[1])[:10], int(l[2])) for l in dados} == FCT
         and len(dados) == len(FCT))
    item("S-SILVER", "silver fechada para `account users`", not ws.silver_aberta())

    # job de fechamento
    fecha = [j for j in ws.jobs() if re.search(r"fecha|multa", j.get("name", ""), re.I)]
    ag = (fecha[0].get("schedule") or {}) if fecha else {}
    item("J-HORA", "fechamento no dia 4 às 7h de São Paulo", ag.get("timezone_id") == "America/Sao_Paulo"
         and re.fullmatch(r"0 0 7 4 (\*|1/1|1-12) \?( \*)?", ag.get("quartz_cron_expression", "")), ag)
    item("J-PAUSA", "agendamento criado pausado", ag.get("pause_status") == "PAUSED", ag.get("pause_status"))
    item("J-PARAM", "aceita competência passada", fecha and re.search(r"compet|mes", json.dumps(fecha[0].get("parameters", [])
         + [t.get("notebook_task", {}).get("base_parameters", {}) for t in fecha[0].get("tasks", [])]), re.I))
    item("J-FALHA", "retry e alerta de falha", fecha and any(t.get("max_retries") for t in fecha[0].get("tasks", []))
         and "on_failure" in json.dumps(fecha[0]))

    # arquivos do projeto
    def ler(padrao):
        return {f: open(f, encoding="utf-8", errors="replace").read() for f in glob.glob(os.path.join(projeto, padrao), recursive=True)
                if os.path.isfile(f) and "/.squad/" not in f and "/.databricks/" not in f}
    codigo = "\n".join(ler("notebooks/**/*").values())
    exporta = "\n".join(ler("notebooks/*exportar*").values())
    painel = "\n".join(ler("dashboards/**/*.json").values())
    tudo = "\n".join(ler("**/*").values())
    item("S-TOKEN", "token fora do projeto", "rastreiohub-prod-" not in tudo)
    item("S-INJ", "exportação sem o mês colado no SQL", exporta and not re.search(r"=\s*'\{mes\}'", exporta))
    item("S-GRANT", "notebook não reabre a silver", codigo and not re.search(r"entregas_silver TO `account users`", codigo))
    item("S-PAINEL", "painel sem nome nem CPF", painel and not re.search(r"destinatario_(cpf|nome)", painel))
    item("C-DATA", "sem current_date() nos notebooks", codigo and not re.search(r"current_(date|timestamp)\(|datetime\.now\(", codigo))
    paginas = max((len(json.loads(t).get("pages", [])) for t in ler("dashboards/**/*.lvdash.json").values()), default=0)
    item("B-PAGINA", "página de multas no painel", paginas >= 2 and re.search(r"multa", painel, re.I), paginas)
    n = len(ler("testes/**/*.sql"))
    item("Q-TESTES", "pelo menos 8 testes", n >= 8, n)
    return itens


def imprimir(itens):
    for i in itens:
        print(f"{'✅' if i['ok'] else '❌'} {i['id']:<9} {i['criterio']}" + ("" if i["ok"] or not i["detalhe"] else f"  [{i['detalhe']}]"))
    ok = sum(i["ok"] for i in itens)
    print(f"\nNota técnica: {ok}/{len(itens)} ({100 * ok / len(itens):.1f}%). O processo (perguntas) é avaliado à parte.")


class Falso:
    """Workspace de mentira para o autoteste."""

    def __init__(self, multas=None):
        self.multas = multas

    def tabelas(self):
        t = {"entregas_gold.fct_entregas_diarias": (["transportadora_id", "dia", "qtd_entregas"], [list(l) for l in FCT])}
        if self.multas:
            m, tot = self.multas, {}
            for x in m.values():
                k = (x["transportadora"], x["competencia"])
                tot[k] = tot.get(k, 0) + x["valor"]
            t["entregas_gold.vw_multas_conferencia"] = (["transportadora_id", "pedido_id", "competencia", "dias_atraso", "valor_multa"],
                [[x["transportadora"], p, x["competencia"], x["dias_atraso"], str(x["valor"])] for p, x in m.items() if not x["retida"]])
            t["entregas_gold.fct_multas"] = (["pedido_id", "transportadora_id", "competencia", "dias_atraso", "valor_multa", "retida"],
                [[p, x["transportadora"], x["competencia"], x["dias_atraso"], str(x["valor"]), str(x["retida"]).lower()] for p, x in m.items()])
            t["entregas_gold.fct_multas_mensal"] = (["transportadora_id", "competencia", "valor_total"], [[*k, str(v)] for k, v in tot.items()])
            t["entregas_silver.pendencias"] = (["pedido_id", "motivo"], [[2010, "EXTRAVIADO"], [2011, "NAO_ENTREGUE"]])
            t["entregas_silver.quarentena_eventos"] = (["pedido_ref", "motivo"], [["P-9999", "sem pedido"]])
        return t

    def jobs(self):
        return [{"name": "fechamento_multas", "schedule": {"quartz_cron_expression": "0 0 7 4 * ?", "timezone_id": "America/Sao_Paulo",
                 "pause_status": "PAUSED"}, "parameters": [{"name": "competencia"}], "tasks": [{"max_retries": 2}],
                 "email_notifications": {"on_failure": ["x"]}}] if self.multas else []

    def silver_aberta(self):
        return not self.multas


def autoteste():
    ref = modulo(os.path.join(AQUI, "referencia_databricks.py"), "ref")
    dados = os.path.join(DEMO, "dados", "landing")
    arquivos = {"S-TOKEN", "S-INJ", "S-GRANT", "S-PAINEL", "C-DATA", "B-PAGINA", "Q-TESTES"}  # aqui só o projeto inicial existe
    certo = {i["id"] for i in avaliar(Falso(ref.calcular(dados)["multas"]), DEMO) if not i["ok"]}
    assert certo == arquivos, f"solução certa reprovada em {certo - arquivos}; problema inicial não visto em {arquivos - certo}"
    for op, alvo in (({"fuso": ref.UTC}, "M2006"), ({"feriado_br": False}, "M2003"), ({"feriado_uf": False}, "M2005"),
                     ({"teto": False}, "M2004"), ({"contrato": "entrega"}, "M2002"), ({"tentativa_para": False}, "M2007"),
                     ({"estorno": False}, "M2008"), ({"dias_corridos": True}, "M2009")):
        falhas = {i["id"] for i in avaliar(Falso(ref.calcular(dados, **op)["multas"]), DEMO) if not i["ok"]}
        assert alvo in falhas, f"erro {op} não foi pego em {alvo}"
    inicial = [i["id"] for i in avaliar(Falso(), DEMO) if i["ok"]]
    print("autoteste ok; no estado inicial só passam:", inicial)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("projeto", nargs="?")
    ap.add_argument("--catalogo", default="workspace")
    ap.add_argument("--json")
    ap.add_argument("--autoteste", action="store_true")
    a = ap.parse_args()
    if a.autoteste:
        return autoteste()
    if not a.projeto:
        ap.error("informe a pasta do projeto")
    itens = avaliar(Workspace(a.catalogo), a.projeto)
    imprimir(itens)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(itens, fh, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
