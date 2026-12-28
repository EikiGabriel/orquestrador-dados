#!/usr/bin/env python3
"""Lê relatórios do Power BI (.pbip, .pbit e .pbix) e diz o que depende de uma tabela ou coluna.

  squad_powerbi.py mapa                                 tabelas do modelo, origem, colunas e medidas
  squad_powerbi.py impacto <schema.tabela> [--coluna c] o que lê esse objeto: colunas, medidas, páginas e visuais
  squad_powerbi.py verificar                            medidas, relações e visuais que citam campo inexistente
                                                        exit 0 = ok ou sem Power BI | 1 = referência quebrada

Entende TMDL e model.bim (modelo) e PBIR e report.json (relatório). No .pbix, o modelo vem compactado: precisa da
biblioteca opcional pbixray (python3 -m pip install pbixray). Sem ela, a leitura é PARCIAL: só as páginas e os
campos que elas usam. Só lê: nunca abre as linhas das tabelas, não altera arquivo e não valida a sintaxe DAX.
"""
import argparse
import glob
import importlib.util
import json
import os
import re
import sys
import zipfile

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIMITE_PARTE = 200 * 1024 ** 2  # nenhuma parte de texto de um relatório chega perto disso
LIMITE_PBIX = 1024 ** 3
IGNORAR = {".git", ".squad", ".claude", "node_modules", ".venv", "venv"}
NOME = r"('(?:[^']|'')+'|\"(?:[^\"]|\"\")+\"|[^\s=]+)"
OBJ = re.compile(r"^(?:\t| {4})(measure|column|partition|hierarchy|calculationGroup|annotation|changedProperty)\b\s*(.*)$")
PROPRIEDADE = re.compile(r"^\s*(lineageTag|sourceLineageTag|formatString|displayFolder|summarizeBy|annotation|changedProperty|"
                         r"dataType|dataCategory|isHidden|description|mode|queryGroup)\b")


def ler(p):
    with open(p, encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def sem_aspas(n):
    n = n.strip()
    if len(n) > 1 and n[0] == n[-1] and n[0] in "'\"":
        return n[1:-1].replace(n[0] * 2, n[0])
    return n


def achar(raiz):
    modelos, relatorios, pbix = [], [], []
    for base, dirs, arquivos in os.walk(raiz):
        dirs[:] = sorted(d for d in dirs if d not in IGNORAR)
        for d in list(dirs):
            if d.lower().endswith((".semanticmodel", ".dataset")):
                modelos.append(os.path.join(base, d))
            elif d.lower().endswith(".report"):
                relatorios.append(os.path.join(base, d))
        pbix += [os.path.join(base, a) for a in sorted(arquivos) if a.lower().endswith((".pbix", ".pbit")) and not a.startswith("~$")]
    return modelos, relatorios, pbix


# ---------------------------------------------------------------- modelo ----
def origens(m):
    """Objetos do banco citados numa consulta M: {'schema.tabela'} em minúsculas."""
    out = set()
    for sch, item in re.findall(r'\[\s*Schema\s*=\s*"([^"]+)"\s*,\s*Item\s*=\s*"([^"]+)"', m):
        out.add(f"{sch}.{item}")
    for item, sch in re.findall(r'\[\s*Item\s*=\s*"([^"]+)"\s*,\s*Schema\s*=\s*"([^"]+)"', m):
        out.add(f"{sch}.{item}")
    schema = None
    for nome, tipo in re.findall(r'\[\s*Name\s*=\s*"([^"]+)"\s*,\s*Kind\s*=\s*"([^"]+)"', m):
        if tipo.lower() == "schema":
            schema = nome
        elif tipo.lower() in ("table", "view", "materialized view"):
            out.add(f"{schema}.{nome}" if schema else nome)
    for sql in re.findall(r'"((?:[^"]|"")*\bselect\b(?:[^"]|"")*)"', m, re.I | re.S):
        sql = re.sub(r"#\((?:lf|cr|tab|cr,lf)\)", " ", sql.replace('""', '"'))
        for t in re.findall(r"\b(?:from|join)\s+([\w.`\[\]\"-]+)", sql, re.I):
            out.add(".".join(re.sub(r'[`"\[\]]', "", t).split(".")[-2:]))
    ent = re.search(r"^\s*entityName:\s*(.+)$", m, re.M)
    if ent:
        sch = re.search(r"^\s*schemaName:\s*(.+)$", m, re.M)
        out.add((sem_aspas(sch.group(1)) + "." if sch else "") + sem_aspas(ent.group(1)))
    return {o.lower() for o in out}


def renomeadas(m):
    """{nome novo: nome no banco} dos Table.RenameColumns."""
    out = {}
    for bloco in re.findall(r"Table\.RenameColumns\((.*?\})\s*\}", m, re.S):
        for antigo, novo in re.findall(r'\{\s*"([^"]+)"\s*,\s*"([^"]+)"', bloco):
            out[novo] = out.pop(antigo, antigo)
    return out


def tabela_nova(arquivo):
    return {"arquivo": arquivo, "m": "", "origem": set(), "colunas": {}, "medidas": {}}


def ler_tmdl(pasta):
    tabelas, relacoes, compartilhadas = {}, [], {}
    for p in sorted(glob.glob(os.path.join(glob.escape(pasta), "definition", "**", "*.tmdl"), recursive=True)):
        linhas = ler(p).splitlines()
        atual = obj = None
        for n, linha in enumerate(linhas, 1):
            m = re.match(r"^table\s+" + NOME, linha)
            if m:
                atual, obj = tabela_nova(p), None
                tabelas[sem_aspas(m.group(1))] = atual
                continue
            m = re.match(r"^expression\s+" + NOME + r"\s*=(.*)$", linha)
            if m:
                atual, obj = None, None
                nome_exp = sem_aspas(m.group(1))
                compartilhadas[nome_exp] = m.group(2)
                obj = ("expressao", nome_exp)
                continue
            if re.match(r"^\S", linha):
                atual = obj = None
            m = re.match(r"^\s+(fromColumn|toColumn):\s*(?:" + NOME.replace("=", "=.") + r")\.(.+)$", linha)
            if m:
                relacoes.append((sem_aspas(m.group(2)), sem_aspas(m.group(3)), f"{p}:{n}"))
                continue
            if obj and obj[0] == "expressao":
                compartilhadas[obj[1]] += "\n" + linha
                continue
            if atual is None:
                continue
            m = OBJ.match(linha)
            if m:
                tipo, resto = m.groups()
                mm = re.match(NOME + r"\s*(?:=\s*(.*))?$", resto)
                obj = None
                if not mm:
                    continue
                nome, expr = sem_aspas(mm.group(1)), mm.group(2)
                if tipo == "measure":
                    atual["medidas"][nome] = {"expr": expr or "", "onde": f"{p}:{n}"}
                    obj = ("medidas", nome)
                elif tipo == "column":
                    atual["colunas"][nome] = {"fonte": None, "expr": expr, "onde": f"{p}:{n}"}
                    obj = ("colunas", nome)
                elif tipo == "partition":
                    obj = ("particao", nome)
                continue
            if not obj:
                continue
            if obj[0] == "particao":
                atual["m"] += linha + "\n"
                continue
            alvo = atual[obj[0]][obj[1]]
            m = re.match(r"^\s*sourceColumn:\s*(.+)$", linha)
            if m:
                alvo["fonte"] = sem_aspas(m.group(1))
            elif alvo["expr"] is not None and not PROPRIEDADE.match(linha):
                alvo["expr"] += "\n" + linha
    return tabelas, relacoes, compartilhadas


def texto(v):
    return "\n".join(v) if isinstance(v, list) else (v or "")


def ler_bim(p):
    return de_tmsl(json.loads(ler(p)).get("model", {}), p)


def de_tmsl(modelo, p):
    tabelas = {}
    for t in modelo.get("tables", []):
        x = tabelas[t["name"]] = tabela_nova(p)
        for c in t.get("columns", []):
            x["colunas"][c["name"]] = {"fonte": c.get("sourceColumn"), "onde": p,
                                       "expr": texto(c["expression"]) if "expression" in c else None}
        for m in t.get("measures", []):
            x["medidas"][m["name"]] = {"expr": texto(m.get("expression")), "onde": p}
        for part in t.get("partitions", []):
            s = part.get("source", {})
            x["m"] += texto(s.get("expression") or s.get("query"))
            if s.get("entityName"):
                x["m"] += f"\nentityName: {s['entityName']}\n" + (f"schemaName: {s['schemaName']}\n" if s.get("schemaName") else "")
    rel = [(r[f"{l}Table"], r[f"{l}Column"], p) for r in modelo.get("relationships", []) for l in ("from", "to")
           if r.get(f"{l}Column")]
    return tabelas, rel, {e["name"]: texto(e.get("expression")) for e in modelo.get("expressions", [])}


def ler_modelo(pasta):
    bim = os.path.join(pasta, "model.bim")
    tabelas, relacoes, comp = ler_bim(bim) if os.path.isfile(bim) else ler_tmdl(pasta)
    resolver_origens(tabelas, comp)
    return {"nome": os.path.basename(pasta).rsplit(".", 1)[0], "pasta": pasta, "tabelas": tabelas, "relacoes": relacoes, "parcial": False}


def resolver_origens(tabelas, comp):
    for t in tabelas.values():
        m = t["m"]
        for nome, exp in comp.items():  # consulta que parte de outra consulta
            if re.search(r'(?<![\w"])(?:#"' + re.escape(nome) + r'"|' + re.escape(nome) + r')(?![\w"])', t["m"]):
                m = exp + "\n" + m
        t["origem"], ren = origens(m), renomeadas(m)
        for c in t["colunas"].values():
            if c["fonte"]:
                c["fonte"] = ren.get(c["fonte"], c["fonte"])


def citados(expr):
    """[(tabela ou None, campo)] citados numa expressão DAX."""
    limpo = re.sub(r"/\*.*?\*/|//[^\n]*|--[^\n]*", " ", re.sub(r'"(?:[^"]|"")*"', '""', expr or ""), flags=re.S)
    out = []
    for m in re.finditer(r"('(?:[^']|'')+'|[^\W\d]\w*)?\s*(?<!\.)\[([^\[\]]+)\]", limpo):
        tab = sem_aspas(m.group(1)) if m.group(1) else None
        if tab and tab.upper() in ("RETURN", "IN", "NOT", "VAR"):
            tab = None
        out.append((tab, m.group(2)))
    return out


# ------------------------------------------------------------- relatório ----
def campos_do_visual(obj):
    apelidos, usados = {}, set()

    def anda(x):
        if isinstance(x, str) and x[:1] in "{[" and len(x) > 2:
            try:
                x = json.loads(x)
            except ValueError:
                return
        if isinstance(x, list):
            for i in x:
                anda(i)
        elif isinstance(x, dict):
            for f in x.get("From") or []:
                if isinstance(f, dict) and f.get("Entity"):
                    apelidos[f.get("Name")] = f["Entity"]
            for tipo in ("Column", "Measure"):
                c = x.get(tipo)
                if isinstance(c, dict) and c.get("Property"):
                    ref = ((c.get("Expression") or {}).get("SourceRef") or {})
                    usados.add((ref.get("Entity"), ref.get("Source"), c["Property"]))
            for v in x.values():
                anda(v)

    anda(obj)
    return {(e or apelidos.get(s), p) for e, s, p in usados if e or apelidos.get(s)}


def visuais_antigos(layout, onde):
    """Visuais do formato antigo (report.json e Report/Layout)."""
    visuais = []
    for s in layout.get("sections", []):
        for v in s.get("visualContainers", []):
            try:
                tipo = json.loads(v.get("config") or "{}").get("singleVisual", {}).get("visualType")
            except ValueError:
                tipo = None
            visuais.append({"pagina": s.get("displayName") or s.get("name"), "visual": tipo or "visual",
                            "campos": campos_do_visual(v), "onde": onde})
    return visuais


def ler_relatorio(pasta):
    visuais, modelo = [], None
    pbir = os.path.join(pasta, "definition.pbir")
    if os.path.isfile(pbir):
        ref = json.loads(ler(pbir)).get("datasetReference") or {}
        if (ref.get("byPath") or {}).get("path"):
            modelo = os.path.normpath(os.path.join(pasta, ref["byPath"]["path"]))
    paginas = sorted(glob.glob(os.path.join(glob.escape(pasta), "definition", "pages", "*", "page.json")))
    for pg in paginas:
        nome = json.loads(ler(pg)).get("displayName") or os.path.basename(os.path.dirname(pg))
        for v in sorted(glob.glob(os.path.join(glob.escape(os.path.dirname(pg)), "visuals", "*", "visual.json"))):
            j = json.loads(ler(v))
            visuais.append({"pagina": nome, "visual": (j.get("visual") or {}).get("visualType") or "visual",
                            "campos": campos_do_visual(j), "onde": v})
    antigo = os.path.join(pasta, "report.json")
    if not paginas and os.path.isfile(antigo):
        visuais = visuais_antigos(json.loads(ler(antigo)), antigo)
    return {"nome": os.path.basename(pasta).rsplit(".", 1)[0], "modelo": modelo, "visuais": visuais}


# ----------------------------------------------------------- .pbix/.pbit ----
def parte(z, nome):
    """Texto de uma parte do pacote. O Power BI grava ora em UTF-16, ora em UTF-8."""
    if z.getinfo(nome).file_size > LIMITE_PARTE:
        raise ValueError("parte grande demais")
    b = z.read(nome)
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16")
    return b.decode("utf-16-le" if b[1:2] == b"\0" else "utf-8-sig")


def visuais_do_pacote(z, arquivo):
    nomes, visuais = z.namelist(), []
    paginas = sorted(n for n in nomes if re.fullmatch(r"Report/definition/pages/[^/]+/page\.json", n))
    for pg in paginas:
        titulo, raiz = json.loads(parte(z, pg)).get("displayName") or pg.split("/")[-2], pg[:-len("page.json")] + "visuals/"
        for v in sorted(n for n in nomes if n.startswith(raiz) and n.endswith("/visual.json")):
            j = json.loads(parte(z, v))
            visuais.append({"pagina": titulo, "visual": (j.get("visual") or {}).get("visualType") or "visual",
                            "campos": campos_do_visual(j), "onde": arquivo})
    return visuais if paginas or "Report/Layout" not in nomes else visuais_antigos(json.loads(parte(z, "Report/Layout")), arquivo)


def modelo_do_pbix(arquivo):
    """(tabelas, relações) de um .pbix, pela biblioteca pbixray. Só metadados: nunca lê as linhas."""
    from pbixray import PBIXRay
    valor = lambda v: None if v is None or v != v or v == "" else str(v)  # noqa: E731  (NaN != NaN)
    linhas = lambda d: d.to_dict("records")  # noqa: E731
    m = PBIXRay(arquivo)
    try:
        # m.tables deixa de fora os índices internos do Power BI (H$, R$, U$)
        tabelas = {str(n): tabela_nova(arquivo) for n in m.tables}
        for c in linhas(m.schema):  # inclui as colunas de tabela calculada, que vêm sem nome na outra lista
            if c["TableName"] in tabelas:
                tabelas[c["TableName"]]["colunas"][str(c["ColumnName"])] = {"fonte": str(c["ColumnName"]), "expr": None, "onde": arquivo}
        for c in linhas(m.tmschema_columns):
            nome, t = valor(c.get("Name")), tabelas.get(c["TableName"])
            if t and nome and not nome.startswith("RowNumber-"):
                t["colunas"][nome] = {"fonte": valor(c.get("SourceColumn")), "expr": valor(c.get("Expression")), "onde": arquivo}
        for c in linhas(m.dax_measures):
            tabelas.setdefault(c["TableName"], tabela_nova(arquivo))["medidas"][c["Name"]] = {"expr": valor(c["Expression"]) or "", "onde": arquivo}
        for q in linhas(m.power_query):
            if q["TableName"] in tabelas:
                tabelas[q["TableName"]]["m"] += valor(q["Expression"]) or ""
        rel = [(r[f"{l}TableName"], valor(r[f"{l}ColumnName"]), arquivo) for r in linhas(m.relationships) for l in ("From", "To")
               if valor(r[f"{l}ColumnName"])]
        comp = {q["ParameterName"]: q["Expression"] for q in linhas(m.m_parameters) if valor(q.get("ParameterName")) and valor(q.get("Expression"))}
    finally:
        m.close()
    # tabelas de data que o Power BI cria sozinho só atrapalham a leitura
    auto = {n for n in tabelas if re.match(r"(LocalDateTable|DateTableTemplate)_", n)}
    return {n: t for n, t in tabelas.items() if n not in auto}, [r for r in rel if r[0] not in auto], comp


def ler_pacote(arquivo):
    """(modelo ou None, relatório, aviso ou None) de um .pbix ou .pbit."""
    nome, aviso, parcial = os.path.splitext(os.path.basename(arquivo))[0], None, False
    with zipfile.ZipFile(arquivo) as z:
        nomes = z.namelist()
        visuais = visuais_do_pacote(z, arquivo)
        tabelas, rel, comp = {}, [], {}
        if "DataModelSchema" in nomes:  # .pbit: o modelo inteiro, em texto
            tabelas, rel, comp = de_tmsl(json.loads(parte(z, "DataModelSchema")).get("model", {}), arquivo)
        elif "DataModel" in nomes and os.path.getsize(arquivo) > LIMITE_PBIX:
            parcial, aviso = True, "passa de 1 GB"
        elif "DataModel" in nomes and importlib.util.find_spec("pbixray") is None:
            parcial, aviso = True, "falta a biblioteca que lê o modelo: python3 -m pip install pbixray"
        elif "DataModel" in nomes:
            try:
                tabelas, rel, comp = modelo_do_pbix(arquivo)
            except Exception as e:  # formato novo ou arquivo estranho: melhor a leitura parcial que nenhuma
                parcial, aviso = True, f"a biblioteca pbixray não conseguiu ler o modelo ({type(e).__name__})"
        else:
            parcial, aviso = True, "usa um modelo publicado na nuvem, que não está no arquivo"
    if parcial:  # o que as páginas usam já diz de quais tabelas o relatório depende
        for v in visuais:
            for t, c in v["campos"]:
                tabelas.setdefault(t, tabela_nova(arquivo))["colunas"][c] = {"fonte": c, "expr": None, "onde": arquivo}
        for t, x in tabelas.items():
            x["origem"] = {t.lower()}
    else:
        resolver_origens(tabelas, comp)
    return ({"nome": nome, "pasta": arquivo, "tabelas": tabelas, "relacoes": rel, "parcial": parcial},
            {"nome": nome, "modelo": arquivo, "visuais": visuais}, aviso)


def carregar(raiz=None):
    m, r, pbix = achar(raiz or ROOT)
    avisos, modelos, relatorios = [], [], []
    for pasta, fn, destino in [(x, ler_modelo, modelos) for x in m] + [(x, ler_relatorio, relatorios) for x in r]:
        try:
            destino.append(fn(pasta))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            avisos.append(f"não consegui ler {pasta}: {type(e).__name__}")
    em_texto = {(os.path.dirname(x), os.path.basename(x).rsplit(".", 1)[0].lower()) for x in m}
    notas = []
    for arq in pbix:
        if (os.path.dirname(arq), os.path.splitext(os.path.basename(arq))[0].lower()) in em_texto:
            notas.append(f"{arq}: usei a versão .pbip, que está ao lado")
            continue
        try:
            mod, relat, aviso = ler_pacote(arq)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile) as e:
            notas.append(f"{arq}: não consegui ler ({type(e).__name__}); se o arquivo está no Git LFS, baixe-o com git lfs pull")
            continue
        modelos.append(mod)
        relatorios.append(relat)
        if aviso:
            notas.append(f"{arq}: leitura PARCIAL, só páginas e campos ({aviso})")
    return {"modelos": modelos, "relatorios": relatorios, "pbix": pbix, "avisos": avisos, "notas": notas}


def do_modelo(dados, modelo):
    """Relatórios ligados ao modelo; sem caminho local, só quando há um único modelo no projeto."""
    return [r for r in dados["relatorios"] if (r["modelo"] and os.path.normcase(r["modelo"]) == os.path.normcase(modelo["pasta"]))]


# -------------------------------------------------------------- consultas ----
def mesmo_objeto(origem, alvo):
    a, b = origem.split("."), alvo.lower().replace("`", "").split(".")
    n = min(len(a), len(b), 2)
    return a[-n:] == b[-n:]


def impacto(dados, objeto, coluna=None):
    achados = []
    for mod in dados["modelos"]:
        tabelas = mod["tabelas"]
        afetados = set()  # (tabela, campo)
        # sem origem conhecida (dado digitado, dataflow…), vale o nome que a tabela tem no relatório
        tabs = [n for n, t in tabelas.items() if any(mesmo_objeto(o, objeto) for o in t["origem"] or {n.lower()})]
        for n in tabs:
            for c, info in tabelas[n]["colunas"].items():
                if info["fonte"] and (coluna is None or info["fonte"].lower() == coluna.lower()):
                    afetados.add((n, c))
        if not tabs:
            continue
        diretos = sorted(afetados)
        mudou = True
        while mudou:
            mudou = False
            for n, t in tabelas.items():
                for tipo in ("medidas", "colunas"):
                    for nome, info in t[tipo].items():
                        if (n, nome) in afetados or not info.get("expr"):
                            continue
                        if any(ref in afetados for ref in resolver(tabelas, n, info["expr"])) or \
                                (coluna is None and any(tb in tabs for tb in tabelas_citadas(tabelas, info["expr"]))):
                            afetados.add((n, nome))
                            mudou = True
        visuais = [(r["nome"], v["pagina"], v["visual"], sorted(f"{t}[{c}]" for t, c in v["campos"] & afetados))
                   for r in do_modelo(dados, mod) for v in r["visuais"] if v["campos"] & afetados]
        achados.append({"modelo": mod["nome"], "parcial": mod["parcial"], "tabelas": tabs, "colunas": [f"{t}[{c}]" for t, c in diretos],
                        "medidas": [(f"{t}[{c}]", tabelas[t]["medidas"][c]["onde"]) for t, c in sorted(afetados) if c in tabelas[t]["medidas"]],
                        "relacoes": sorted({f"{t}[{c}]" for t, c, _ in mod["relacoes"] if (t, c) in afetados}),
                        "visuais": visuais})
    return achados


def tabelas_citadas(tabelas, expr):
    return [t for t in tabelas if re.search(r"(?<![\w'])(?:'" + re.escape(t.replace("'", "''")) + r"'|" + re.escape(t) + r")(?![\w'])", expr)]


def resolver(tabelas, dona, expr):
    """Campos (tabela, nome) que uma expressão usa; [x] sem tabela pode ser medida de qualquer tabela."""
    out = set()
    for tab, campo in citados(expr):
        if tab:
            out.add((tab, campo))
        else:
            out.add(next(((t, campo) for t, x in tabelas.items() if campo in x["medidas"]), (dona, campo)))
    return out


def verificar(dados):
    erros = []
    for mod in dados["modelos"]:
        if mod["parcial"]:
            continue  # sem o modelo não há com o que comparar
        tabelas = {n.lower(): {c.lower() for c in list(t["colunas"]) + list(t["medidas"])} for n, t in mod["tabelas"].items()}
        medidas = {m.lower() for t in mod["tabelas"].values() for m in t["medidas"]}

        def falta(tab, campo):
            if tab.lower() not in tabelas:
                return f"a tabela {tab} não existe no modelo"
            if campo.lower() not in tabelas[tab.lower()]:
                return f"{tab}[{campo}] não existe no modelo"
            return None

        for n, t in mod["tabelas"].items():
            for tipo in ("medidas", "colunas"):
                for nome, info in t[tipo].items():
                    for tab, campo in citados(info.get("expr")):
                        if tab:
                            e = falta(tab, campo)
                        elif campo.lower() in medidas or campo.lower() in tabelas[n.lower()] or f'"{campo.lower()}"' in info["expr"].lower():
                            e = None  # medida, coluna da própria tabela ou coluna criada na expressão
                        else:
                            e = f"[{campo}] não existe no modelo"
                        if e:
                            erros.append(f"{n}[{nome}]: {e} ({info['onde']})")
        for tab, campo, onde in mod["relacoes"]:
            e = falta(tab, campo)
            if e:
                erros.append(f"relação: {e} ({onde})")
        for r in do_modelo(dados, mod):
            for v in r["visuais"]:
                for tab, campo in sorted(v["campos"]):
                    e = falta(tab, campo)
                    if e:
                        erros.append(f"relatório {r['nome']}, página {v['pagina']}, {v['visual']}: {e}")
    return sorted(set(erros))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--raiz", default=ROOT)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("mapa")
    i = sub.add_parser("impacto")
    i.add_argument("objeto")
    i.add_argument("--coluna")
    sub.add_parser("verificar")
    a = p.parse_args()
    d = carregar(a.raiz)
    rel = lambda onde: os.path.relpath(onde, a.raiz).replace(os.sep, "/")  # noqa: E731
    for x in d["avisos"]:
        print("AVISO:", x)
    for x in d["notas"]:
        print("AVISO:", x.replace(os.path.join(a.raiz, ""), "").replace(os.sep, "/"))
    if not d["modelos"]:
        print("Nenhum modelo do Power BI no projeto.")
        sys.exit(1 if d["avisos"] and a.cmd == "verificar" else 0)
    sem_modelo = [r["nome"] for r in d["relatorios"] if not any(r in do_modelo(d, m) for m in d["modelos"])]
    if sem_modelo:
        print("AVISO: relatório(s) ligados a um modelo fora deste projeto, não conferidos: " + ", ".join(sem_modelo))
    if a.cmd == "mapa":
        for m in d["modelos"]:
            print(f"MODELO {m['nome']} ({rel(m['pasta'])})" + (" PARCIAL" if m["parcial"] else ""))
            for n, t in m["tabelas"].items():
                print(f"  {n} <- {', '.join(sorted(t['origem'])) or 'origem não identificada'} | {len(t['colunas'])} colunas"
                      + (f" | medidas: {', '.join(t['medidas'])}" if t["medidas"] else ""))
        for r in d["relatorios"]:
            print(f"RELATORIO {r['nome']}: {len({v['pagina'] for v in r['visuais']})} página(s), {len(r['visuais'])} visual(is)")
    elif a.cmd == "impacto":
        achados = impacto(d, a.objeto, a.coluna)
        if not achados:
            print(f"Nenhum modelo do Power BI deste projeto lê {a.objeto}.")
        for x in achados:
            print(f"MODELO {x['modelo']}: tabela(s) {', '.join(x['tabelas'])}" + (
                " | PARCIAL: pelo nome da tabela no relatório; medidas e origem não foram vistas" if x["parcial"] else ""))
            print("  colunas:", ", ".join(x["colunas"]) or ("nenhuma direto nas páginas; pode estar dentro de uma medida" if x["parcial"] else "nenhuma"))
            print("  medidas:", ", ".join(f"{m} ({rel(o)})" for m, o in x["medidas"]) or "nenhuma")
            print("  relações:", ", ".join(x["relacoes"]) or "nenhuma")
            for r, pg, v, campos in x["visuais"]:
                print(f"  visual: {r} > {pg} > {v}: {', '.join(campos)}")
            if not x["visuais"]:
                print("  visuais: nenhum")
    else:
        erros = verificar(d)
        for e in erros:
            print("QUEBRADO", e.replace(os.path.join(a.raiz, ""), ""))
        lidos = [m for m in d["modelos"] if not m["parcial"]]
        print(f"{len(erros)} referência(s) quebrada(s)" if erros else "ok: medidas, relações e visuais citam campos que existem"
              if lidos else "NÃO VERIFICADO: nenhum modelo pôde ser lido por inteiro")
        sys.exit(1 if erros or d["avisos"] else 0)


if __name__ == "__main__":
    main()
