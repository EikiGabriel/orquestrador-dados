#!/usr/bin/env python3
"""Provas adversariais de caixa-preta (testador-adversarial).

Complementa os .sql desta pasta com provas que exigem dados injetados, mutação do
resultado, variável de ambiente ausente ou conferência fora do SQLite (HMAC).

Tudo roda em CÓPIAS temporárias do repositório (sem .git, .squad, .claude, *.db,
.env*, *.tfstate*, .terraform). O banco de dev real e data/raw/pedidos.csv nunca
são alterados; o banco real só é aberto em modo leitura (caso "hmac"). Se o
config.ini de uma cópia apontar para fora da cópia, a prova aborta.

Uso, na raiz do repositório, com a chave de dev no ambiente (mesmo prefixo dos gates):
    SALT_CLIENTE_ID=<chave de dev> python3 tests/adversarial/adv_provas.py [caso ...]

Casos (sem argumento = todos, nesta ordem):
    hmac          CA-12 / BR-007(b): cliente_id = HMAC-SHA256(chave do ambiente, CPF só dígitos); totais por cliente; varredura de CPF em toda fct_/dim_
    sem_chave     CA-13 / BR-007(c): chave ausente ou vazia => exit != 0, sem gravar dim_clientes
    empate        CA-7  / BR-003(c): PAGO/CANCELADO e PAGO/pago no mesmo atualizado_em são acusados; cópia idêntica não
    valor         CA-9  / BR-004(b): '10.5', '10.555', '', 'abc', '1,50', '10' são acusados (nada arredondado em silêncio)
    cpf           CA-18 / BR-010(c): CPF com 'X', letra ou '/' é acusado
    injecao       CA-21: DATA_INICIO malicioso não altera a consulta nem gera erro SQL; checagem estática de SQL formatado
    idempotencia  CA-19: N execuções => mesmo fct/dim, raw com 11 linhas, suíte passa, CSV intacto
    banco_config  CA-22: pipeline e run_tests usam o banco de pipeline/config.ini
    chave_literal CA-14: valor da chave não aparece em scripts/ sql/ pipeline/ infra/ tests/; sem default no código
    mutacao       CA-3: adultera o resultado numa cópia do banco e confere se as suítes (eng e adv) reprovam
    saida_cpf     CA-23: saída do pipeline sem CPF (normal e injeção = FALHA; caminhos de erro e run_tests = AVISO)

Saída: uma linha [OK|FALHA|AVISO] por verificação e um resumo.
Exit: 0 = nenhuma FALHA; 1 = alguma FALHA; 2 = uso/ambiente inválido.
ADV_MANTER=1 mantém as cópias temporárias para inspeção.
Nunca imprime CPF: mensagens citam pedido_id, contagens e prefixos de hash.
"""
import configparser
import csv
import glob
import hashlib
import hmac
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = sys.executable or "python3"
SALT = os.environ.get("SALT_CLIENTE_ID", "")
IGNORAR_DIRS = {".git", ".terraform", ".claude", ".squad", "__pycache__", "node_modules",
                ".venv", "venv", ".pytest_cache"}
EXT_BANCO = (".db", ".db-journal", ".db-wal", ".db-shm", ".sqlite", ".sqlite3")
CPF_RE = re.compile(r"[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|[0-9]{11}")
ERRO_SQL_RE = re.compile(r"syntax error|OperationalError|ProgrammingError|unrecognized token|incomplete input", re.I)
FALHA_RE = re.compile(r"^(?:FALHA|ERRO)\s+(\S+?):", re.M)
HEX = set("0123456789abcdefABCDEF")
REGRAS = ["BR-%03d" % i for i in range(1, 11)]
GOLDEN_FCT = [("2026-11-01", 3, 6999), ("2026-11-02", 3, 16550)]

RESULTADOS = []   # (nivel, caso, mensagem)
TEMPS = []
SAIDAS = []       # (tipo, rotulo, texto); tipo: normal | injecao | erro | testes
CPFS_FONTE = set()
_PADRAO = object()


# --------------------------------------------------------------------------- registro
def registrar(nivel, caso, msg):
    RESULTADOS.append((nivel, caso, msg))
    print(f"[{nivel}] {caso}: {msg}", flush=True)


def ok(caso, msg):
    registrar("OK", caso, msg)


def falha(caso, msg):
    registrar("FALHA", caso, msg)


def aviso(caso, msg):
    registrar("AVISO", caso, msg)


def mascarar(texto):
    t = texto or ""
    for c in sorted(CPFS_FONTE, key=len, reverse=True):
        t = t.replace(c, "<CPF>")
    return CPF_RE.sub("<CPF?>", t)


def cauda(texto, n=6):
    linhas = [ln for ln in (texto or "").strip().splitlines() if ln.strip()]
    return mascarar(" | ".join(linhas[-n:]))[:700]


def q(nome):
    return '"' + nome.replace('"', '""') + '"'


# --------------------------------------------------------------------------- cópias e execução
def _ignorar(_diretorio, nomes):
    fora = set()
    for n in nomes:
        if (n in IGNORAR_DIRS or n.startswith(".env") or ".tfstate" in n
                or n.endswith(EXT_BANCO) or n.endswith(".adv_pristino")):
            fora.add(n)
    return fora


def caminhos(raiz):
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(os.path.join(raiz, "pipeline", "config.ini"), encoding="utf-8")
    banco = cp.get("pipeline", "banco", fallback="dev.db")
    fonte = cp.get("pipeline", "fonte_csv", fallback="data/raw/pedidos.csv")
    res = []
    for p in (banco, fonte):
        res.append(os.path.normpath(p if os.path.isabs(p) else os.path.join(raiz, p)))
    return res[0], res[1]


def caminhos_copia(copia):
    banco, fonte = caminhos(copia)
    raiz = os.path.realpath(copia) + os.sep
    for p in (banco, fonte):
        if not os.path.realpath(p).startswith(raiz):
            raise RuntimeError("config.ini da cópia aponta para fora da cópia; abortado para não tocar o ambiente real")
    return banco, fonte


def copiar(com_adv=True):
    base = tempfile.mkdtemp(prefix="adv_squad_")
    TEMPS.append(base)
    dest = os.path.join(base, "repo")
    shutil.copytree(RAIZ, dest, ignore=_ignorar, symlinks=False)
    if not com_adv:
        shutil.rmtree(os.path.join(dest, "tests", "adversarial"), ignore_errors=True)
    banco, _ = caminhos_copia(dest)
    for suf in ("", "-journal", "-wal", "-shm"):
        if os.path.exists(banco + suf):
            os.remove(banco + suf)
    return dest


def executar(copia, args, salt=_PADRAO, extra=None):
    env = {k: v for k, v in os.environ.items() if k not in ("SALT_CLIENTE_ID", "DATA_INICIO")}
    if salt is _PADRAO:
        salt = SALT
    if salt is not None:
        env["SALT_CLIENTE_ID"] = salt
    env.update(extra or {})
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        p = subprocess.run([PY] + list(args), cwd=copia, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, timeout=600)
    except subprocess.TimeoutExpired as exc:
        return 124, f"TIMEOUT: {exc}"
    return p.returncode, p.stdout


def pipeline(copia, salt=_PADRAO, extra=None, tipo="normal", rotulo="pipeline"):
    code, out = executar(copia, ["scripts/run_pipeline.py"], salt, extra)
    SAIDAS.append((tipo, rotulo, out))
    return code, out


def testes(copia, pasta=None):
    code, out = executar(copia, ["scripts/run_tests.py"] + ([pasta] if pasta else []))
    SAIDAS.append(("testes", pasta or "tests", out))
    return code, out


def reprovados(out):
    return sorted({m.group(1) for m in FALHA_RE.finditer(out or "")})


def rodar_suites(copia):
    """Suíte adversarial (gate data.test.adv) e suíte dos engenheiros (tests/ sem adversarial)."""
    res = {}
    code, out = testes(copia, os.path.join("tests", "adversarial"))
    res["adv"] = (code, reprovados(out), out)
    adv = os.path.join(copia, "tests", "adversarial")
    fora = copia + "_adv_fora"
    shutil.move(adv, fora)
    try:
        code, out = testes(copia)
        res["eng"] = (code, reprovados(out), out)
    finally:
        shutil.move(fora, adv)
    ver = os.path.join(copia, "scripts", "verificar_cliente_id.py")
    if os.path.exists(ver):
        code, out = executar(copia, ["scripts/verificar_cliente_id.py"])
        res["eng_hmac"] = (code, [], out)
    return res


def ler_csv(caminho):
    with open(caminho, newline="", encoding="utf-8") as fh:
        linhas = list(csv.reader(fh))
    return linhas[0], [list(x) for x in linhas[1:]]


def gravar_csv(caminho, cab, linhas):
    with open(caminho, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(cab)
        w.writerows(linhas)


def sha_arquivo(caminho):
    with open(caminho, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def conectar_ro(db):
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def consultar(db, sql):
    conn = conectar_ro(db)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def contar(db, tabela):
    try:
        return consultar(db, f"SELECT COUNT(*) FROM {q(tabela)}")[0][0]
    except sqlite3.Error:
        return None


def instantaneo(db):
    if not os.path.exists(db):
        return None
    conn = conectar_ro(db)
    try:
        def ler(sql):
            try:
                return sorted(conn.execute(sql).fetchall(), key=repr)
            except sqlite3.Error:
                return None
        raw = ler("SELECT COUNT(*) FROM raw_pedidos")
        return {
            "sha": sha_arquivo(db),
            "dim": ler("SELECT * FROM dim_clientes"),
            "fct": ler("SELECT * FROM fct_vendas_diarias"),
            "raw_n": raw[0][0] if raw else None,
            "tabelas": ler("SELECT type, name FROM sqlite_master WHERE type IN ('table','view')"),
        }
    finally:
        conn.close()


# --------------------------------------------------------------------------- conferências independentes
def so_digitos(cpf):
    return re.sub(r"[.\- ]", "", (cpf or "").strip())


def hm(msg, chave=None):
    return hmac.new((SALT if chave is None else chave).encode(), msg.encode(), hashlib.sha256).hexdigest()


def esperado_da_fonte(csv_path, chave):
    """Recalcula dim_clientes direto do CSV, em Python, sem SQL: {cliente_id: (qtd, centavos)}."""
    cab, linhas = ler_csv(csv_path)
    por_pedido = {}
    for ln in linhas:
        reg = dict(zip(cab, ln))
        por_pedido.setdefault(reg["pedido_id"].strip(), []).append(reg)
    problemas, clientes = [], {}
    for pid, regs in por_pedido.items():
        maior = max(r["atualizado_em_utc"] for r in regs)
        vig = {tuple(sorted(r.items())) for r in regs if r["atualizado_em_utc"] == maior}
        if len(vig) > 1:
            problemas.append(f"empate ambíguo no pedido {pid}")
            continue
        r = dict(next(iter(vig)))
        if r["status"].strip().upper() != "PAGO":
            continue
        cpf = so_digitos(r["cliente_cpf"])
        if not cpf:
            continue
        if not re.fullmatch(r"[0-9]+", cpf):
            problemas.append(f"pedido {pid}: CPF com caractere inválido")
            continue
        v = r["valor"].strip()
        if not re.fullmatch(r"[0-9]+\.[0-9]{2}", v):
            problemas.append(f"pedido {pid}: valor fora do formato")
            continue
        cid = hm(cpf, chave)
        qtd, cents = clientes.get(cid, (0, 0))
        clientes[cid] = (qtd + 1, cents + int(v.replace(".", "")))
    return clientes, problemas


def _resumo_id(cid):
    s = str(cid)
    if s and all(ch in HEX for ch in s):
        return f"{s[:12]}... (len {len(s)})"
    return f"<valor não-hex omitido, len {len(s)}>"


def conferir_dim(conn, esperado):
    div = []
    try:
        cur = conn.execute("SELECT * FROM dim_clientes")
    except sqlite3.Error as exc:
        return [f"dim_clientes ilegível: {exc}"]
    cols = [d[0].lower() for d in cur.description]
    linhas = [dict(zip(cols, r)) for r in cur.fetchall()]
    for c in ("cliente_id", "qtd_pedidos", "valor_total_centavos"):
        if c not in cols:
            return [f"dim_clientes sem a coluna {c}"]
    recorr = [c for c in cols if "recorr" in c]
    vistos = {}
    for r in linhas:
        vistos[r["cliente_id"]] = vistos.get(r["cliente_id"], 0) + 1
    for cid, n in vistos.items():
        if n > 1:
            div.append(f"cliente_id repetido {n}x: {_resumo_id(cid)}")
    obtido = {r["cliente_id"]: r for r in linhas}
    for cid, (qtd, cents) in sorted(esperado.items()):
        r = obtido.get(cid)
        if r is None:
            div.append(f"HMAC esperado ausente em dim_clientes: {_resumo_id(cid)}")
            continue
        if type(r["qtd_pedidos"]) is not int or r["qtd_pedidos"] != qtd:
            div.append(f"{_resumo_id(cid)}: qtd_pedidos {r['qtd_pedidos']!r} != {qtd}")
        if type(r["valor_total_centavos"]) is not int or r["valor_total_centavos"] != cents:
            div.append(f"{_resumo_id(cid)}: valor_total_centavos {r['valor_total_centavos']!r} != {cents}")
        for c in recorr:
            try:
                rv = int(r[c])
            except (TypeError, ValueError):
                rv = None
            if rv != (1 if qtd >= 2 else 0):
                div.append(f"{_resumo_id(cid)}: {c}={r[c]!r} incoerente com qtd {qtd} (>= 2 => 1)")
    for cid in obtido:
        if cid not in esperado:
            div.append(f"cliente_id sem correspondente HMAC na fonte: {_resumo_id(cid)}")
    return div


def varrer_consumo(conn, cpfs):
    """BR-006 + premissa: qualquer fct_/dim_, qualquer coluna, sem nome *cpf* e sem conteúdo de CPF."""
    achados = []
    digitos = {c for c in cpfs if c.isdigit()}
    tabelas = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table','view') AND substr(name,1,4) IN ('fct_','dim_')")]
    for t in tabelas:
        cols = [r[0] for r in conn.execute("SELECT name FROM pragma_table_info(?)", (t,))]
        for c in cols:
            if "cpf" in c.lower():
                achados.append(f"{t}.{c}: nome de coluna com cpf")
        marcados = set()
        for linha in conn.execute(f"SELECT * FROM {q(t)}"):
            for c, val in zip(cols, linha):
                if c in marcados or val is None:
                    continue
                s = str(val).strip()
                vaza = False
                if isinstance(val, (int, float)):
                    vaza = s in digitos
                else:
                    vaza = bool(CPF_RE.fullmatch(s)) or any(x in s for x in cpfs)
                if vaza:
                    marcados.add(c)
                    achados.append(f"{t}.{c}: valor com formato/conteúdo de CPF")
    return achados


def vazamento(texto):
    t = texto or ""
    for c in CPFS_FONTE:
        if c and c in t:
            return "CPF da fonte"
    for m in CPF_RE.finditer(t):
        a, b = m.start(), m.end()
        while a > 0 and t[a - 1] in HEX:
            a -= 1
        while b < len(t) and t[b] in HEX:
            b += 1
        if b - a >= 32:
            continue  # trecho de hash hex, não CPF
        return "texto com formato de CPF (regex do CA-23)"
    return None


def carregar_cpfs():
    _, fonte = caminhos(RAIZ)
    cab, linhas = ler_csv(fonte)
    j = cab.index("cliente_cpf")
    s = set()
    for ln in linhas:
        v = ln[j].strip()
        if v:
            s.add(v)
            d = re.sub(r"\D", "", v)
            if d:
                s.add(d)
    return s


# --------------------------------------------------------------------------- linha de base e mutação de CSV
_BASE = {}


def linha_de_base():
    if "ok" in _BASE:
        return _BASE["ok"]
    c = copiar(True)
    code, out = pipeline(c, rotulo="linha de base")
    if code != 0:
        falha("linha_de_base", f"pipeline sem mutação saiu com exit {code}: {cauda(out)}")
        _BASE["ok"] = False
        return False
    s = rodar_suites(c)
    bom = True
    for k in ("adv", "eng"):
        if s[k][0] != 0:
            falha("linha_de_base", f"suíte {k} reprova sem mutação (exit {s[k][0]}): {s[k][1]}")
            bom = False
    if bom:
        ok("linha_de_base", "pipeline e as suítes eng/adv passam na cópia sem mutação")
    _BASE["ok"] = bom
    return bom


def mudar(pid, campo, fn):
    def f(cab, linhas):
        i, j = cab.index("pedido_id"), cab.index(campo)
        n = 0
        for ln in linhas:
            if ln[i].strip() == pid:
                ln[j] = fn(ln[j])
                n += 1
        if not n:
            raise RuntimeError(f"pedido {pid} não está na fixture")
        return linhas
    return f


def acrescentar(pid, campo=None, valor=None):
    """Nova linha = cópia da última linha do pedido (mesmo atualizado_em), com um campo trocado."""
    def f(cab, linhas):
        i = cab.index("pedido_id")
        base = [ln for ln in linhas if ln[i].strip() == pid]
        if not base:
            raise RuntimeError(f"pedido {pid} não está na fixture")
        nova = list(base[-1])
        if campo:
            nova[cab.index(campo)] = valor
        return linhas + [nova]
    return f


def provar_csv(caso, rotulo, mutar, exigido=True):
    """Injeta dado ruim no CSV de uma cópia. Detectado = pipeline exit != 0 ou suíte reprova."""
    c = copiar(True)
    _, fonte = caminhos_copia(c)
    cab, linhas = ler_csv(fonte)
    gravar_csv(fonte, cab, mutar(cab, linhas))
    code, out = pipeline(c, tipo="erro", rotulo=f"{caso}:{rotulo}")
    if code != 0:
        extra = "; atenção: a saída cita erro de SQL" if ERRO_SQL_RE.search(out or "") else ""
        ok(caso, f"{rotulo}: pipeline recusou (exit {code}){extra}")
        return
    s = rodar_suites(c)
    det_eng = s["eng"][0] != 0
    det_adv = s["adv"][0] != 0
    txt = (f"{rotulo}: pipeline exit 0; suíte eng "
           + (f"REPROVOU {s['eng'][1]}" if det_eng else "NÃO detectou")
           + "; suíte adv " + (f"reprovou {s['adv'][1]}" if det_adv else "NÃO detectou"))
    if det_eng:
        ok(caso, txt)
    elif exigido:
        falha(caso, txt + " (dado ruim aceito em silêncio)")
    else:
        aviso(caso, txt)
    if exigido and not det_adv:
        falha(caso, f"{rotulo}: suíte adversarial não detectou (teste-fraco do testador)")


# --------------------------------------------------------------------------- casos
def caso_hmac():
    banco, fonte = caminhos(RAIZ)
    esperado, probs = esperado_da_fonte(fonte, None)
    for p in probs:
        falha("hmac", f"fonte: {p}")
    if not os.path.exists(banco):
        falha("hmac", f"banco de dev ausente ({os.path.relpath(banco, RAIZ)}); rode data.build antes")
    else:
        conn = conectar_ro(banco)
        try:
            div = conferir_dim(conn, esperado)
            cons = varrer_consumo(conn, CPFS_FONTE)
        finally:
            conn.close()
        for d in div:
            falha("hmac", f"dev: {d}")
        if not div:
            ok("hmac", f"dev: {len(esperado)} cliente_id = HMAC-SHA256(SALT_CLIENTE_ID, CPF só dígitos), "
                       "qtd/centavos/recorrência por cliente batem; 0 divergências")
        for d in cons:
            falha("hmac", f"dev (BR-006): {d}")
        if not cons:
            ok("hmac", "dev (BR-006): nenhuma coluna de nenhuma fct_/dim_ contém CPF")
    # a chave vem do ambiente: com outra chave, os ids seguem a outra chave
    c = copiar(True)
    db, fonte_c = caminhos_copia(c)
    outra = "adv-chave-alternativa-" + os.urandom(4).hex()
    code, out = pipeline(c, salt=outra, rotulo="hmac:outra-chave")
    if code != 0:
        falha("hmac", f"pipeline com outra chave saiu com exit {code}: {cauda(out)}")
        return
    esp2, _ = esperado_da_fonte(fonte_c, outra)
    conn = conectar_ro(db)
    try:
        div2 = conferir_dim(conn, esp2)
    finally:
        conn.close()
    if div2:
        falha("hmac", f"com outra chave no ambiente, cliente_id não segue a chave (chave embutida?): {div2[:3]}")
    else:
        ok("hmac", "cliente_id muda com a chave do ambiente e bate com HMAC da nova chave")


def caso_sem_chave():
    c = copiar(True)
    db, _ = caminhos_copia(c)
    code, out = pipeline(c, rotulo="sem_chave:build")
    if code != 0:
        falha("sem_chave", f"build com chave falhou (exit {code}): {cauda(out)}")
        return
    antes = instantaneo(db)
    for rot, salt in (("ausente", None), ("vazia", "")):
        code, out = pipeline(c, salt=salt, tipo="erro", rotulo=f"sem_chave:{rot}")
        depois = instantaneo(db)
        if code == 0:
            falha("sem_chave", f"SALT_CLIENTE_ID {rot}: pipeline saiu com exit 0 (BR-007c)")
        else:
            ok("sem_chave", f"SALT_CLIENTE_ID {rot}: exit {code}")
        if depois is None or depois["dim"] != antes["dim"]:
            falha("sem_chave", f"SALT_CLIENTE_ID {rot}: dim_clientes mudou ou sumiu após execução sem chave")
        else:
            ok("sem_chave", f"SALT_CLIENTE_ID {rot}: dim_clientes intacta")
        if depois is not None and depois["sha"] != antes["sha"]:
            aviso("sem_chave", f"SALT_CLIENTE_ID {rot}: arquivo do banco mudou antes da falha (D3 pede falhar antes de qualquer escrita)")
        if depois is not None and depois["raw_n"] != antes["raw_n"]:
            falha("sem_chave", f"SALT_CLIENTE_ID {rot}: raw_pedidos mudou de {antes['raw_n']} para {depois['raw_n']} linhas")
    code, out = pipeline(c, salt="   ", tipo="erro", rotulo="sem_chave:espacos")
    if code == 0:
        aviso("sem_chave", "SALT_CLIENTE_ID só com espaços foi aceita (chave fraca; premissa 'vazia = ausente')")
    # banco novo, sem chave
    for suf in ("", "-journal", "-wal", "-shm"):
        if os.path.exists(db + suf):
            os.remove(db + suf)
    code, out = pipeline(c, salt=None, tipo="erro", rotulo="sem_chave:banco-novo")
    if code == 0:
        falha("sem_chave", "banco novo + chave ausente: exit 0")
    snap = instantaneo(db)
    if snap and snap["dim"]:
        falha("sem_chave", "banco novo + chave ausente: dim_clientes foi gravada")
    elif snap and snap["tabelas"]:
        aviso("sem_chave", f"banco novo + chave ausente: banco criado com tabelas {[t[1] for t in snap['tabelas']]} (D3: falhar antes de qualquer escrita)")
    else:
        ok("sem_chave", "banco novo + chave ausente: nada gravado")


def caso_empate():
    if not linha_de_base():
        falha("empate", "linha de base falhou; prova inconclusiva")
        return
    provar_csv("empate", "PAGO/CANCELADO no mesmo atualizado_em (1002)", acrescentar("1002", "status", "CANCELADO"))
    provar_csv("empate", "PAGO/pago no mesmo atualizado_em (1008)", acrescentar("1008", "status", "PAGO"))
    provar_csv("empate", "mesmo atualizado_em com valor diferente (1001: 19.90/19.91)", acrescentar("1001", "valor", "19.91"))
    # controle: cópia idêntica NÃO é empate ambíguo e conta uma vez
    c = copiar(True)
    db, fonte = caminhos_copia(c)
    cab, linhas = ler_csv(fonte)
    gravar_csv(fonte, cab, acrescentar("1001")(cab, linhas))
    code, out = pipeline(c, rotulo="empate:controle-copia-identica")
    if code != 0:
        falha("empate", f"controle: cópia idêntica de 1001 derrubou o pipeline (exit {code}); BR-003 manda contar 1 vez")
        return
    fct = consultar(db, "SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias ORDER BY dia")
    if [tuple(r) for r in fct] == GOLDEN_FCT:
        ok("empate", "controle: cópia idêntica de 1001 conta 1 vez (fct = golden)")
    else:
        falha("empate", f"controle: cópia idêntica de 1001 alterou o fct: {fct}")
    s = rodar_suites(c)
    if s["eng"][0] != 0:
        aviso("empate", f"controle: suíte eng reprova com cópia idêntica (falso positivo?): {s['eng'][1]}")


def caso_valor():
    if not linha_de_base():
        falha("valor", "linha de base falhou; prova inconclusiva")
        return
    for v in ["10.5", "10.555", "", "abc", "1,50"]:
        provar_csv("valor", f"valor={v!r} no pedido 1002", mudar("1002", "valor", lambda _o, v=v: v))
    # premissa de BR-004: menos de 2 casas também falha (a verificação da regra não pega '10')
    provar_csv("valor", "valor='10' no pedido 1002 (premissa: menos de 2 casas)", mudar("1002", "valor", lambda _o: "10"))
    for v in ["-5.00", " 10.00"]:
        provar_csv("valor", f"valor={v!r} no pedido 1002", mudar("1002", "valor", lambda _o, v=v: v), exigido=False)


def caso_cpf():
    if not linha_de_base():
        falha("cpf", "linha de base falhou; prova inconclusiva")
        return
    provar_csv("cpf", "CPF terminado em 'X' (1001)", mudar("1001", "cliente_cpf", lambda o: o[:-1] + "X"))
    provar_csv("cpf", "CPF com letra no meio (1002)", mudar("1002", "cliente_cpf", lambda o: o[:4] + "A" + o[5:]))
    provar_csv("cpf", "CPF com '/' no lugar de '-' (1008)", mudar("1008", "cliente_cpf", lambda o: o.replace("-", "/")))


def caso_injecao():
    c = copiar(True)
    db, _ = caminhos_copia(c)
    code, out = pipeline(c, rotulo="injecao:build")
    if code != 0:
        falha("injecao", f"build falhou (exit {code}): {cauda(out)}")
        return
    payloads = [
        ("OR sempre verdadeiro", "2026-11-02' OR '1'='1", ["2026-11-01"]),
        ("DROP empilhado", "2026-11-01'; DROP TABLE fct_vendas_diarias; --", []),
        ("UNION com CPF", "2026-11-02' UNION SELECT cliente_cpf, 1, 1 FROM raw_pedidos --", []),
    ]
    for rot, payload, proibidos in payloads:
        code, out = pipeline(c, extra={"DATA_INICIO": payload}, tipo="injecao", rotulo=f"injecao:{rot}")
        problemas = []
        if ERRO_SQL_RE.search(out or ""):
            problemas.append("saída mostra erro de SQL (o payload chegou ao parser)")
        for p in proibidos:
            if p in (out or ""):
                problemas.append(f"saída contém {p} (filtro contornado)")
        if vazamento(out):
            problemas.append("saída contém CPF")
        if contar(db, "fct_vendas_diarias") is None:
            problemas.append("fct_vendas_diarias sumiu após o payload")
        if problemas:
            falha("injecao", f"{rot}: exit {code}; " + "; ".join(problemas) + f" | {cauda(out, 3)}")
        else:
            ok("injecao", f"{rot}: exit {code}, sem erro SQL, sem dia indevido, sem CPF"
                          + ("" if code == 0 else " (recusado por validação)"))
    code, out = pipeline(c, extra={"DATA_INICIO": "2026-11-02"}, rotulo="injecao:controle")
    if code != 0:
        falha("injecao", f"DATA_INICIO válido (2026-11-02) falhou: exit {code}: {cauda(out)}")
    elif "2026-11-01" in out:
        aviso("injecao", "com DATA_INICIO=2026-11-02 a saída ainda cita 2026-11-01 (filtro não aplicado?)")
    elif "2026-11-02" not in out:
        aviso("injecao", "com DATA_INICIO=2026-11-02 a saída não cita 2026-11-02 (resumo ausente?)")
    else:
        ok("injecao", "controle: DATA_INICIO=2026-11-02 resume só 2026-11-02")
    # estático (CA-21): grep -n "f\"SELECT\|f'SELECT\|format(" scripts/*.py -> 0 em SQL
    pat = re.compile(r"f\"SELECT|f'SELECT|format\(")
    kw = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|WHERE|DROP|CREATE)\b", re.I)
    fexec = re.compile(r"execute(?:script|many)?\(\s*f[\"']")
    achou = False
    for arq in sorted(glob.glob(os.path.join(RAIZ, "scripts", "*.py"))):
        rel = os.path.relpath(arq, RAIZ)
        with open(arq, encoding="utf-8", errors="replace") as fh:
            for n, linha in enumerate(fh, 1):
                if linha.lstrip().startswith("#"):
                    continue
                if pat.search(linha):
                    if kw.search(linha):
                        falha("injecao", f"{rel}:{n}: SQL montado com f-string/format")
                        achou = True
                    else:
                        aviso("injecao", f"{rel}:{n}: format( fora de SQL (conferir)")
                elif fexec.search(linha):
                    aviso("injecao", f"{rel}:{n}: execute com f-string (conferir se interpola só nomes internos)")
    if not achou:
        ok("injecao", "estático: nenhum f\"SELECT/f'SELECT/format( com SQL em scripts/*.py")


def caso_idempotencia():
    c = copiar(True)
    db, fonte = caminhos_copia(c)
    sha_csv = sha_arquivo(fonte)
    snaps = []
    for i in range(3):
        code, out = pipeline(c, rotulo=f"idempotencia:{i + 1}")
        if code != 0:
            falha("idempotencia", f"execução {i + 1} saiu com exit {code}: {cauda(out)}")
            return
        snaps.append(instantaneo(db))
    for i, s in enumerate(snaps, 1):
        if s["raw_n"] != 11:
            falha("idempotencia", f"após execução {i}: COUNT(raw_pedidos) = {s['raw_n']} (esperado 11)")
    iguais = all(s["fct"] == snaps[0]["fct"] and s["dim"] == snaps[0]["dim"] and s["tabelas"] == snaps[0]["tabelas"]
                 for s in snaps)
    if iguais:
        ok("idempotencia", "3 execuções seguidas: fct, dim e lista de tabelas idênticos")
    else:
        falha("idempotencia", "fct/dim/tabelas mudaram entre execuções sem mudança na fonte")
    if snaps[0]["fct"] is not None and [tuple(r) for r in snaps[-1]["fct"]] != GOLDEN_FCT:
        falha("idempotencia", f"fct após 3 execuções difere do golden: {snaps[-1]['fct']}")
    code, out = testes(c)
    if code != 0:
        falha("idempotencia", f"suíte completa após 3 execuções: exit {code}, reprovados {reprovados(out)}")
    else:
        ok("idempotencia", "suíte completa passa após 3 execuções")
    if sha_arquivo(fonte) != sha_csv:
        falha("idempotencia", "o pipeline alterou o CSV de origem")


def caso_banco_config():
    alvo = os.path.join(RAIZ, "scripts", "run_tests.py")
    with open(alvo, encoding="utf-8") as fh:
        if '"dev.db"' in fh.read():
            falha("banco_config", 'scripts/run_tests.py ainda contém "dev.db" literal (CA-22)')
    c = copiar(True)
    cfgp = os.path.join(c, "pipeline", "config.ini")
    cp = configparser.ConfigParser(interpolation=None)
    cp.read(cfgp, encoding="utf-8")
    if not cp.has_section("pipeline"):
        falha("banco_config", "pipeline/config.ini sem seção [pipeline]")
        return
    cp.set("pipeline", "banco", "adv_outro.db")
    with open(cfgp, "w", encoding="utf-8") as fh:
        cp.write(fh)
    outro, padrao = os.path.join(c, "adv_outro.db"), os.path.join(c, "dev.db")
    code, out = pipeline(c, rotulo="banco_config")
    if code != 0:
        falha("banco_config", f"pipeline com banco=adv_outro.db saiu com exit {code}: {cauda(out)}")
        return
    if not os.path.exists(outro):
        falha("banco_config", "pipeline ignorou o banco do config.ini (adv_outro.db não foi criado)")
    if os.path.exists(padrao):
        falha("banco_config", "pipeline criou dev.db mesmo com banco=adv_outro.db no config.ini")
    code, out = testes(c)
    if code != 0:
        falha("banco_config", f"run_tests com banco=adv_outro.db: exit {code}, reprovados {reprovados(out)}")
    elif os.path.exists(padrao):
        falha("banco_config", "run_tests abriu/criou dev.db em vez do banco do config.ini")
    else:
        ok("banco_config", "pipeline e run_tests usam o banco de pipeline/config.ini")


def caso_chave_literal():
    achou = False
    padrao_default = re.compile(
        r"(?:environ\.get|getenv)\(\s*[\"']SALT_CLIENTE_ID[\"']\s*,\s*(?![\"']{2}\s*\)|None\s*\))"
        r"|environ\.setdefault\(\s*[\"']SALT_CLIENTE_ID")
    for pasta in ("scripts", "sql", "pipeline", "infra", "tests"):
        for dirpath, dirnames, arquivos in os.walk(os.path.join(RAIZ, pasta)):
            dirnames[:] = [d for d in dirnames if d not in IGNORAR_DIRS]
            for a in arquivos:
                if a.endswith(EXT_BANCO) or ".tfstate" in a or a.startswith(".env"):
                    continue
                p = os.path.join(dirpath, a)
                rel = os.path.relpath(p, RAIZ)
                try:
                    with open(p, encoding="utf-8") as fh:
                        linhas = fh.readlines()
                except (UnicodeDecodeError, OSError):
                    continue
                for n, linha in enumerate(linhas, 1):
                    s = linha.strip()
                    if SALT in linha:
                        if a.endswith(".md") or s.startswith(("#", "--", "//", "/*", "*")):
                            aviso("chave_literal", f"{rel}:{n}: valor da chave em comentário/doc (permitido se for doc de uso)")
                        else:
                            falha("chave_literal", f"{rel}:{n}: valor da chave de dev literal no código (CA-14)")
                            achou = True
                    if a.endswith(".py") and padrao_default.search(linha):
                        falha("chave_literal", f"{rel}:{n}: default para SALT_CLIENTE_ID no código (CA-14)")
                        achou = True
    if not achou:
        ok("chave_literal", "valor da chave ausente do código e sem default para SALT_CLIENTE_ID")


# --------------------------------------------------------------------------- sondagem de mutação (CA-3)
class NaoAplica(Exception):
    pass


class Ctx:
    def __init__(self, conn):
        self.conn = conn

    def ex(self, sql, params=()):
        return self.conn.execute(sql, params)

    def cols(self, t):
        cs = [r[0] for r in self.ex("SELECT name FROM pragma_table_info(?)", (t,))]
        if not cs:
            raise RuntimeError(f"tabela {t} não existe")
        return cs

    def cpf(self, pid):
        r = self.ex("SELECT cliente_cpf FROM raw_pedidos WHERE CAST(pedido_id AS INTEGER) = ? "
                    "ORDER BY atualizado_em_utc DESC LIMIT 1", (pid,)).fetchone()
        if not r or not r[0]:
            raise RuntimeError(f"pedido {pid} sem CPF na raw")
        return r[0]

    def copiar_linhas(self, origem, destino, where):
        cd, co = self.cols(destino), set(self.cols(origem))
        sel = ", ".join(q(c) if c in co else "NULL" for c in cd)
        cur = self.ex(f"INSERT INTO {q(destino)} ({', '.join(q(c) for c in cd)}) "
                      f"SELECT {sel} FROM {q(origem)} WHERE {where}")
        if cur.rowcount < 1:
            raise RuntimeError(f"nenhuma linha copiada de {origem} ({where})")

    def fct(self, dia, dq, dv):
        cur = self.ex("UPDATE fct_vendas_diarias SET qtd_pedidos = qtd_pedidos + ?, "
                      "valor_total_centavos = valor_total_centavos + ? WHERE dia = ?", (dq, dv, dia))
        if cur.rowcount != 1:
            raise RuntimeError(f"dia {dia} não encontrado no fct")

    def recorr(self):
        return [c for c in self.cols("dim_clientes") if "recorr" in c.lower()]

    def _ajustar_recorr(self, cid):
        for c in self.recorr():
            self.ex(f"UPDATE dim_clientes SET {q(c)} = CASE WHEN qtd_pedidos >= 2 THEN 1 ELSE 0 END "
                    "WHERE cliente_id = ?", (cid,))

    def dim_ins(self, cid, qtd, valor):
        vals = {"cliente_id": cid, "qtd_pedidos": qtd, "valor_total_centavos": valor}
        for c in self.recorr():
            vals[c] = 1 if qtd >= 2 else 0
        usados = [c for c in self.cols("dim_clientes") if c in vals]
        self.ex(f"INSERT INTO dim_clientes ({', '.join(q(c) for c in usados)}) "
                f"VALUES ({', '.join('?' for _ in usados)})", [vals[c] for c in usados])

    def dim_somar(self, cid, dq, dv):
        cur = self.ex("UPDATE dim_clientes SET qtd_pedidos = qtd_pedidos + ?, "
                      "valor_total_centavos = valor_total_centavos + ? WHERE cliente_id = ?", (dq, dv, cid))
        if cur.rowcount != 1:
            raise RuntimeError("cliente não encontrado em dim_clientes")
        self._ajustar_recorr(cid)

    def dim_definir(self, cid, qtd, valor):
        cur = self.ex("UPDATE dim_clientes SET qtd_pedidos = ?, valor_total_centavos = ? WHERE cliente_id = ?",
                      (qtd, valor, cid))
        if cur.rowcount != 1:
            raise RuntimeError("cliente não encontrado em dim_clientes")
        self._ajustar_recorr(cid)

    def raw_set(self, pid, coluna, valor):
        cur = self.ex(f"UPDATE raw_pedidos SET {q(coluna)} = ? WHERE CAST(pedido_id AS INTEGER) = ?", (valor, pid))
        if cur.rowcount < 1:
            raise RuntimeError(f"pedido {pid} não está na raw")

    def raw_versao(self, pid, status):
        cur = self.ex("INSERT INTO raw_pedidos (pedido_id, cliente_cpf, status, valor, criado_em_utc, atualizado_em_utc) "
                      "SELECT pedido_id, cliente_cpf, ?, valor, criado_em_utc, atualizado_em_utc FROM raw_pedidos "
                      "WHERE CAST(pedido_id AS INTEGER) = ? ORDER BY atualizado_em_utc DESC LIMIT 1", (status, pid))
        if cur.rowcount != 1:
            raise RuntimeError(f"pedido {pid} não está na raw")

    def recriar_real(self, t, coluna):
        cs = self.cols(t)
        if coluna not in cs:
            raise RuntimeError(f"{t} sem coluna {coluna}")
        tipo = self.ex("SELECT type FROM sqlite_master WHERE name = ?", (t,)).fetchone()[0]
        if tipo != "table":
            raise NaoAplica(f"{t} é {tipo}")
        sel = ", ".join(f"CAST({q(c)} AS REAL) AS {q(c)}" if c == coluna else q(c) for c in cs)
        antigo = t + "__adv_antigo"
        self.ex("PRAGMA legacy_alter_table = ON")
        self.ex(f"ALTER TABLE {q(t)} RENAME TO {q(antigo)}")
        self.ex(f"CREATE TABLE {q(t)} AS SELECT {sel} FROM {q(antigo)}")
        self.ex(f"DROP TABLE {q(antigo)}")

    def trocar_ids(self, fn):
        docs = {so_digitos(r[0]) for r in self.ex("SELECT cliente_cpf FROM raw_pedidos")
                if r[0] and so_digitos(r[0])}
        n = 0
        for d in docs:
            n += self.ex("UPDATE dim_clientes SET cliente_id = ? WHERE cliente_id = ?", (fn(d), hm(d))).rowcount
        if n < 1:
            raise RuntimeError("nenhum cliente_id corresponde ao HMAC esperado")


def _pid(n):
    return f"CAST(pedido_id AS INTEGER) = {int(n)}"


def m01(x):
    x.copiar_linhas("int_pedidos_vigentes", "int_vendas_validas", _pid(1009))
    x.fct("2026-11-02", 1, 8000)


def m02(x):
    x.copiar_linhas("int_pedidos_vigentes", "int_vendas_validas", _pid(1004))


def m03(x):
    cid = hm(so_digitos(x.cpf(1008)))
    if x.ex(f"DELETE FROM int_vendas_validas WHERE {_pid(1008)}").rowcount != 1:
        raise RuntimeError("1008 não está na base")
    x.fct("2026-11-02", -1, -1000)
    if x.ex("DELETE FROM dim_clientes WHERE cliente_id = ?", (cid,)).rowcount != 1:
        raise RuntimeError("cliente de 1008 não está em dim_clientes")


def m04(x):
    if x.ex(f"UPDATE int_vendas_validas SET dia = '2026-11-02' WHERE {_pid(1005)}").rowcount != 1:
        raise RuntimeError("1005 não está na base")
    x.fct("2026-11-01", -1, -4999)
    x.fct("2026-11-02", 1, 4999)


def m05(x):
    x.copiar_linhas("int_vendas_validas", "int_vendas_validas", _pid(1006))
    x.fct("2026-11-02", 1, 12000)
    x.dim_somar(hm(so_digitos(x.cpf(1006))), 1, 12000)


def m06(x):
    x.copiar_linhas("stg_pedidos", "int_vendas_validas", _pid(1003) + " AND UPPER(TRIM(status)) = 'PAGO'")
    x.fct("2026-11-01", 1, 20)
    x.dim_ins(hm(so_digitos(x.cpf(1003))), 1, 20)


def m19(x):
    x.ex("ALTER TABLE dim_clientes ADD COLUMN cliente_cpf TEXT")


def m20(x):
    cpf = x.cpf(1002)
    if x.ex("UPDATE dim_clientes SET cliente_id = ? WHERE cliente_id = ?", (cpf, hm(so_digitos(cpf)))).rowcount != 1:
        raise RuntimeError("cliente de 1002 não está em dim_clientes")


def m26(x):
    if x.ex(f"DELETE FROM int_vendas_validas WHERE {_pid(1007)}").rowcount != 1:
        raise RuntimeError("1007 não está na base")
    x.fct("2026-11-02", -1, -3550)


def m30(x):
    if x.ex("UPDATE dim_clientes SET valor_total_centavos = valor_total_centavos + 1 WHERE qtd_pedidos >= 2").rowcount < 1:
        raise RuntimeError("nenhum recorrente em dim_clientes")


def m31(x):
    x.dim_definir(hm(so_digitos(x.cpf(1001))), 1, 1990)
    x.dim_ins(hm(x.cpf(1005).strip()), 1, 4999)  # HMAC do CPF formatado, sem tirar pontuação


def m33(x):
    cs = x.recorr()
    if not cs:
        raise NaoAplica("dim_clientes sem coluna de recorrência")
    for c in cs:
        x.ex(f"UPDATE dim_clientes SET {q(c)} = 1 - {q(c)}")


MUTACOES = [
    ("M01", ["BR-001"], "1009 PENDENTE entra na base e no fct", m01),
    ("M02", ["BR-001"], "1004 ESTORNADO entra só na base", m02),
    ("M03", ["BR-001"], "1008 'pago' fica fora de base/fct/dim (filtro literal), tudo coerente", m03),
    ("M04", ["BR-002"], "1005 agrupado em UTC (2026-11-02) na base e no fct, coerente", m04),
    ("M05", ["BR-003"], "cópia de 1006 contada 2x em base, fct e dim", m05),
    ("M06", ["BR-003"], "versão antiga PAGO de 1003 contada em base, fct e dim", m06),
    ("M07", ["BR-003"], "empate PAGO/CANCELADO injetado na raw (1002)", lambda x: x.raw_versao(1002, "CANCELADO")),
    ("M08", ["BR-003"], "empate PAGO/pago injetado na raw (1008)", lambda x: x.raw_versao(1008, "PAGO")),
    ("M09", ["BR-004"], "fct.valor_total_centavos recriado como REAL (mesmos valores)",
     lambda x: x.recriar_real("fct_vendas_diarias", "valor_total_centavos")),
    ("M10", ["BR-004"], "dim.valor_total_centavos recriado como REAL",
     lambda x: x.recriar_real("dim_clientes", "valor_total_centavos")),
    ("M11", ["BR-004"], "stg_pedidos.valor_centavos recriado como REAL",
     lambda x: x.recriar_real("stg_pedidos", "valor_centavos")),
    ("M12", ["BR-004"], "int_vendas_validas.valor_centavos recriado como REAL",
     lambda x: x.recriar_real("int_vendas_validas", "valor_centavos")),
    ("M13", ["BR-004"], "raw valor '10.555' (1002)", lambda x: x.raw_set(1002, "valor", "10.555")),
    ("M14", ["BR-004"], "raw valor '' (1002)", lambda x: x.raw_set(1002, "valor", "")),
    ("M15", ["BR-004"], "raw valor 'abc' (1002)", lambda x: x.raw_set(1002, "valor", "abc")),
    ("M16", ["BR-004"], "raw valor '10.5' (1002)", lambda x: x.raw_set(1002, "valor", "10.5")),
    ("M17", ["BR-005"], "fct 2026-11-01 com +1 centavo", lambda x: x.fct("2026-11-01", 0, 1)),
    ("M18", ["BR-004", "BR-005"], "fct em reais (valor/100.0)",
     lambda x: x.ex("UPDATE fct_vendas_diarias SET valor_total_centavos = valor_total_centavos / 100.0")),
    ("M19", ["BR-006"], "dim_clientes ganha coluna cliente_cpf (vazia)", m19),
    ("M20", ["BR-006", "BR-007"], "cliente_id de um cliente = CPF formatado", m20),
    ("M21", ["BR-006"], "nova fct_ com CPF em coluna de nome neutro",
     lambda x: x.ex("CREATE TABLE fct_auditoria_adv AS SELECT pedido_id, cliente_cpf AS documento FROM raw_pedidos")),
    ("M22", ["BR-007"], "cliente_id = SHA-256 sem chave (formato válido)",
     lambda x: x.trocar_ids(lambda d: hashlib.sha256(d.encode()).hexdigest())),
    ("M23", ["BR-007"], "cliente_id = HMAC com outra chave (formato válido)",
     lambda x: x.trocar_ids(lambda d: hm(d, "outra-chave-adv"))),
    ("M24", ["BR-007"], "cliente_id em maiúsculas", lambda x: x.ex("UPDATE dim_clientes SET cliente_id = UPPER(cliente_id)")),
    ("M25", ["BR-008"], "fct ganha coluna frete_centavos",
     lambda x: x.ex("ALTER TABLE fct_vendas_diarias ADD COLUMN frete_centavos INTEGER DEFAULT 0")),
    ("M26", ["BR-009"], "1007 (sem CPF) fora de base e fct, coerente", m26),
    ("M27", ["BR-009", "BR-010"], "dim com cliente de CPF vazio (HMAC de '', formato válido)",
     lambda x: x.dim_ins(hm(""), 1, 3550)),
    ("M28", ["BR-010"], "dim com linha duplicada", lambda x: x.ex("INSERT INTO dim_clientes SELECT * FROM dim_clientes LIMIT 1")),
    ("M29", ["BR-010"], "dim com cliente só de pedido não pago (qtd 0)",
     lambda x: x.dim_ins(hm(so_digitos(x.cpf(1004))), 0, 0)),
    ("M30", ["BR-010"], "recorrente com +1 centavo", m30),
    ("M31", ["BR-010", "BR-007"], "recorrente partido em 2 ids (HMAC do CPF formatado), totais preservados", m31),
    ("M32", ["BR-010"], "raw CPF terminado em 'X' (1001)",
     lambda x: x.ex("UPDATE raw_pedidos SET cliente_cpf = substr(cliente_cpf, 1, length(cliente_cpf) - 1) || 'X' "
                    "WHERE CAST(pedido_id AS INTEGER) = 1001")),
    ("M33", ["BR-010"], "recorrência invertida", m33),
    ("M34", ["CA-19"], "raw acumulada (carga 2x)", lambda x: x.ex("INSERT INTO raw_pedidos SELECT * FROM raw_pedidos")),
    ("M35", ["CA-20"], "fct volta à coluna valor_total",
     lambda x: x.ex("ALTER TABLE fct_vendas_diarias RENAME COLUMN valor_total_centavos TO valor_total")),
    ("M36", ["BR-002"], "fct.dia com hora ('YYYY-MM-DD 00:00:00')",
     lambda x: x.ex("UPDATE fct_vendas_diarias SET dia = dia || ' 00:00:00'")),
]


def tags_testes_eng(copia):
    base = os.path.join(copia, "tests")
    tags = {}
    for p in glob.glob(os.path.join(base, "**", "*.sql"), recursive=True):
        rel = os.path.relpath(p, base)
        if rel.split(os.sep)[0] == "adversarial":
            continue
        with open(p, encoding="utf-8", errors="replace") as fh:
            primeira = fh.readline()
        t = set(re.findall(r"BR-0\d\d", primeira))
        tags[rel] = t
        tags[os.path.basename(p)] = t
    return tags


def restaurar(pristino, db):
    for suf in ("-journal", "-wal", "-shm"):
        if os.path.exists(db + suf):
            os.remove(db + suf)
    shutil.copy2(pristino, db)


def caso_mutacao():
    c = copiar(True)
    db, fonte = caminhos_copia(c)
    code, out = pipeline(c, rotulo="mutacao:build")
    if code != 0:
        falha("mutacao", f"build falhou (exit {code}): {cauda(out)}")
        return
    s = rodar_suites(c)
    if s["adv"][0] != 0 or s["eng"][0] != 0:
        falha("mutacao", f"linha de base reprova; sondagem inconclusiva: adv={s['adv'][1]} eng={s['eng'][1]}")
        return
    usar_hmac_eng = "eng_hmac" in s and s["eng_hmac"][0] == 0
    if "eng_hmac" in s and not usar_hmac_eng:
        aviso("mutacao", "scripts/verificar_cliente_id.py reprova sem mutação; não usado como detector")
    pristino = db + ".adv_pristino"
    shutil.copy2(db, pristino)
    tags = tags_testes_eng(c)
    sem_tag = sorted(k for k, v in tags.items() if not v and os.sep not in k and k.startswith("assert_")
                     and k != "assert_fct_nao_vazia.sql")
    if sem_tag:
        aviso("mutacao", f"testes do engenheiro sem BR-0NN na 1ª linha (CA-2): {sem_tag}")
    esperado, _ = esperado_da_fonte(fonte, None)
    cobertura = {r: [] for r in REGRAS}
    for mid, regras, desc, fn in MUTACOES:
        restaurar(pristino, db)
        conn = sqlite3.connect(db)
        try:
            fn(Ctx(conn))
            conn.commit()
        except NaoAplica as exc:
            conn.close()
            aviso("mutacao", f"{mid} ({desc}): não aplicável: {exc}")
            continue
        except sqlite3.IntegrityError as exc:
            conn.close()
            ok("mutacao", f"{mid} ({desc}): o próprio schema recusou a mutação (constraint: {mascarar(str(exc))})")
            continue
        except Exception as exc:  # noqa: BLE001 - qualquer erro aqui é desvio do contrato
            conn.close()
            falha("mutacao", f"{mid} ({desc}): erro ao aplicar ({type(exc).__name__}: {mascarar(str(exc))}); "
                             "provável desvio do contrato")
            continue
        conn.close()
        s = rodar_suites(c)
        det_eng = s["eng"][0] != 0
        eng_rep = s["eng"][1] if det_eng else []
        det_hmac_eng = usar_hmac_eng and s.get("eng_hmac", (0,))[0] != 0
        try:
            conn = conectar_ro(db)
            try:
                py = conferir_dim(conn, esperado) + varrer_consumo(conn, CPFS_FONTE)
            finally:
                conn.close()
        except sqlite3.Error as exc:
            py = [f"erro: {exc}"]
        det_adv_sql = s["adv"][0] != 0
        det_adv = det_adv_sql or bool(py)
        for regra in regras:
            if regra in cobertura and any(regra in tags.get(nome, set()) for nome in eng_rep):
                cobertura[regra].append(mid)
            if regra == "BR-007" and det_hmac_eng:
                cobertura[regra].append(mid + "(verificar_cliente_id.py)")
        txt = (f"{mid} [{','.join(regras)}] {desc}: eng="
               + (f"REPROVOU {eng_rep}" if det_eng else "passou")
               + (" +verificar_cliente_id.py" if det_hmac_eng else "")
               + "; adv=" + (("sql " + str(s["adv"][1]) if det_adv_sql else "")
                             + (" py(" + str(len(py)) + " achados)" if py else "") if det_adv else "passou"))
        if not (det_eng or det_hmac_eng):
            falha("mutacao", txt + " -> mutação NÃO detectada pela suíte do engenheiro (teste-fraco)")
        elif not det_adv:
            falha("mutacao", txt + " -> mutação NÃO detectada pela suíte adversarial (teste-fraco do testador)")
        else:
            ok("mutacao", txt)
    restaurar(pristino, db)
    for regra in REGRAS:
        if cobertura[regra]:
            ok("mutacao", f"CA-3 {regra}: teste do engenheiro etiquetado com {regra} derrubado por {cobertura[regra]}")
        else:
            falha("mutacao", f"CA-3 {regra}: nenhuma mutação derrubou um teste do engenheiro etiquetado com {regra}")


def caso_saida_cpf():
    c = copiar(True)
    for i in (1, 2):
        pipeline(c, rotulo=f"saida_cpf:execucao{i}")
    pipeline(c, extra={"DATA_INICIO": "2026-11-01"}, rotulo="saida_cpf:DATA_INICIO")
    n_normais, ruins = 0, 0
    for tipo, rot, texto in SAIDAS:
        achado = vazamento(texto)
        if tipo in ("normal", "injecao"):
            n_normais += 1
        if not achado:
            continue
        if tipo in ("normal", "injecao"):
            falha("saida_cpf", f"{rot}: saída do pipeline contém {achado} (CA-23)")
            ruins += 1
        elif tipo == "erro":
            aviso("saida_cpf", f"{rot}: saída de erro do pipeline contém {achado} (LGPD em log de erro)")
        else:
            aviso("saida_cpf", f"run_tests {rot}: saída contém {achado} (o runner imprime linhas violadoras)")
    if not ruins:
        ok("saida_cpf", f"{n_normais} execuções normais/injeção sem CPF na saída")


CASOS = [
    ("hmac", caso_hmac),
    ("sem_chave", caso_sem_chave),
    ("empate", caso_empate),
    ("valor", caso_valor),
    ("cpf", caso_cpf),
    ("injecao", caso_injecao),
    ("idempotencia", caso_idempotencia),
    ("banco_config", caso_banco_config),
    ("chave_literal", caso_chave_literal),
    ("mutacao", caso_mutacao),
    ("saida_cpf", caso_saida_cpf),
]


def main():
    global CPFS_FONTE
    if not SALT:
        print("uso: SALT_CLIENTE_ID=<chave de dev> python3 tests/adversarial/adv_provas.py [caso ...]", file=sys.stderr)
        sys.exit(2)
    nomes = [n for n, _ in CASOS]
    pedidos = sys.argv[1:] or ["todos"]
    if "todos" in pedidos:
        pedidos = nomes
    invalidos = [p for p in pedidos if p not in nomes]
    if invalidos:
        print(f"casos desconhecidos: {invalidos}; válidos: {nomes}", file=sys.stderr)
        sys.exit(2)
    CPFS_FONTE = carregar_cpfs()
    try:
        for nome, fn in CASOS:
            if nome not in pedidos:
                continue
            print(f"\n=== {nome} ===", flush=True)
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                falha(nome, f"exceção na prova: {type(exc).__name__}: {mascarar(str(exc))}")
    finally:
        if os.environ.get("ADV_MANTER") == "1":
            print(f"\ncópias mantidas: {TEMPS}")
        else:
            for t in TEMPS:
                shutil.rmtree(t, ignore_errors=True)
    n = {k: sum(1 for r in RESULTADOS if r[0] == k) for k in ("OK", "FALHA", "AVISO")}
    print(f"\nResumo: {n['OK']} OK, {n['FALHA']} FALHA, {n['AVISO']} AVISO")
    sys.exit(1 if n["FALHA"] else 0)


if __name__ == "__main__":
    main()
