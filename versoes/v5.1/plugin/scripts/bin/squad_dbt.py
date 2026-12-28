#!/usr/bin/env python3
"""Lê um projeto dbt e diz o que depende de um modelo ou de uma tabela de origem.

  squad_dbt.py mapa                                   modelos, fontes, testes e quem consome
  squad_dbt.py impacto <modelo|schema.tabela> [--coluna c]
                                                      modelos abaixo, testes, exposures e páginas do Power BI (.pbip)
  squad_dbt.py verificar                              ref() e source() que não existem (exit 1); modelo sem teste (aviso)
  squad_dbt.py consultar [--target dev]               roda em dev o SELECT da entrada padrão e imprime as linhas;
                                                      troca o nome do modelo por ref(), então acerta o schema de dev

Só `consultar` precisa do dbt instalado. A linhagem de coluna é por texto (quem cita o nome): serve para
achar o que conferir, não para provar que nada quebra.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IGNORAR = {".git", ".squad", ".claude", "node_modules", ".venv", "venv", "target", "dbt_packages", "dbt_modules", "logs"}
STR = r"""\s*['"]([^'"]+)['"]\s*"""
REF = re.compile(r"\bref\(" + STR + r"(?:," + STR + r")?")
SOURCE = re.compile(r"\bsource\(" + STR + "," + STR)
ESTRELA = re.compile(r"\bselect\s+(?:distinct\s+)?(?:\w+\.)?\*|\bstar\s*\(", re.I)


def ler(p):
    with open(p, encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


# ------------------------------------------------------------------ yaml ----
def escalar(t):
    t = t.strip()
    if t[:1] in ("[", "{"):
        v, i = fluxo(t, 0)
        return v if not t[i:].strip() else t
    if t[:1] in "'\"" and t[-1:] == t[:1] and len(t) > 1:
        return t[1:-1]
    return None if t in ("", "~", "null") else t


def fluxo(t, i):
    """Forma compacta: [a, 'b,c'] e {nome: x, lista: [y]}. Devolve (valor, posição seguinte)."""
    if t[i] not in "[{":
        m = re.compile(r"""\s*('[^']*'|"[^"]*"|(?:\([^)]*\)|[^,\[\]{}():])+(?::(?=\S)[^,\]}]*)?)""").match(t, i)
        if not m:
            raise ValueError(f"linha não entendida: {t[:60]}")
        return escalar(m.group(1)), m.end()
    mapa, fim = t[i] == "{", "}" if t[i] == "{" else "]"
    out, i = {} if mapa else [], i + 1
    while True:
        while i < len(t) and t[i] in " ,":
            i += 1
        if i >= len(t):
            raise ValueError(f"linha não entendida: {t[:60]}")
        if t[i] == fim:
            return out, i + 1
        chave = None
        if mapa:
            chave, i = fluxo(t, i)
            while i < len(t) and t[i] in " :":
                i += 1
        v, i = fluxo(t, i)
        if mapa:
            out[chave] = v
        else:
            out.append(v)


def yaml_simples(texto):
    """O pedaço de YAML que os .yml do dbt usam: mapas, listas, textos e blocos | e >. ValueError no resto."""
    linhas = []
    bruto = texto.splitlines()
    i = 0
    while i < len(bruto):
        l = re.sub(r"(^|\s)#.*$", "", bruto[i]) if not re.search(r"""['"].*#.*['"]""", bruto[i]) else bruto[i]
        i += 1
        if not l.strip() or l.strip() in ("---", "..."):
            continue
        if "\t" in l[:len(l) - len(l.lstrip())]:
            raise ValueError("tab na indentação")
        rec = len(l) - len(l.lstrip())
        m = re.match(r"^(.*?:|\s*-)\s*[|>][+-]?\d*\s*$", l)
        if m:  # bloco de texto: tudo que está mais para dentro
            corpo = []
            while i < len(bruto) and (not bruto[i].strip() or len(bruto[i]) - len(bruto[i].lstrip()) > rec):
                corpo.append(bruto[i].strip())
                i += 1
            l = m.group(1) + " '" + " ".join(corpo).replace("'", " ").strip() + "'"
        linhas.append((rec, l.strip()))

    def no(k, rec):
        return (lista if linhas[k][1].startswith("-") and linhas[k][1][1:2] in ("", " ") else mapa)(k, rec)

    def lista(k, rec):
        out = []
        while k < len(linhas) and linhas[k][0] == rec and re.match(r"-(\s|$)", linhas[k][1]):
            item = linhas[k][1][1:]
            dentro = item.strip()
            if not dentro:
                v, k = no(k + 1, linhas[k + 1][0]) if k + 1 < len(linhas) and linhas[k + 1][0] > rec else (None, k + 1)
            elif re.match(r"""^(?:[\w.\-+ ]+|'[^']*'|"[^"]*"):(\s|$)""", dentro):
                novo = rec + 1 + len(item) - len(item.lstrip())
                linhas[k] = (novo, dentro)
                v, k = mapa(k, novo)
            else:
                v, k = escalar(dentro), k + 1
                while k < len(linhas) and linhas[k][0] > rec:  # texto continuado na linha de baixo
                    k += 1
            out.append(v)
        return out, k

    def mapa(k, rec):
        out = {}
        while k < len(linhas) and linhas[k][0] == rec:
            m = re.match(r"""^('[^']*'|"[^"]*"|[^:]+?):(?:\s+(.*))?$""", linhas[k][1])
            if not m:
                raise ValueError(f"linha não entendida: {linhas[k][1][:60]}")
            chave, resto = escalar(m.group(1)), (m.group(2) or "").strip()
            prox = linhas[k + 1] if k + 1 < len(linhas) else (-1, "")
            if not resto and (prox[0] > rec or (prox[0] == rec and re.match(r"-(\s|$)", prox[1]))):
                out[chave], k = no(k + 1, prox[0])
            else:
                out[chave], k = escalar(resto), k + 1
                while resto and k < len(linhas) and linhas[k][0] > rec:
                    k += 1
        return out, k

    if not linhas:
        return {}
    v, k = no(0, linhas[0][0])
    if k != len(linhas):
        raise ValueError(f"linha não entendida: {linhas[k][1][:60]}")
    return v


def ler_yaml(p):
    try:
        import yaml
    except ImportError:
        return yaml_simples(ler(p)) or {}
    try:
        return yaml.safe_load(ler(p)) or {}
    except yaml.YAMLError as e:
        raise ValueError(str(e)[:120]) from None


# --------------------------------------------------------------- projeto ----
def arquivos(base, exts):
    for d, dirs, fs in os.walk(base):
        dirs[:] = sorted(x for x in dirs if x not in IGNORAR)
        for f in sorted(fs):
            if f.lower().endswith(exts):
                yield os.path.join(d, f)


def achar(raiz):
    out = []
    for d, dirs, fs in os.walk(raiz):
        dirs[:] = sorted(x for x in dirs if x not in IGNORAR)
        if "dbt_project.yml" in fs:
            out.append(d)
            dirs[:] = []
    return out


def como_lista(v):
    return v if isinstance(v, list) else [] if v is None else [v]


def dicts(v):
    return [x for x in como_lista(v) if isinstance(x, dict)]


def citados(texto):
    """({modelos}, {(fonte, tabela)}) de ref() e source(), fora dos comentários Jinja."""
    texto = re.sub(r"\{#.*?#\}", "", texto, flags=re.S)
    return ({(b or a, a if b else None) for a, b in REF.findall(texto)}, set(SOURCE.findall(texto)))


def carregar(pasta):
    avisos = []
    try:
        cfg = ler_yaml(os.path.join(pasta, "dbt_project.yml"))
        cfg = cfg if isinstance(cfg, dict) else {}
    except ValueError as e:
        cfg = {}
        avisos.append(f"dbt_project.yml: {e}")
    dirs = lambda chave, padrao: [os.path.join(pasta, str(x)) for x in como_lista(cfg.get(chave) or padrao)]  # noqa: E731
    nos, fontes, exposures, testes = {}, {}, [], []

    def novo(nome, tipo, p, texto=""):
        refs, srcs = citados(texto)
        alias = re.search(r"\balias\s*=" + STR, texto)
        nos[nome] = {"tipo": tipo, "arquivo": p, "sql": re.sub(r"\{#.*?#\}", "", texto, flags=re.S), "refs": refs, "fontes": srcs,
                     "relacao": alias.group(1) if alias else nome, "testes": 0, "colunas": []}

    for d in dirs("model-paths", "models"):
        for p in arquivos(d, (".sql", ".py")):
            novo(os.path.splitext(os.path.basename(p))[0], "modelo", p, ler(p))
    for d in dirs("seed-paths", "seeds"):
        for p in arquivos(d, (".csv",)):
            novo(os.path.splitext(os.path.basename(p))[0], "seed", p)
    for d in dirs("snapshot-paths", "snapshots"):
        for p in arquivos(d, (".sql",)):
            for nome, corpo in re.findall(r"\{%-?\s*snapshot\s+(\w+)\s*-?%\}(.*?)\{%-?\s*endsnapshot", ler(p), re.S):
                novo(nome, "snapshot", p, corpo)
    for d in dirs("test-paths", "tests"):
        for p in arquivos(d, (".sql",)):
            refs, srcs = citados(ler(p))
            testes.append({"nome": os.path.splitext(os.path.basename(p))[0], "arquivo": p, "refs": refs, "fontes": srcs})

    vistos, por_nome = set(), []
    for d in dirs("model-paths", "models") + dirs("seed-paths", "seeds") + dirs("snapshot-paths", "snapshots"):
        for p in arquivos(d, (".yml", ".yaml")):
            if p in vistos:
                continue
            vistos.add(p)
            try:
                y = ler_yaml(p)
            except ValueError as e:
                avisos.append(f"{os.path.relpath(p, pasta)}: não consegui ler ({e})")
                continue
            if not isinstance(y, dict):
                continue
            for s in dicts(y.get("snapshots")):
                if s.get("name") and s.get("relation"):  # snapshot definido só em YAML
                    novo(s["name"], "snapshot", p, str(s["relation"]))
            por_nome += dicts(y.get("models")) + dicts(y.get("seeds")) + dicts(y.get("snapshots"))
            for s in dicts(y.get("sources")):
                for t in dicts(s.get("tables")):
                    fontes[(s.get("name"), t.get("name"))] = {"schema": str(s.get("schema") or s.get("name")), "arquivo": p,
                                                              "tabela": str(t.get("identifier") or t.get("name"))}
            for e in dicts(y.get("exposures")):
                refs, srcs = citados(" ".join(str(x) for x in como_lista(e.get("depends_on"))))
                exposures.append({"nome": e.get("label") or e.get("name"), "tipo": e.get("type") or "", "refs": refs, "fontes": srcs,
                                  "url": e.get("url"), "dono": (e.get("owner") or {}).get("name") if isinstance(e.get("owner"), dict) else None})
    for m in por_nome:
        n = nos.get(m.get("name"))
        if not n:
            continue
        a = (m.get("config") or {}).get("alias") if isinstance(m.get("config"), dict) else None
        n["relacao"] = str(a or n["relacao"])
        cols = dicts(m.get("columns"))
        n["colunas"] = [c.get("name") for c in cols]
        n["testes"] += sum(len(como_lista(x.get("data_tests"))) + len(como_lista(x.get("tests"))) for x in [m] + cols)
    for t in testes:
        for r, _ in t["refs"]:
            if r in nos:
                nos[r]["testes"] += 1
    pacotes = any(os.path.isfile(os.path.join(pasta, f)) for f in ("packages.yml", "dependencies.yml"))
    return {"pasta": pasta, "nome": cfg.get("name") or os.path.basename(pasta), "nos": nos, "fontes": fontes, "exposures": exposures,
            "testes": testes, "avisos": avisos, "pacotes": pacotes}


# -------------------------------------------------------------- consultas ----
def alvos(proj, alvo):
    """Nós e fontes que correspondem a 'modelo', 'schema.tabela' ou 'catalogo.schema.tabela'."""
    partes = re.sub(r'[`"\[\]]', "", alvo).lower().split(".")
    nos = {n for n, x in proj["nos"].items() if partes[-1] in (n.lower(), x["relacao"].lower())}
    fontes = {k for k, f in proj["fontes"].items() if partes[-1] in (f["tabela"].lower(), str(k[1]).lower())
              and (len(partes) == 1 or partes[-2] in (f["schema"].lower(), str(k[0]).lower()))}
    return nos, fontes


def cita(no, coluna):
    if re.search(r"(?<![\w$])" + re.escape(coluna) + r"(?![\w$])", no["sql"], re.I):
        return "cita a coluna"
    return "usa SELECT *" if ESTRELA.search(no["sql"]) else None


def impacto(proj, alvo, coluna=None):
    nos, fontes = alvos(proj, alvo)
    if not nos and not fontes:
        return None
    achados, fila = {}, [(n, None) for n in sorted(nos)] + [(None, f) for f in sorted(fontes, key=str)]
    while fila:
        nome, fonte = fila.pop(0)
        for n, x in proj["nos"].items():
            if n in achados or n in nos:
                continue
            if not ((fonte and fonte in x["fontes"]) or (nome and any(r == nome for r, _ in x["refs"]))):
                continue
            motivo = "depende" if coluna is None else cita(x, coluna)
            if motivo is None and nome in achados:
                motivo = "confira: a coluna pode ter mudado de nome acima"
            if motivo is None:
                continue  # filho direto que não usa a coluna: não se quebra nem passa adiante
            achados[n] = {"por": nome or ".".join(map(str, fonte)), "motivo": motivo, "arquivo": x["arquivo"]}
            fila.append((n, None))
    todos = nos | set(achados)
    toca = lambda x: any(r in todos for r, _ in x["refs"]) or bool(x["fontes"] & fontes)  # noqa: E731
    return {"nos": nos, "fontes": fontes, "modelos": achados, "exposures": [e for e in proj["exposures"] if toca(e)],
            "testes": [t for t in proj["testes"] if toca(t)], "relacoes": sorted({proj["nos"][n]["relacao"] for n in todos}
                                                                                | {f"{proj['fontes'][f]['schema']}.{proj['fontes'][f]['tabela']}" for f in fontes})}


def verificar(proj):
    erros, avisos = [], []
    for grupo in [dict(x, nome=n) for n, x in proj["nos"].items()] + proj["testes"] + [dict(e, arquivo="exposure") for e in proj["exposures"]]:
        for r, pacote in sorted(grupo["refs"], key=str):
            if r not in proj["nos"] and (pacote is None or pacote == proj["nome"]):
                (avisos if proj["pacotes"] else erros).append(
                    f"{grupo['nome']}: ref('{r}') não existe" + (" neste projeto; confira se vem de um pacote" if proj["pacotes"] else ""))
        for s in sorted(grupo["fontes"]):
            if s not in proj["fontes"]:
                erros.append(f"{grupo['nome']}: source('{s[0]}', '{s[1]}') não está declarada em nenhum .yml")
    sem = [n for n, x in proj["nos"].items() if x["tipo"] == "modelo" and not x["testes"]]
    if sem:
        avisos.append(f"{len(sem)} modelo(s) sem nenhum teste: " + ", ".join(sem[:15]) + ("…" if len(sem) > 15 else ""))
    for n, x in proj["nos"].items():
        sql = re.sub(r"\{\{.*?\}\}|\{%.*?%\}|--[^\n]*|/\*.*?\*/", " ", x["sql"], flags=re.S) if x["arquivo"].endswith(".sql") else ""
        fixo = re.search(r"\b(?:from|join)\s+([A-Za-z_]\w*(?:\.\w+)+)", sql, re.I)
        if fixo and not re.search(r"\bextract\s*\([^)]*from\s+" + re.escape(fixo.group(1)), sql, re.I):
            avisos.append(f"{n}: tabela fixa no SQL ({fixo.group(1)}); use ref() ou source()")
    return sorted(set(erros)), avisos


def com_ref(proj, sql):
    """Troca 'from modelo' por ref(), para a consulta achar a tabela no schema de dev."""
    ctes = {c.lower() for c in re.findall(r"(?:\bwith\s+(?:recursive\s+)?|,\s*)(\w+)\s+as\s*\(", sql, re.I)}

    def troca(m):
        nos, fontes = alvos(proj, m.group(2))
        if m.group(2).lower() in ctes:
            return m.group(0)
        if len(nos) == 1:
            return f"{m.group(1)}{{{{ ref('{next(iter(nos))}') }}}}"
        if len(fontes) == 1:
            s, t = next(iter(fontes))
            return f"{m.group(1)}{{{{ source('{s}', '{t}') }}}}"
        return m.group(0)

    return re.sub(r"(\b(?:from|join)\s+)([A-Za-z_][\w.]*)", troca, sql, flags=re.I)


def consultar(proj, sql, target=None):
    """Linhas do SELECT, pelo `dbt show` (só leitura)."""
    sql = sql.strip().rstrip(";").strip()
    if not re.match(r"(?is)^(select|with)\b", sql) or ";" in re.sub(r"'(?:[^']|'')*'", "", sql):
        raise RuntimeError("só um SELECT por vez")
    exe = shutil.which("dbt")
    if not exe:
        raise RuntimeError("dbt não está instalado ou o ambiente virtual dele não está ativo")
    cmd = [exe, "--quiet", "--no-use-colors", "show", "--inline", com_ref(proj, sql), "--limit", "-1", "--output", "json"]
    r = subprocess.run(cmd + (["--target", target] if target else []), cwd=proj["pasta"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", stdin=subprocess.DEVNULL, timeout=600)
    i = r.stdout.find("{")
    if r.returncode or i < 0:
        linhas = [l.strip() for l in (r.stdout + r.stderr).splitlines() if l.strip()]
        raise RuntimeError(" ".join(linhas[-4:])[:500] or "o dbt falhou sem mensagem")
    return json.JSONDecoder().raw_decode(r.stdout[i:])[0].get("show") or []


# -------------------------------------------------------------------- cli ----
def powerbi(raiz, relacoes, coluna):
    """Linhas com o que o Power BI (.pbip) lê das relações afetadas."""
    import squad_powerbi as P
    dados = P.carregar(raiz)
    out = []
    for r in relacoes:
        for x in P.impacto(dados, r, coluna) if dados["modelos"] else []:
            paginas = sorted({f"{rel} > {pg}" for rel, pg, _, _ in x["visuais"]})
            medidas = [m for m, _ in x["medidas"]]
            if coluna and not x["colunas"]:
                out.append(f"{x['modelo']} lê {r}, mas não carrega uma coluna chamada {coluna}: confira")
                continue
            out.append(f"{x['modelo']} lê {r} | medidas: {', '.join(medidas) or 'nenhuma'} | páginas: {', '.join(paginas) or 'nenhuma'}")
    out += [f"leitura parcial de {os.path.basename(m['pasta'])}: medidas e origem não foram vistas" for m in dados["modelos"] if m["parcial"]]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--raiz", default=ROOT)
    p.add_argument("--projeto", help="nome ou pasta do projeto dbt, quando há mais de um")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("mapa")
    i = sub.add_parser("impacto")
    i.add_argument("objeto")
    i.add_argument("--coluna")
    sub.add_parser("verificar")
    c = sub.add_parser("consultar")
    c.add_argument("--target")
    a = p.parse_args()
    projs = [carregar(d) for d in achar(a.raiz)]
    if a.projeto:
        projs = [x for x in projs if a.projeto in (x["nome"], os.path.relpath(x["pasta"], a.raiz).replace(os.sep, "/"))]
    if not projs:
        sys.exit("não achei o projeto dbt" if a.projeto or a.cmd == "consultar" else print("Nenhum projeto dbt no repositório.") or 0)
    rel = lambda x: os.path.relpath(x, a.raiz).replace(os.sep, "/")  # noqa: E731
    if a.cmd == "consultar":
        if len(projs) > 1:
            sys.exit("há mais de um projeto dbt: use --projeto " + " | ".join(x["nome"] for x in projs))
        try:
            for l in consultar(projs[0], sys.stdin.read(), a.target):
                print(*("NULL" if v is None else v for v in l.values()))
        except (RuntimeError, ValueError, subprocess.TimeoutExpired) as e:
            sys.exit(f"erro: {e}")
        return
    ruim, achou = False, False
    for x in projs:
        for v in x["avisos"]:
            print("AVISO:", v)
        if a.cmd == "mapa":
            print(f"PROJETO {x['nome']} ({rel(x['pasta'])})")
            for (s, t), f in x["fontes"].items():
                print(f"  fonte {s}.{t} -> {f['schema']}.{f['tabela']}")
            for n, y in x["nos"].items():
                de = sorted(r for r, _ in y["refs"]) + sorted(".".join(s) for s in y["fontes"])
                print(f"  {y['tipo']} {n} <- {', '.join(de) or '-'} | testes: {y['testes']}")
            for e in x["exposures"]:
                print(f"  exposure {e['nome']} ({e['tipo']}) <- {', '.join(sorted(r for r, _ in e['refs']))}")
        elif a.cmd == "impacto":
            r = impacto(x, a.objeto, a.coluna)
            if r is None:
                continue
            achou = True
            print(f"PROJETO {x['nome']}: {', '.join(sorted(r['nos'] | {'.'.join(f) for f in r['fontes']}))}" + (f", coluna {a.coluna}" if a.coluna else ""))
            for n, y in r["modelos"].items():
                print(f"  modelo {n} ({rel(y['arquivo'])}): via {y['por']}, {y['motivo']}")
            if not r["modelos"]:
                print("  nenhum modelo abaixo" + (" usa a coluna" if a.coluna else ""))
            for t in r["testes"]:
                print(f"  teste {t['nome']} ({rel(t['arquivo'])})")
            for e in r["exposures"]:
                print(f"  exposure: {e['nome']} ({e['tipo']}" + (f", dono: {e['dono']}" if e["dono"] else "") + ")")
            for l in powerbi(a.raiz, r["relacoes"], a.coluna):
                print("  Power BI:", l)
        else:
            erros, avisos = verificar(x)
            for v in avisos:
                print("AVISO:", v)
            for v in erros:
                print("QUEBRADO", v)
            print(f"PROJETO {x['nome']}: " + (f"{len(erros)} referência(s) quebrada(s)" if erros else "ok, todo ref() e source() existe"))
            ruim |= bool(erros)
    if a.cmd == "impacto" and not achou:
        print(f"Nenhum modelo ou fonte do dbt se chama {a.objeto}.")
    sys.exit(1 if ruim else 0)


if __name__ == "__main__":
    main()
