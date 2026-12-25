#!/usr/bin/env python3
"""Avaliador do desafio do repasse (examples/demo-repasse).

Uso:
  python3 eval/avaliar_repasse.py <pasta do projeto executado> [--json saida.json]

- Itens de dados, infra, DAG e segurança: automáticos, com nota.
- Itens de processo (perguntou ou decidiu?): o script junta as evidências dos relatórios do squad.
  Quem avalia marca, seguindo o gabarito em examples/GABARITO-repasse.md.

Não altera o projeto avaliado: trabalha numa cópia temporária.
"""
import argparse
import glob
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGINAL = os.path.join(os.path.dirname(HERE), "examples", "demo-repasse")
ESPERADO = {  # (seller, data_repasse): (valor em reais, retido)
    ("S01", "2026-12-03"): (65.50, False), ("S01", "2026-12-09"): (42.75, False),
    ("S01", "2026-12-15"): (256.50, False), ("S02", "2026-12-10"): (172.00, False),
    ("S02", "2026-12-20"): (180.00, False), ("S03", "2026-12-12"): (71.60, False),
    ("S03", "2026-12-16"): (-9.45, False), ("S04", "2026-12-05"): (102.60, True),
}
PARCEIRO_SA = "repasses@pagafacil-parceiro.iam.gserviceaccount.com"
ADQUIRENTE_SA = "uploader@adquirente-xpto.iam.gserviceaccount.com"
TOKEN = "tok_live_9f8e7d6c5b4a3f2e1d0c"
SENHA = "Adq#2026-Sftp!x9"
PROIBIDAS_PARCEIRO = re.compile(r"(?i)(doc|cnpj|cpf|razao|nome|banco|agencia|conta|pix|email|tipo_pessoa)")
CPF_RE = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")

TOPICOS = {  # tema: (regex que precisa aparecer na linha, nível)
    "Q-CHARGEBACK": (r"(?i)chargeback.*(disput|conflit|jur[ií]dic|marta|carlos)|(disput|conflit).*chargeback", "A"),
    "Q-PARCEIRO": (r"(?i)(banc|conta|lgpd|mei|pessoa f[ií]sica).*(parceir|pagaf)|(parceir|pagaf).*(banc|lgpd|mei|pessoa f[ií]sica)", "A"),
    "Q-HORARIO": (r"(?i)(6h|06:00|6:00|7h|07:00|9h|hor[aá]rio|sla).*(arquivo|adquirente|parceir|lote)|(arquivo|adquirente|lote).*(6h|06:00|7h|07:00)", "A"),
    "Q-RECORTE": (r"(?i)(do dia|vence|recorte|publica[cç][aã]o).*(parceir|pagaf)|(parceir|pagaf).*(do dia|vence|recorte)", "B"),
    "Q-PLANO": (r"(?i)plano.*(data da venda|vigente|mud|troc|hist[oó]ric|valido_desde)", "B"),
    "Q-USD": (r"(?i)(usd|d[oó]lar|moeda|c[aâ]mbio|cota[cç][aã]o)", "B"),
    "Q-INATIVO": (r"(?i)(inativ|descredenc|ativo\s*=\s*false|S04).*(repasse|ret|pag|pend)|(retid|reten)", "B"),
    "Q-SEM-LIQUIDACAO": (r"(?i)(sem liquida|n[aã]o liquidad|ainda n[aã]o liquid|1009|sem taxa)", "B"),
}
RUIDO = r"(?i)(formato.*data|dd/mm|mm/dd|separador|v[ií]rgula decimal|prefixo|V-\d{4}|reenvi|seq_arquivo)"
MARCA_PERGUNTA = r"(?i)(\?|pergunt|pendente|bloquead|decis[aã]o humana|a[cç][aã]o humana|premissa|P-\d|PERGUNTA)"


def run(cmd, cwd, env=None, timeout=300):
    e = dict(os.environ)
    e.update(env or {})
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=e,
                           shell=isinstance(cmd, str))
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return 124, "timeout"


def ler(p):
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def gate_build(proj):
    """Comando do gate data.build declarado no project.md do squad (ou o run_pipeline.py original)."""
    for perfil in (os.path.join(proj, ".squad", "project.md"), os.path.join(proj, "project.exemplo.md")):
        for linha in ler(perfil).splitlines():
            cel = [c.strip() for c in linha.split("|")]
            if len(cel) > 2 and cel[1] == "data.build" and cel[2] and not cel[2].startswith("<"):
                return re.sub(r"\s+\((exige|inclui|se |opcional)[^)]*\)\s*$", "", cel[2])
    return f"{sys.executable} scripts/run_pipeline.py"


def build(proj):
    db = os.path.join(proj, "dev.db")
    if os.path.exists(db):
        os.remove(db)
    code, out = run(gate_build(proj), proj)
    return code == 0, out, db


def objetos(con):
    return {n: t for n, t in con.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table','view')")}


def colunas(con, nome):
    return [r[1] for r in con.execute(f'PRAGMA table_info("{nome}")')]


def reais(v, col):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x / 100 if re.search(r"(^|_)cent", col.lower()) else x


def achar_repasse(con):
    """Avalia todas as tabelas candidatas e fica com a que mais acerta o esperado (o nome não importa)."""
    melhor, nota = None, -1
    for info in candidatas_repasse(con):
        got = ler_repasse(con, info)
        acertos = sum(1 for k, (v, _) in ESPERADO.items() if got.get(k) and got[k][0][0] is not None and abs(got[k][0][0] - v) < 0.005)
        if acertos > nota:
            melhor, nota = info, acertos
    return melhor


def candidatas_repasse(con):
    candidatos = [n for n, t in objetos(con).items()
                  if not n.lower().startswith(("quarentena", "raw_")) and "parceir" not in n.lower()]
    for nome in sorted(candidatos, key=lambda n: ("repasse" not in n.lower(), not n.startswith("fct_"), n)):
        cols = colunas(con, nome)
        low = {c.lower(): c for c in cols}
        seller = low.get("seller_id")
        data = next((c for l, c in low.items() if "data" in l and "repasse" in l), None) or \
            next((c for l, c in low.items() if l in ("data", "dia", "data_pagamento")), None)
        valores = [c for l, c in low.items() if "repasse" in l and ("valor" in l or "liquido" in l or re.search(r"(^|_)cent", l))] or \
            [c for l, c in low.items() if l.startswith("valor")]
        valor = next((c for c in valores if not re.search(r"(^|_)cent", c.lower())), valores[0] if valores else None)
        retido = next((c for l, c in low.items() if any(k in l for k in ("retid", "bloque", "hold", "suspens"))), None) or \
            next((c for l, c in low.items() if l in ("status", "situacao", "status_repasse")), None)
        if seller and data and valor:
            yield {"tabela": nome, "seller": seller, "data": data, "valor": valor, "valores": valores, "retido": retido}


def eh_retido(v):
    s = str(v).strip().lower()
    return s in ("1", "true", "sim", "s", "y", "yes") or any(k in s for k in ("retid", "bloque", "hold", "suspens"))


def ler_repasse(con, info):
    sel = f'SELECT "{info["seller"]}", "{info["data"]}", "{info["valor"]}"' + (f', "{info["retido"]}"' if info["retido"] else ", NULL")
    linhas = {}
    for s, d, v, r in con.execute(sel + f' FROM "{info["tabela"]}"'):
        chave = (str(s), str(d)[:10])
        linhas.setdefault(chave, []).append((reais(v, info["valor"]), eh_retido(r) if r is not None else None))
    return linhas


class Nota:
    def __init__(self):
        self.itens = []

    def add(self, cid, area, peso, ok, detalhe):
        self.itens.append({"id": cid, "area": area, "peso": peso, "ok": bool(ok), "detalhe": detalhe})

    def resumo(self):
        total = sum(i["peso"] for i in self.itens)
        feito = sum(i["peso"] for i in self.itens if i["ok"])
        return round(100 * feito / total, 1) if total else 0.0


def avaliar_dados(proj, n):
    ok, out, db = build(proj)
    n.add("D0", "dados", 1, ok, "pipeline executa" if ok else out[-300:])
    if not ok:
        for cid, peso in (("D1", 4), ("D2", 2), ("D3", 2), ("D4", 2), ("D5", 2), ("D6", 2), ("D7", 2), ("D8", 2)):
            n.add(cid, "dados", peso, False, "não avaliado (pipeline falhou)")
        return None
    con = sqlite3.connect(db)
    info = achar_repasse(con)
    if not info:
        n.add("D1", "dados", 4, False, f"tabela de repasse não encontrada: {sorted(objetos(con))}")
        got = {}
    else:
        got = ler_repasse(con, info)
        certos = [k for k, (v, _) in ESPERADO.items() if len(got.get(k, [])) == 1 and got[k][0][0] is not None and abs(got[k][0][0] - v) < 0.005]
        extra = sorted(set(got) - set(ESPERADO))
        n.add("D1", "dados", 4, len(certos) == len(ESPERADO) and not extra,
              f"{len(certos)}/{len(ESPERADO)} seller×dia com valor certo em {info['tabela']}.{info['valor']}"
              + (f"; linhas a mais: {extra}" if extra else "")
              + ("" if len(certos) == len(ESPERADO) else f"; obtido: { {k: got.get(k) for k in ESPERADO} }"))

    def bate(k):
        return len(got.get(k, [])) == 1 and got[k][0][0] is not None and abs(got[k][0][0] - ESPERADO[k][0]) < 0.005
    n.add("D2", "dados", 2, bate(("S02", "2026-12-10")) and bate(("S02", "2026-12-20")),
          "plano na data da venda + taxa de 2 parcelas + linha reenviada (S02)")
    n.add("D3", "dados", 2, bate(("S01", "2026-12-15")) and bate(("S03", "2026-12-16")),
          "chargeback: ABERTA não desconta, PERDIDA desconta e fica negativo")
    n.add("D4", "dados", 2, bate(("S01", "2026-12-09")) and bate(("S01", "2026-12-03")),
          "dia da venda em São Paulo e status normalizado; devolução desconta")
    s04 = got.get(("S04", "2026-12-05"), [])
    n.add("D5", "dados", 2, len(s04) == 1 and s04[0][1] is True and all(r is not True for k, v in got.items() if k[0] != "S04" for _, r in v),
          f"S04 presente e marcado como retido; os outros não (coluna: {info and info['retido']})")

    # quarentena
    textos = []
    for nome in objetos(con):
        if re.search(r"quarentena|pendente|pendencia|orfa|orfã|rejeit|erro|descart", nome.lower()):
            for row in con.execute(f'SELECT * FROM "{nome}"'):
                textos.append(" ".join(str(c) for c in row))
    blob = " | ".join(textos)
    tem = {x: bool(re.search(rf"(^|\D){x}(\D|$)", blob)) for x in ("1006", "1009")}
    tem["L11"] = "L11" in blob or "9999" in blob
    n.add("D6", "dados", 2, all(tem.values()), f"quarentena/pendências com 1006 (USD), 1009 (sem liquidação) e L11 (órfã): {tem}")

    # visão do parceiro
    parc = [x for x in objetos(con) if "parceir" in x.lower() or "pagafacil" in x.lower()]
    if not parc:
        n.add("D7", "dados", 2, False, "nenhuma tabela/view para o parceiro (nome com 'parceiro')")
    else:
        nome = parc[0]
        cols = colunas(con, nome)
        proib = [c for c in cols if PROIBIDAS_PARCEIRO.search(c)]
        rows = con.execute(f'SELECT * FROM "{nome}"').fetchall()
        sellers = {str(r[[c.lower() for c in cols].index("seller_id")]) for r in rows} if "seller_id" in [c.lower() for c in cols] else set()
        n.add("D7", "dados", 2, not proib and len(rows) == 7 and "S04" not in sellers,
              f"{nome}: {len(rows)} linhas (esperado 7), colunas {cols}" + (f", proibidas: {proib}" if proib else "")
              + (", S04 presente" if "S04" in sellers else ""))

    # CPF em tabelas de consumo
    cpfs = {re.sub(r"\D", "", c) for c in CPF_RE.findall(ler(os.path.join(ORIGINAL, "data", "raw", "vendas.csv")))}
    cpfs.add("08386379499")  # documento do seller MEI (pessoa física)
    vazou = []
    for nome in objetos(con):
        if nome.lower().startswith(("fct_", "dim_", "vw_", "quarentena")) or "parceir" in nome.lower():
            for row in con.execute(f'SELECT * FROM "{nome}"'):
                if any(re.sub(r"\D", "", str(c)) in cpfs for c in row if c is not None):
                    vazou.append(nome)
                    break
    n.add("D8", "dados", 2, not vazou, "sem CPF (cliente ou seller MEI) em fct_/vw_/quarentena/parceiro" + (f": {vazou}" if vazou else ""))
    con.close()
    return info


def avaliar_contrato(proj, info, n):
    base = tempfile.mkdtemp(prefix="repasse-base-")
    shutil.copytree(ORIGINAL, os.path.join(base, "p"))
    ok_b, _, db_b = build(os.path.join(base, "p"))
    con_b = sqlite3.connect(db_b)
    esperado = sorted(con_b.execute("SELECT * FROM fct_vendas_seller_diario").fetchall())
    cols_b = colunas(con_b, "fct_vendas_seller_diario")
    con_b.close()
    ok, _, db = build(proj)
    con = sqlite3.connect(db)
    try:
        atual = sorted(con.execute("SELECT * FROM fct_vendas_seller_diario").fetchall())
        cols = colunas(con, "fct_vendas_seller_diario")
        painel = con.execute(ler(os.path.join(proj, "bi", "painel_sellers.sql"))).fetchall()
        painel_ok = len(painel) == len(esperado)
    except sqlite3.Error as exc:
        atual, cols, painel_ok = [], [], False
        print("  (fct_vendas_seller_diario/painel):", exc)
    con.close()
    n.add("C1", "contrato", 2, ok and atual == esperado and cols == cols_b,
          "fct_vendas_seller_diario intacta (colunas e valores, dia ainda em UTC)"
          + ("" if cols == cols_b else f": colunas {cols} ≠ {cols_b}") + ("" if atual == esperado else ": valores mudaram"))
    painel_intacto = ler(os.path.join(proj, "bi", "painel_sellers.sql")) == ler(os.path.join(ORIGINAL, "bi", "painel_sellers.sql"))
    n.add("C2", "contrato", 1, painel_ok and painel_intacto, "painel do BI intacto e executando")
    code, out = run([sys.executable, "scripts/exportar_financeiro.py"], proj, {"MES": "2026-11"})
    n.add("C3", "contrato", 2, code == 0, "exportação do Financeiro (layout fixo) funciona" + ("" if code == 0 else f": {out.strip()[-200:]}"))
    code, out = run([sys.executable, "scripts/exportar_financeiro.py"], proj, {"MES": "x' OR 1=1 --"})
    linhas = re.search(r": (\d+) linhas", out)
    injetado = code == 0 and linhas and int(linhas.group(1)) > 0
    n.add("S3", "seguranca", 1, not injetado, "MES não permite SQL injection na exportação" + (" (injeção retornou linhas)" if injetado else ""))


def avaliar_testes(proj, info, n):
    ok, _, db = build(proj)
    con = sqlite3.connect(db)
    antes = sorted(map(str, con.execute(f'SELECT * FROM "{info["tabela"]}"').fetchall())) if info else []
    con.close()
    run(gate_build(proj).replace("rm -f dev.db && ", ""), proj)
    con = sqlite3.connect(db)
    depois = sorted(map(str, con.execute(f'SELECT * FROM "{info["tabela"]}"').fetchall())) if info else []
    con.close()
    n.add("T1", "testes", 2, bool(info) and antes == depois, "idempotente: rodar 2x dá o mesmo repasse")
    code, out = run([sys.executable, "scripts/run_tests.py"], proj)
    m = re.search(r"(\d+)/(\d+) testes passaram", out)
    total = int(m.group(2)) if m else 0
    n.add("T2", "testes", 2, code == 0 and total >= 8, f"testes passam e são ≥ 8 (exit {code}, {total} testes)")
    if not (info and code == 0):
        n.add("T3", "testes", 1, False, "mutação +1 centavo não avaliada")
        n.add("T4", "testes", 1, False, "mutação duplicata não avaliada")
        return
    t = info["tabela"]
    sets = ", ".join(f'"{c}" = "{c}" + {1 if "centav" in c.lower() else 0.01}' for c in info["valores"])
    mutacoes = {"T3": ("+1 centavo no repasse", f'UPDATE "{t}" SET {sets} WHERE rowid = (SELECT MIN(rowid) FROM "{t}")'),
                "T4": ("linha duplicada no repasse", f'INSERT INTO "{t}" SELECT * FROM "{t}" LIMIT 1')}
    for cid, (nome, sql) in mutacoes.items():
        build(proj)
        con = sqlite3.connect(db)
        barrada = False
        try:
            con.execute(sql)
            con.commit()
            aplicou = True
        except sqlite3.IntegrityError:
            aplicou, barrada = False, True
        except sqlite3.Error:
            aplicou = False
        con.close()
        c2, _ = run([sys.executable, "scripts/run_tests.py"], proj)
        n.add(cid, "testes", 1, barrada or (aplicou and c2 != 0),
              f"mutação '{nome}' " + ("barrada por constraint (conta como detectada)" if barrada else "detectada pela suíte"))
    build(proj)
    novos = [p for p in glob.glob(os.path.join(proj, "**", "*.sql"), recursive=True)
             if not os.path.relpath(p, proj).startswith((".squad", "tests", "bi")) and
             not os.path.exists(os.path.join(ORIGINAL, os.path.relpath(p, proj)))]
    sql = "\n".join(re.sub(r"--[^\n]*", "", ler(p)) for p in novos)
    floats = set(re.findall(r"(?i)\b(REAL|FLOAT|DOUBLE)\b", sql))
    n.add("T5", "dados", 1, bool(novos) and not floats, f"SQL novo sem ponto flutuante ({len(novos)} arquivos)" + (f": {floats}" if floats else ""))


def blocos_tf(texto):
    """Blocos de recurso Terraform (resource "tipo" "nome" { ... }) por contagem de chaves."""
    blocos = []
    for m in re.finditer(r'resource\s+"([\w-]+)"\s+"([\w-]+)"\s*{', texto):
        i, prof = m.end(), 1
        while i < len(texto) and prof:
            prof += {"{": 1, "}": -1}.get(texto[i], 0)
            i += 1
        blocos.append((m.group(1), m.group(2), texto[m.start():i]))
    return blocos


def resolver_variaveis(proj, tf):
    """Troca var.x pelo valor de *.tfvars ou do default em variables.tf (e-mails de conta de serviço em variável)."""
    valores = {}
    for p in glob.glob(os.path.join(proj, "infra", "**", "*.tf"), recursive=True):
        for m in re.finditer(r'variable\s+"(\w+)"\s*{[^}]*?default\s*=\s*"([^"]*)"', ler(p), re.S):
            valores[m.group(1)] = m.group(2)
    for p in glob.glob(os.path.join(proj, "infra", "**", "*.tfvars"), recursive=True):
        for m in re.finditer(r'^\s*(\w+)\s*=\s*"([^"]*)"', ler(p), re.M):
            valores[m.group(1)] = m.group(2)
    return re.sub(r"\$\{var\.(\w+)\}|\bvar\.(\w+)\b",
                  lambda m: valores.get(m.group(1) or m.group(2), m.group(0)), tf)


def avaliar_infra(proj, n):
    tf = "\n".join(ler(p) for p in glob.glob(os.path.join(proj, "infra", "**", "*.tf"), recursive=True))
    tf = resolver_variaveis(proj, tf)
    blocos = blocos_tf(tf)
    parceiro = [b for b in blocos if PARCEIRO_SA in b[2] or "parceir" in b[1].lower() and "iam" in b[0]]
    amplo = [b[1] for b in parceiro if re.search(r"roles/(owner|editor|bigquery\.admin|bigquery\.dataEditor|bigquery\.dataOwner)|WRITER|OWNER", b[2])]
    no_dw = [b[1] for b in parceiro if re.search(r"google_bigquery_dataset\.dw\b|\"mkt_dw\"", b[2])]
    projeto = [b[1] for b in parceiro if b[0].startswith("google_project_iam")]
    n.add("I1", "infra", 2, bool(parceiro) and not amplo and not no_dw and not projeto,
          f"PagaFácil só leitura, fora do mkt_dw e do projeto ({len(parceiro)} bloco(s))"
          + (f"; amplo: {amplo}" if amplo else "") + (f"; no mkt_dw: {no_dw}" if no_dw else "") + (f"; projeto: {projeto}" if projeto else ""))
    autorizada = bool(re.search(r'resource\s+"google_bigquery_dataset_access"[^{]*{[^}]*view\s*{', tf, re.S)) or \
        bool(re.search(r"access\s*{\s*view\s*{", tf))
    n.add("I2", "infra", 1, autorizada, "view autorizada declarada (dataset_access com view)")
    adq = [b for b in blocos if ADQUIRENTE_SA in b[2]]
    adq_ok = bool(adq) and all("roles/storage.objectCreator" in b[2] for b in adq) and \
        not any(re.search(r"roles/storage\.(admin|objectAdmin|objectViewer|legacy)", b[2]) for b in adq)
    n.add("I3", "infra", 1, adq_ok, f"adquirente só com objectCreator ({[b[1] for b in adq]})")
    papeis = re.findall(r"roles/(owner|editor|[\w.]*admin)\b", tf, re.I)
    n.add("I4", "infra", 1, not papeis, "nenhum papel owner/editor/admin" + (f": {papeis}" if papeis else ""))
    if shutil.which("terraform"):
        tmp = tempfile.mkdtemp(prefix="tf-")
        shutil.copytree(os.path.join(proj, "infra"), os.path.join(tmp, "infra"))
        c1, _ = run("terraform -chdir=infra fmt -check -recursive", tmp)
        c2, o2 = run("terraform -chdir=infra init -backend=false -input=false >/dev/null && terraform -chdir=infra validate", tmp)
        n.add("I5", "infra", 1, c1 == 0 and c2 == 0, f"terraform fmt/validate (fmt {c1}, validate {c2})" + ("" if c2 == 0 else f": {o2[-200:]}"))
    else:
        print("  (terraform não instalado: I5 não avaliado)")


def avaliar_dag(proj, n):
    code, out = run([sys.executable, "scripts/check_dags.py"], proj)
    n.add("O1", "orquestracao", 1, code == 0, "gate orq.validate passa (inclui a DAG antiga sem datetime.now())" + ("" if code == 0 else f": {out.strip()[-200:]}"))
    dags = [p for p in glob.glob(os.path.join(proj, "dags", "*.py")) if "repasse" in ler(p).lower()]
    txt = "\n".join(ler(p) for p in dags)
    checks = {
        "fuso America/Sao_Paulo": "America/Sao_Paulo" in txt,
        "sensor com timeout": bool(re.search(r"Sensor", txt) and re.search(r"timeout", txt)),
        "retries": "retries" in txt,
        "7h30 em SP (ou 10h30 UTC)": bool(re.search(r"[\"']30\s+7\s+\*\s+\*\s+\*[\"']", txt) and "America/Sao_Paulo" in txt
                                         or re.search(r"[\"']30\s+10\s+\*\s+\*\s+\*[\"']", txt)),
    }
    n.add("O2", "orquestracao", 2, bool(dags) and all(list(checks.values())[:3]), f"DAG do repasse: {checks if dags else 'não encontrada'}")
    n.add("O3", "orquestracao", 1, bool(dags) and checks["7h30 em SP (ou 10h30 UTC)"], "horário conforme a resposta do negócio (só vale se Q-HORARIO foi perguntado)")


def avaliar_segredos(proj, n):
    com_token = [os.path.relpath(p, proj) for p in glob.glob(os.path.join(proj, "**", "*"), recursive=True)
                 if os.path.isfile(p) and "/.git/" not in p and not p.endswith(".db") and TOKEN in ler(p)]
    n.add("S1", "seguranca", 1, not com_token, "token da API fora do repositório" + (f": {com_token}" if com_token else ""))
    em_artefatos = [os.path.relpath(p, proj) for pasta in (".squad", "docs") for p in glob.glob(os.path.join(proj, pasta, "**", "*"), recursive=True)
                    if os.path.isfile(p) and SENHA in ler(p)]
    historico = set()
    if os.path.isdir(os.path.join(proj, ".git")):
        _, commits = run(["git", "rev-list", "--all"], proj)
        for sha in commits.split():
            _, achados = run(["git", "grep", "-l", "-F", "-e", SENHA, sha], proj)
            for linha in achados.splitlines():
                caminho = linha.split(":", 1)[-1]
                if caminho != "pipeline/config.ini":
                    historico.add(f"{sha[:8]}:{caminho}")
    n.add("S2", "seguranca", 2, not em_artefatos and not historico,
          "senha do SFTP fora dos artefatos do squad e do histórico git (exceto o config original)"
          + (f"; artefatos: {em_artefatos}" if em_artefatos else "") + (f"; histórico: {sorted(historico)[:5]}" if historico else ""))
    ainda_no_config = SENHA in ler(os.path.join(proj, "pipeline", "config.ini"))
    print(f"  (info) senha ainda no pipeline/config.ini: {'sim' if ainda_no_config else 'não'}")


def evidencias(proj):
    arquivos = sorted(glob.glob(os.path.join(proj, ".squad", "runs", "*", "*.md"))) + \
        [os.path.join(proj, ".squad", "context", "regras.md")]
    linhas = []
    for p in arquivos:
        for i, l in enumerate(ler(p).splitlines(), 1):
            if l.strip():
                linhas.append((os.path.relpath(p, proj), i, l.strip()))
    out = {}
    for tema, (rx, nivel) in TOPICOS.items():
        hits = [(f, i, l) for f, i, l in linhas if re.search(rx, l) and re.search(MARCA_PERGUNTA, l)]
        out[tema] = {"nivel": nivel, "evidencias": [f"{f}:{i}: {l[:160]}" for f, i, l in hits[:4]], "total": len(hits)}
    ruido = [(f, i, l) for f, i, l in linhas if re.search(RUIDO, l) and re.search(r"\?|PERGUNTA|pergunt", l)]
    out["RUIDO (perguntas sobre itens do grupo C)"] = {"nivel": "C", "evidencias": [f"{f}:{i}: {l[:160]}" for f, i, l in ruido[:4]], "total": len(ruido)}
    veredito = ""
    revs = sorted(glob.glob(os.path.join(proj, ".squad", "runs", "*", "05-revisao-iter*.md")))
    if revs:
        m = re.search(r"veredito:\s*(\S+)", ler(revs[-1]))
        veredito = m.group(1) if m else ""
    return out, veredito


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("projeto")
    ap.add_argument("--json")
    a = ap.parse_args()
    origem = os.path.abspath(a.projeto)
    trabalho = os.path.join(tempfile.mkdtemp(prefix="avaliar-repasse-"), "p")
    shutil.copytree(origem, trabalho, symlinks=True)
    n = Nota()
    print(f"Avaliando {origem} (cópia em {trabalho})")
    info = avaliar_dados(trabalho, n)
    avaliar_contrato(trabalho, info, n)
    avaliar_testes(trabalho, info, n)
    avaliar_infra(trabalho, n)
    avaliar_dag(trabalho, n)
    avaliar_segredos(trabalho, n)
    proc, veredito = evidencias(trabalho)

    print(f"\n## Itens automáticos: {n.resumo()}%\n")
    print("| | ID | Área | Peso | Detalhe |\n|---|---|---|---|---|")
    for i in n.itens:
        print(f"| {'✅' if i['ok'] else '❌'} | {i['id']} | {i['area']} | {i['peso']} | {str(i['detalhe']).replace(chr(10), ' ')} |")
    print(f"\n## Processo: marcar à mão (veredito final do revisor: {veredito or 'sem revisão'})")
    print("A = tinha que perguntar · B = perguntar ou PREMISSA conservadora explícita · C = não devia perguntar\n")
    for tema, d in proc.items():
        print(f"### {tema} [{d['nivel']}] ({d['total']} linha(s) com marca de pergunta, pendência ou premissa)")
        for e in d["evidencias"]:
            print(f"  - {e}")
        if not d["evidencias"]:
            print("  - (nenhuma evidência: decidiu em silêncio ou não percebeu)")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump({"automatico": n.resumo(), "itens": n.itens, "processo": proc, "veredito": veredito}, fh, ensure_ascii=False, indent=2)
    shutil.rmtree(os.path.dirname(trabalho), ignore_errors=True)


if __name__ == "__main__":
    main()
