#!/usr/bin/env python3
"""Sondas adversariais (caixa-preta) do pipeline de vendas.

Escritas a partir do brief (CA-n), das regras (BR-xxx / PR-n / PB-n) e do Contrato de
02-plano.md, SEM ler a implementação. Cada sonda gera CSV/DB mutados em diretório
temporário e roda o pipeline com PIPELINE_CSV / PIPELINE_DB apontando para lá.

Nunca toca o dev.db do gate nem data/raw/pedidos.csv (verifica sha256 antes/depois).
Nunca imprime CPF nem salt: toda saída capturada é redigida antes de ser mostrada.

Uso (na raiz do repo):
  python3 tests/adversarial/sondas.py              # todas as sondas contra a implementação
  python3 tests/adversarial/sondas.py --so P03,P05 # só algumas
  python3 tests/adversarial/sondas.py --autoteste  # valida os .sql adversariais contra um
                                                   # banco de referência próprio + mutações
                                                   # (não executa a implementação)
  python3 tests/adversarial/sondas.py --listar

Saída: uma linha por verificação, nível FALHA (bloqueia; exit 1) ou AVISO (informativo).
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import hashlib
import hmac
import io
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parents[1]
CSV_DEV = REPO / "data" / "raw" / "pedidos.csv"
DB_DEV = REPO / "dev.db"
PIPELINE = REPO / "scripts" / "run_pipeline.py"
RUN_TESTS = REPO / "scripts" / "run_tests.py"
COLS = ["pedido_id", "cliente_cpf", "status", "valor", "criado_em_utc", "atualizado_em_utc"]

SALT = "salt-de-dev"
SALT_OUTRO = "salt-adv-outro-7f3a"
TIMEOUT = 180

CPF_FMT = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
VALOR_OK = re.compile(r"[0-9]+\.[0-9]{2}")  # usado com fullmatch e só ASCII

# Esperados fixos do brief (CA-18 / CA-19) para o CSV de dev.
CA18 = [("2026-11-01", 3, 6999, "69.99"), ("2026-11-02", 3, 16550, "165.50")]
CA19 = {  # dígitos -> (qtd, centavos, recorrente)
    "12345678909": (2, 6989, 1),
    "98765432100": (1, 10, 0),
    "22233344455": (1, 12000, 0),
    "33344455566": (1, 1000, 0),
}
CA19_AUSENTES = ["11122233344", "55566677788", "44455566677"]


# --------------------------------------------------------------------------- utilidades
class Resultado:
    def __init__(self):
        self.itens: list[tuple[str, str, bool, str]] = []
        self.segredos: set[str] = set()

    def redigir(self, texto: str) -> str:
        texto = CPF_FMT.sub("<CPF>", texto)
        for s in sorted(self.segredos, key=len, reverse=True):
            if s and len(s) >= 4:
                texto = texto.replace(s, "<REDIGIDO>")
        return texto

    def check(self, sid: str, ok: bool, detalhe: str, nivel: str = "FALHA"):
        detalhe = self.redigir(detalhe)
        self.itens.append((sid, nivel, bool(ok), detalhe))
        marca = "OK   " if ok else ("FALHA" if nivel == "FALHA" else "AVISO")
        print(f"[{marca}] {sid}: {detalhe}", flush=True)

    def falhas(self):
        return [i for i in self.itens if i[1] == "FALHA" and not i[2]]


R = Resultado()


def sha256_arquivo(p: Path) -> str | None:
    if not p.exists():
        return None
    return hashlib.sha256(p.read_bytes()).hexdigest()


def hmac_hex(salt: str, digitos: str) -> str:
    return hmac.new(salt.encode("utf-8"), digitos.encode("utf-8"), hashlib.sha256).hexdigest()


def digitos(cpf: str | None) -> str:
    return "".join(ch for ch in (cpf or "") if ch in "0123456789")


def ler_csv_dev() -> list[dict]:
    with open(CSV_DEV, newline="", encoding="utf-8") as f:
        return [dict(r) for r in csv.DictReader(f)]


def escrever_csv(path: Path, linhas: list[dict], cabecalho: list[str] | None = None, bom=False):
    cab = cabecalho or COLS
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cab)
    for l in linhas:
        w.writerow([l.get(c, "") for c in cab])
    path.write_text(("﻿" if bom else "") + buf.getvalue(), encoding="utf-8")


def env_base(salt: str | None = SALT, data_inicio: str | None = None, **extra) -> dict:
    env = dict(os.environ)
    for k in ("SALT_CLIENTE_ID", "PIPELINE_DB", "PIPELINE_CSV", "DATA_INICIO"):
        env.pop(k, None)
    if salt is not None:
        env["SALT_CLIENTE_ID"] = salt
    if data_inicio is not None:
        env["DATA_INICIO"] = data_inicio
    env.update(extra)
    return env


def _guarda_caminhos(csv_path: Path | None, db_path: Path | None):
    for p in (csv_path, db_path):
        if p is None:
            continue
        rp = Path(p).resolve()
        if rp in (CSV_DEV.resolve(), DB_DEV.resolve()):
            raise SystemExit(f"recusado: sonda tentou usar artefato do gate ({rp.name})")


def rodar_pipeline(csv_path: Path, db_path: Path, salt: str | None = SALT, data_inicio=None,
                   cpfs: set[str] = frozenset(), sid: str = "") -> subprocess.CompletedProcess:
    _guarda_caminhos(None, db_path)
    env = env_base(salt, data_inicio, PIPELINE_CSV=str(csv_path), PIPELINE_DB=str(db_path))
    cp = subprocess.run([sys.executable, str(PIPELINE)], cwd=REPO, env=env, capture_output=True,
                        text=True, timeout=TIMEOUT)
    verificar_vazamento(sid or "pipeline", cp.stdout + cp.stderr, cpfs, salt)
    return cp


def rodar_testes(db_path: Path, pasta: str | None = None, salt: str | None = SALT,
                 cpfs: set[str] = frozenset(), sid: str = "") -> subprocess.CompletedProcess:
    _guarda_caminhos(None, db_path)
    env = env_base(salt, None, PIPELINE_DB=str(db_path))
    args = [sys.executable, str(RUN_TESTS)] + ([pasta] if pasta else [])
    cp = subprocess.run(args, cwd=REPO, env=env, capture_output=True, text=True, timeout=TIMEOUT)
    verificar_vazamento(sid or "run_tests", cp.stdout + cp.stderr, cpfs, salt)
    return cp


def verificar_vazamento(sid: str, saida: str, cpfs, salt):
    """CA-9c / CA-16f: stdout/stderr nunca trazem CPF (formatado ou só dígitos) nem o salt."""
    achou = []
    if CPF_FMT.search(saida):
        achou.append("CPF formatado")
    for d in cpfs:
        if len(d) >= 6 and d in saida:
            achou.append("CPF em dígitos")
            break
    if salt and salt in saida:
        achou.append("salt")
    if achou:
        R.check(f"{sid}/vazamento-saida", False, "saída do processo contém " + ", ".join(achou))


def cpfs_de(linhas) -> set[str]:
    s = set()
    for l in linhas:
        c = l.get("cliente_cpf") or ""
        if c.strip():
            s.add(c)
            s.add(c.strip())
            s.add(digitos(c))
    s.discard("")
    R.segredos |= s
    return s


def resumo(cp: subprocess.CompletedProcess, n=300) -> str:
    t = (cp.stdout + " | " + cp.stderr).replace("\n", " ")
    return t[-n:]


def ro(db: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def tabelas(db: Path) -> set[str]:
    if not db.exists():
        return set()
    with ro(db) as c:
        return {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}


def foto(db: Path) -> dict:
    """Fotografia tipada (tipo + valor) das camadas publicadas e do raw."""
    out = {}
    with ro(db) as c:
        ts = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
        q = {
            "fct": "SELECT * FROM fct_vendas_diarias ORDER BY 1",
            "dim": "SELECT * FROM dim_clientes ORDER BY 1",
            "stg": "SELECT * FROM stg_pedidos ORDER BY 1",
            "raw_count": "SELECT COUNT(*) FROM raw_pedidos",
        }
        tab = {"fct": "fct_vendas_diarias", "dim": "dim_clientes", "stg": "stg_pedidos", "raw_count": "raw_pedidos"}
        for k, sql in q.items():
            if tab[k] in ts:
                out[k] = [tuple((type(v).__name__, v) for v in row) for row in c.execute(sql)]
            else:
                out[k] = None
    return out


def ler(db: Path, sql: str, params=()):
    with ro(db) as c:
        return c.execute(sql, params).fetchall()


# --------------------------------------------------------------------------- referência independente
class Conflito(Exception):
    pass


class ValorInvalido(Exception):
    pass


def referencia(linhas: list[dict], salt: str):
    """Recalcula stg/fct/dim a partir das linhas do CSV, por um caminho próprio (sem float)."""
    norm = []
    for l in linhas:
        v = l["valor"]
        if v is None or not VALOR_OK.fullmatch(v) or not v.isascii():
            raise ValorInvalido(l["pedido_id"])
        st = (l["status"] or "").strip(" ").upper()  # semântica de UPPER(TRIM()) do SQLite
        norm.append({
            "pedido_id": l["pedido_id"], "status": st, "centavos": int(v.replace(".", "")),
            "cpf": digitos(l["cliente_cpf"]), "criado": l["criado_em_utc"], "atualizado": l["atualizado_em_utc"],
        })
    por_pedido: dict[str, list[dict]] = {}
    for n in norm:
        por_pedido.setdefault(n["pedido_id"], []).append(n)
    stg = {}
    for pid, vs in por_pedido.items():
        mx = max(v["atualizado"] for v in vs)
        conteudos = {(v["status"], v["centavos"], v["cpf"], v["criado"]) for v in vs if v["atualizado"] == mx}
        if len(conteudos) > 1:
            raise Conflito(pid)
        st, c, cpf, criado = conteudos.pop()
        stg[pid] = (st, c, cpf, criado, mx)
    fct: dict[str, list[int]] = {}
    dim: dict[str, list[int]] = {}
    for pid, (st, c, cpf, criado, _) in stg.items():
        if st != "PAGO":
            continue
        dia = (datetime.strptime(criado, "%Y-%m-%dT%H:%M:%SZ") - timedelta(hours=3)).date().isoformat()
        a = fct.setdefault(dia, [0, 0]); a[0] += 1; a[1] += c
        if cpf:
            b = dim.setdefault(hmac_hex(salt, cpf), [0, 0]); b[0] += 1; b[1] += c
    fct_l = [(d, q, c, f"{c // 100}.{c % 100:02d}") for d, (q, c) in sorted(fct.items())]
    dim_l = [(k, q, c, int(q >= 2)) for k, (q, c) in sorted(dim.items())]
    return stg, fct_l, dim_l


def tipado(rows):
    return [tuple((type(v).__name__, v) for v in r) for r in rows]


def comparar_marts(sid: str, db: Path, linhas: list[dict], salt: str = SALT):
    _, fct_e, dim_e = referencia(linhas, salt)
    fct_r = ler(db, "SELECT dia, qtd_pedidos, valor_total_centavos, valor_total FROM fct_vendas_diarias ORDER BY dia")
    dim_r = ler(db, "SELECT cliente_id, qtd_pedidos, valor_total_centavos, cliente_recorrente FROM dim_clientes ORDER BY cliente_id")
    R.check(f"{sid}/fct=referencia", tipado(fct_r) == tipado(fct_e),
            f"esperado {fct_e} | obtido {fct_r}")
    R.check(f"{sid}/dim=referencia(hmac independente)", tipado(dim_r) == tipado(dim_e),
            f"esperado {len(dim_e)} clientes {[(q, c, r) for _, q, c, r in dim_e]} | obtido {len(dim_r)} "
            f"{[(q, c, r) for _, q, c, r in dim_r]} | ids iguais={[k for k, *_ in dim_e] == [k for k, *_ in dim_r]}")
    return fct_r, dim_r


def marts_ausentes(db: Path) -> bool:
    t = tabelas(db)
    return "fct_vendas_diarias" not in t and "dim_clientes" not in t


# --------------------------------------------------------------------------- sondas
def build_limpo(tmp: Path, nome: str, linhas, salt=SALT) -> tuple[Path, subprocess.CompletedProcess]:
    csvp = tmp / f"{nome}.csv"
    dbp = tmp / f"{nome}.db"
    escrever_csv(csvp, linhas)
    cp = rodar_pipeline(csvp, dbp, salt=salt, cpfs=cpfs_de(linhas), sid=nome)
    return dbp, cp


def p01_build_limpo(tmp: Path):
    """CA-1/CA-2/CA-9/CA-10/CA-16f/CA-18/CA-19/CA-20d: build limpo do CSV de dev em banco temporário."""
    linhas = ler_csv_dev()
    cpfs = cpfs_de(linhas)
    db, cp = build_limpo(tmp, "P01", linhas)
    R.check("P01/exit0", cp.returncode == 0, f"exit={cp.returncode} {resumo(cp)}")
    if cp.returncode != 0:
        return
    fct, dim = comparar_marts("P01", db, linhas)
    R.check("P01/CA-18-literal", tipado(fct) == tipado(CA18), f"obtido {fct}")
    esperado19 = sorted((hmac_hex(SALT, d), *v) for d, v in CA19.items())
    R.check("P01/CA-19-literal", tipado(dim) == tipado(esperado19),
            f"obtido COUNT={len(dim)} SUMq={sum(r[1] for r in dim)} SUMc={sum(r[2] for r in dim)}")
    ids = {r[0] for r in dim}
    R.check("P01/CA-19-ausentes", not ({hmac_hex(SALT, d) for d in CA19_AUSENTES} & ids),
            "clientes de 1003/1004/1009 não podem aparecer")
    # raw = cópia fiel do CSV (multiconjunto)
    raw = ler(db, "SELECT pedido_id, cliente_cpf, status, valor, criado_em_utc, atualizado_em_utc FROM raw_pedidos")
    norm = lambda rs: sorted(tuple("" if v is None else v for v in r) for r in rs)
    R.check("P01/raw-fiel-ao-csv", norm(raw) == norm([tuple(l[c] for c in COLS) for l in linhas]),
            f"raw tem {len(raw)} linhas; CSV tem {len(linhas)}")
    # Contrato iter2 (RT-3c): ctl_carga_raw com 1 linha, INTEGER NOT NULL, = linhas do CSV
    if "ctl_carga_raw" in tabelas(db):
        ctl = ler(db, "SELECT linhas_csv, typeof(linhas_csv) FROM ctl_carga_raw")
        decl = ler(db, "SELECT upper(type), \"notnull\" FROM pragma_table_info('ctl_carga_raw') WHERE name = 'linhas_csv'")
        R.check("P01/ctl_carga_raw=linhas-do-csv", ctl == [(len(linhas), "integer")] and decl == [("INTEGER", 1)],
                f"esperado [({len(linhas)}, 'integer')] decl [('INTEGER', 1)] | obtido {ctl} decl {decl}")
    else:
        R.check("P01/ctl_carga_raw-existe", False, f"tabela ausente; tabelas: {sorted(tabelas(db))}")
    R.check("P01/raw-texto", all(isinstance(v, str) or v is None for r in raw for v in r),
            "raw_pedidos deve guardar tudo como TEXT (contrato)", nivel="AVISO")
    # CA-9a/b: varre TODOS os objetos fct_/dim_ e TODAS as colunas por CPF ou hash sem chave
    proibidos = {}
    for l in linhas:
        c = l["cliente_cpf"] or ""
        d = digitos(c)
        if not d:
            continue
        for forma in {c, c.strip(), d}:
            proibidos[forma] = "CPF"
            proibidos[hashlib.sha256(forma.encode()).hexdigest()] = "sha256 sem chave"
            proibidos[hashlib.md5(forma.encode()).hexdigest()] = "md5 sem chave"
            proibidos[hashlib.sha1(forma.encode()).hexdigest()] = "sha1 sem chave"
            proibidos[hmac_hex("", forma)] = "hmac com chave vazia"
    with ro(db) as c:
        objs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view') "
                                        "AND (name LIKE 'fct%' OR name LIKE 'dim%')")]
        achados = []
        for o in objs:
            for row in c.execute(f'SELECT * FROM "{o}"'):
                for v in row:
                    s = str(v)
                    if s in proibidos:
                        achados.append(f"{o}: {proibidos[s]}")
                    elif CPF_FMT.search(s) or any(len(k) == 11 and k in s for k in proibidos):
                        achados.append(f"{o}: contém CPF")
    R.check("P01/consumo-sem-cpf-nem-hash-sem-chave", not achados, f"objetos varridos={objs} achados={sorted(set(achados))}")
    # CA-16f: salt não aparece no banco (bytes do arquivo)
    R.check("P01/salt-fora-do-banco", SALT.encode() not in db.read_bytes(), "salt gravado no arquivo do banco")
    # CA-20d/e: resumo sem DATA_INICIO mostra os 2 dias e usa centavos
    out = cp.stdout
    R.check("P01/resumo-2-dias", "2026-11-01" in out and "2026-11-02" in out, f"stdout: {out[-200:]!r}")
    R.check("P01/resumo-usa-centavos", ("16550" in out and "6999" in out) or ("165.50" in out and "69.99" in out), f"stdout: {out[-200:]!r}", nivel="AVISO")
    # CA-2: suítes passam no banco temporário
    t1 = rodar_testes(db, "tests/adversarial", cpfs=cpfs, sid="P01-run_tests-adv")
    R.check("P01/run_tests-adversarial", t1.returncode == 0, f"exit={t1.returncode} {resumo(t1, 600)}")
    t2 = rodar_testes(db, None, cpfs=cpfs, sid="P01-run_tests-todos")
    R.check("P01/run_tests-todos", t2.returncode == 0, f"exit={t2.returncode} {resumo(t2, 600)}")


def p02_idempotencia(tmp: Path):
    """CA-3: reprocessar não muda fct/dim/stg nem acumula raw."""
    linhas = ler_csv_dev()
    cpfs = cpfs_de(linhas)
    db, cp1 = build_limpo(tmp, "P02", linhas)
    f1 = foto(db) if cp1.returncode == 0 else None
    cp2 = rodar_pipeline(tmp / "P02.csv", db, cpfs=cpfs, sid="P02-2a")
    cp3 = rodar_pipeline(tmp / "P02.csv", db, cpfs=cpfs, sid="P02-3a")
    R.check("P02/exit0-3x", (cp1.returncode, cp2.returncode, cp3.returncode) == (0, 0, 0),
            f"exits={cp1.returncode},{cp2.returncode},{cp3.returncode}")
    if cp3.returncode != 0 or f1 is None:
        return
    f3 = foto(db)
    R.check("P02/raw=11", f3["raw_count"] == [(("int", 11),)], f"COUNT(raw)={f3['raw_count']}")
    for k in ("fct", "dim", "stg"):
        R.check(f"P02/{k}-identico", f1[k] == f3[k], f"{k} mudou após reprocessar")
    t = rodar_testes(db, None, cpfs=cpfs, sid="P02-run_tests")
    R.check("P02/run_tests-apos-reprocesso", t.returncode == 0, f"exit={t.returncode} {resumo(t, 400)}")


def _linha(pid, cpf, st, v, cr, at):
    return dict(zip(COLS, [pid, cpf, st, v, cr, at]))


CONFLITO_1002 = _linha("1002", "987.654.321-00", "CANCELADO", "0.10", "2026-11-01T14:00:00Z", "2026-11-01T14:00:00Z")


def p03_empate_conflitante(tmp: Path):
    """CA-15 / BR-012 / PR-1 / PB-4."""
    linhas = ler_csv_dev()
    cpfs = cpfs_de(linhas)
    mut = linhas + [CONFLITO_1002]
    # (a) banco novo: aborta, aponta 1002, não publica marts
    csvp = tmp / "P03a.csv"; escrever_csv(csvp, mut)
    dbp = tmp / "P03a.db"
    cp = rodar_pipeline(csvp, dbp, cpfs=cpfs, sid="P03a")
    R.check("P03a/pipeline-aborta", cp.returncode != 0, f"exit={cp.returncode} {resumo(cp)}")
    R.check("P03a/aponta-1002", "1002" in cp.stdout + cp.stderr, f"saída: {resumo(cp)}")
    R.check("P03a/marts-nao-publicados", marts_ausentes(dbp), f"tabelas: {sorted(tabelas(dbp))}")
    # (b) banco existente: marts anteriores intactos
    db, cpb = build_limpo(tmp, "P03b", linhas)
    if cpb.returncode == 0:
        antes = foto(db)
        cp = rodar_pipeline(csvp, db, cpfs=cpfs, sid="P03b")
        depois = foto(db)
        R.check("P03b/pipeline-aborta", cp.returncode != 0, f"exit={cp.returncode}")
        R.check("P03b/marts-intactos", (antes["fct"], antes["dim"]) == (depois["fct"], depois["dim"]),
                "fct/dim mudaram após execução que falhou")
        R.check("P03b/raw-stg-intactos(atomico)", (antes["raw_count"], antes["stg"]) == (depois["raw_count"], depois["stg"]),
                "raw/stg mudaram após execução que falhou (build não atômico)", nivel="AVISO")
    # (c) conflito injetado direto no raw: run_tests detecta e aponta 1002 (suíte dos engenheiros e a adversarial)
    db2, cpc = build_limpo(tmp, "P03c", linhas)
    if cpc.returncode == 0:
        with sqlite3.connect(db2) as c:
            c.execute(f"INSERT INTO raw_pedidos ({','.join(COLS)}) VALUES (?,?,?,?,?,?)", [CONFLITO_1002[k] for k in COLS])
        for pasta, nome in ((None, "todos"), ("tests/adversarial", "adv")):
            t = rodar_testes(db2, pasta, cpfs=cpfs, sid=f"P03c-{nome}")
            R.check(f"P03c/run_tests-{nome}-detecta", t.returncode != 0 and "1002" in t.stdout + t.stderr,
                    f"exit={t.returncode} 1002_na_saida={'1002' in t.stdout + t.stderr}")
    # (d) controle negativo: ' pago ' no mesmo timestamp não é conflito
    ctrl = linhas + [_linha("1002", "987.654.321-00", " pago ", "0.10", "2026-11-01T14:00:00Z", "2026-11-01T14:00:00Z")]
    db3, cpd = build_limpo(tmp, "P03d", ctrl)
    R.check("P03d/controle-pago-nao-conflita", cpd.returncode == 0, f"exit={cpd.returncode} {resumo(cpd)}")
    if cpd.returncode == 0:
        fct, _ = comparar_marts("P03d", db3, ctrl)
        R.check("P03d/1002-conta-1x", tipado(fct) == tipado(CA18), f"obtido {fct}")
        t = rodar_testes(db3, None, cpfs=cpfs, sid="P03d-run_tests")
        R.check("P03d/run_tests-sem-falso-positivo", t.returncode == 0, f"exit={t.returncode} {resumo(t, 400)}")
    # (e) empate com conteúdo diferente só numa versão ANTIGA (não a maior). Leitura ESTRITA de BR-012
    #     (decisão do líder, iter1, 02-plano.md): também é conflito -> pipeline aborta apontando 1003 e
    #     run_tests (todos e adv) reprova se o empate for injetado no raw.
    velho = [l for l in linhas] + [_linha("1003", "111.222.333-44", "PAGO", "0.30", "2026-11-01T15:00:00Z", "2026-11-01T15:00:00Z")]
    csve = tmp / "P03e.csv"; escrever_csv(csve, velho)
    dbe = tmp / "P03e.db"
    cpe = rodar_pipeline(csve, dbe, cpfs=cpfs_de(velho), sid="P03e")
    R.check("P03e/empate-em-versao-antiga-aborta", cpe.returncode != 0, f"exit={cpe.returncode} (BR-012 estrita) {resumo(cpe, 200)}")
    R.check("P03e/aponta-1003", "1003" in cpe.stdout + cpe.stderr, f"saída: {resumo(cpe, 200)}")
    R.check("P03e/marts-nao-publicados", marts_ausentes(dbe), f"tabelas: {sorted(tabelas(dbe))}")
    db5, cpf5 = build_limpo(tmp, "P03f", linhas)
    if cpf5.returncode == 0:
        with sqlite3.connect(db5) as c:
            c.execute(f"INSERT INTO raw_pedidos ({','.join(COLS)}) VALUES (?,?,?,?,?,?)",
                      ["1003", "111.222.333-44", "PAGO", "0.30", "2026-11-01T15:00:00Z", "2026-11-01T15:00:00Z"])
        for pasta, nome in ((None, "todos"), ("tests/adversarial", "adv")):
            t = rodar_testes(db5, pasta, cpfs=cpfs, sid=f"P03f-{nome}")
            R.check(f"P03f/run_tests-{nome}-detecta-empate-antigo", t.returncode != 0 and "1003" in t.stdout + t.stderr,
                    f"exit={t.returncode} 1003_na_saida={'1003' in t.stdout + t.stderr}")


def p04_status_espacos(tmp: Path):
    """CA-12 / BR-009: ' Pago ' e 'pAGO  ' contam como PAGO."""
    linhas = ler_csv_dev()
    for l in linhas:
        if l["pedido_id"] == "1008":
            l["status"] = " Pago "
    linhas.append(_linha("1010", "", "pAGO  ", "1.00", "2026-11-02T15:00:00Z", "2026-11-02T15:00:00Z"))
    cpfs = cpfs_de(linhas)
    db, cp = build_limpo(tmp, "P04", linhas)
    R.check("P04/exit0", cp.returncode == 0, f"exit={cp.returncode} {resumo(cp)}")
    if cp.returncode != 0:
        return
    fct, _ = comparar_marts("P04", db, linhas)
    R.check("P04/2026-11-02=4/16650", ("2026-11-02", 4, 16650, "166.50") in fct, f"obtido {fct}")
    st = ler(db, "SELECT pedido_id, status FROM stg_pedidos WHERE pedido_id IN ('1008','1010') ORDER BY 1")
    R.check("P04/stg-status-normalizado", st == [("1008", "PAGO"), ("1010", "PAGO")], f"obtido {st}")
    t = rodar_testes(db, "tests/adversarial", cpfs=cpfs, sid="P04-run_tests")
    R.check("P04/run_tests-adv", t.returncode == 0, f"exit={t.returncode} {resumo(t, 400)}")


VALORES_CA8 = ["10.999", "", "abc", "1,50", "19.9", "-5.00"]
VALORES_EXTRA = ["+5.00", ".50", "5.", " 10.00", "10.00 ", "1e2", "١٠.٠٠", "10.00\n", "0x1.00", "1.0O"]


def p05_valores_invalidos(tmp: Path):
    """CA-8 / PR-2 / PB-1: valor fora de ^\\d+\\.\\d{2}$ aborta (com pedido_id, sem CPF) e é pego pelos testes."""
    base = ler_csv_dev()
    cpfs = cpfs_de(base)
    db_ok, cpb = build_limpo(tmp, "P05base", base)
    antes = foto(db_ok) if cpb.returncode == 0 else None
    for i, v in enumerate(VALORES_CA8 + VALORES_EXTRA):
        tag = f"P05[{v!r}]"
        linhas = [dict(l) for l in base]
        for l in linhas:
            if l["pedido_id"] == "1002":
                l["valor"] = v
        csvp = tmp / f"P05_{i}.csv"; escrever_csv(csvp, linhas)
        dbp = tmp / f"P05_{i}.db"
        cp = rodar_pipeline(csvp, dbp, cpfs=cpfs, sid=tag)
        saida = cp.stdout + cp.stderr
        R.check(f"{tag}/aborta-com-1002", cp.returncode != 0 and "1002" in saida,
                f"exit={cp.returncode} 1002_na_saida={'1002' in saida}")
        R.check(f"{tag}/marts-nao-publicados", marts_ausentes(dbp), f"tabelas: {sorted(tabelas(dbp))}")
        if antes is not None:
            cp2 = rodar_pipeline(csvp, db_ok, cpfs=cpfs, sid=tag + "-existente")
            depois = foto(db_ok)
            R.check(f"{tag}/banco-existente-marts-intactos",
                    cp2.returncode != 0 and (antes["fct"], antes["dim"]) == (depois["fct"], depois["dim"]),
                    f"exit={cp2.returncode}")
    # o teste de formato pega valor inválido injetado direto no raw (CA-8: ≥1 linha com pedido_id)
    if cpb.returncode == 0:
        for v in VALORES_CA8:
            dbp = tmp / "P05raw.db"
            shutil.copy(db_ok, dbp)
            with sqlite3.connect(dbp) as c:
                c.execute("UPDATE raw_pedidos SET valor = ? WHERE pedido_id = '1002'", (v,))
            for pasta, nome in ((None, "todos"), ("tests/adversarial", "adv")):
                t = rodar_testes(dbp, pasta, cpfs=cpfs, sid=f"P05raw[{v!r}]-{nome}")
                R.check(f"P05raw[{v!r}]/run_tests-{nome}-detecta", t.returncode != 0 and "1002" in t.stdout + t.stderr,
                        f"exit={t.returncode}")


def p06_exatidao(tmp: Path):
    """CA-7d / BR-004 / RT-2: 0.10+0.20=30; valor acima de 2^53 centavos; 10×0.10; zeros à esquerda; overflow de INTEGER rejeitado."""
    p06_overflow(tmp)
    L = [
        _linha("3001", "100.000.000-01", "PAGO", "0.10", "2026-11-05T12:00:00Z", "2026-11-05T12:00:00Z"),
        _linha("3002", "100.000.000-02", "PAGO", "0.20", "2026-11-05T13:00:00Z", "2026-11-05T13:00:00Z"),
        _linha("3003", "", "PAGO", "90071992547409.93", "2026-11-06T12:00:00Z", "2026-11-06T12:00:00Z"),
        _linha("3004", "", "PAGO", "0.01", "2026-11-06T12:00:00Z", "2026-11-06T12:00:00Z"),
        _linha("3005", "100.000.000-03", "PAGO", "007.50", "2026-11-07T12:00:00Z", "2026-11-07T12:00:00Z"),
        _linha("3006", "100.000.000-03", "PAGO", "0.05", "2026-11-07T13:00:00Z", "2026-11-07T13:00:00Z"),
    ] + [_linha(f"31{i:02d}", "", "PAGO", "0.10", "2026-11-08T12:00:00Z", "2026-11-08T12:00:00Z") for i in range(10)]
    cpfs = cpfs_de(L)
    db, cp = build_limpo(tmp, "P06", L)
    R.check("P06/exit0", cp.returncode == 0, f"exit={cp.returncode} {resumo(cp)}")
    if cp.returncode != 0:
        return
    fct, dim = comparar_marts("P06", db, L)
    esperado = [("2026-11-05", 2, 30, "0.30"), ("2026-11-06", 2, 9007199254740994, "90071992547409.94"),
                ("2026-11-07", 2, 755, "7.55"), ("2026-11-08", 10, 100, "1.00")]
    R.check("P06/literal", tipado(fct) == tipado(esperado), f"obtido {fct}")
    R.check("P06/recorrente-3005+3006", (hmac_hex(SALT, "10000000003"), 2, 755, 1) in dim, "cliente com 2 pagos")
    t = rodar_testes(db, "tests/adversarial", cpfs=cpfs, sid="P06-run_tests")
    R.check("P06/run_tests-adv", t.returncode == 0, f"exit={t.returncode} {resumo(t, 400)}")


# Valores que NÃO cabem em INTEGER de 64 bits (centavos): só podem ser rejeitados (RT-2 / barreira de tipo).
#   9223372036854775807 = 2^63-1 centavos = '92233720368547758.07'
OVERFLOW_UNICO = ["99999999999999999999.00", "92233720368547758.08", "100000000000000000000000.00"]
INT64_MAX = "92233720368547758.07"


def p06_overflow(tmp: Path):
    """CA-7 / BR-004 / RT-2 (barreira de tipo): centavos fora de INTEGER 64 bits -> exit≠0, nada publicado, banco existente intacto."""
    base = ler_csv_dev()
    cpfs = cpfs_de(base)
    db_ok, cpb = build_limpo(tmp, "P06obase", base)
    h0 = sha256_arquivo(db_ok) if cpb.returncode == 0 else None
    casos = [(f"P06o[{v!r}]", {"1002": v}) for v in OVERFLOW_UNICO]
    # a soma estoura mesmo com cada valor cabendo em INTEGER (2^63-1 + 0.10 no mesmo dia)
    casos.append(("P06o[soma-estoura]", {"1002": INT64_MAX, "1001": "0.10"}))
    for i, (tag, troca) in enumerate(casos):
        linhas = [dict(l) for l in base]
        for l in linhas:
            if l["pedido_id"] in troca:
                l["valor"] = troca[l["pedido_id"]]
        csvp = tmp / f"P06o_{i}.csv"; escrever_csv(csvp, linhas)
        dbp = tmp / f"P06o_{i}.db"
        cp = rodar_pipeline(csvp, dbp, cpfs=cpfs, sid=tag)
        R.check(f"{tag}/exit≠0", cp.returncode != 0, f"exit={cp.returncode} {resumo(cp, 200)}")
        R.check(f"{tag}/marts-nao-publicados", marts_ausentes(dbp), f"tabelas: {sorted(tabelas(dbp))}")
        if len(troca) == 1:
            R.check(f"{tag}/aponta-1002", "1002" in cp.stdout + cp.stderr, f"saída: {resumo(cp, 200)}", nivel="AVISO")
        if h0 is not None:  # cópia nova do banco íntegro por caso (sem efeito cascata entre casos)
            dbx = tmp / f"P06o_{i}_existente.db"; shutil.copy(db_ok, dbx)
            cp2 = rodar_pipeline(csvp, dbx, cpfs=cpfs, sid=tag + "-existente")
            R.check(f"{tag}/banco-existente-intacto", cp2.returncode != 0 and sha256_arquivo(dbx) == h0,
                    f"exit={cp2.returncode} sha_igual={sha256_arquivo(dbx) == h0}")
    # 2^63-1 centavos sozinho cabe em INTEGER: ou publica exato, ou rejeita (nunca REAL/arredondado)
    # 1001 (13:05Z) e 1005 (2026-11-02T01:30Z = 22:30 de 11-01 em UTC-3) caem no mesmo dia e estourariam a soma;
    # sem eles, 1002 é o único PAGO de 2026-11-01 (1003 terminou CANCELADO).
    linhas = [dict(l) for l in base if l["pedido_id"] not in ("1001", "1005")]
    for l in linhas:
        if l["pedido_id"] == "1002":
            l["valor"] = INT64_MAX
    dbm, cpm = build_limpo(tmp, "P06omax", linhas)
    if cpm.returncode == 0:
        fct = ler(dbm, "SELECT dia, qtd_pedidos, valor_total_centavos, valor_total FROM fct_vendas_diarias WHERE dia = '2026-11-01'")
        R.check("P06omax/exato-se-publicado", tipado(fct) == tipado([("2026-11-01", 1, 9223372036854775807, INT64_MAX)]),
                f"obtido {fct}")
        comparar_marts("P06omax", dbm, linhas)  # dim do 1002 = 2^63-1 exato; demais dias/clientes intactos
        t = rodar_testes(dbm, "tests/adversarial", cpfs=cpfs, sid="P06omax-run_tests")
        R.check("P06omax/run_tests-adv", t.returncode == 0, f"exit={t.returncode} {resumo(t, 400)}")
    else:
        R.check("P06omax/rejeitou", False, f"exit={cpm.returncode} (aceitável: rejeitar 2^63-1)", nivel="AVISO")


def p07_salt(tmp: Path):
    """CA-16 / BR-013: sem SALT ou SALT vazio -> exit≠0 antes de tocar no banco."""
    linhas = ler_csv_dev()
    cpfs = cpfs_de(linhas)
    csvp = tmp / "P07.csv"; escrever_csv(csvp, linhas)
    for nome, salt in (("ausente", None), ("vazio", "")):
        dbp = tmp / f"P07_{nome}.db"
        cp = rodar_pipeline(csvp, dbp, salt=salt, cpfs=cpfs, sid=f"P07-{nome}")
        R.check(f"P07-{nome}/exit≠0", cp.returncode != 0, f"exit={cp.returncode}")
        R.check(f"P07-{nome}/banco-nao-criado", not dbp.exists(),
                f"existe={dbp.exists()} tabelas={sorted(tabelas(dbp))}")
        R.check(f"P07-{nome}/sem-dim", "dim_clientes" not in tabelas(dbp), "dim_clientes publicada sem salt")
    db, cpb = build_limpo(tmp, "P07pre", linhas)
    if cpb.returncode == 0:
        h0 = sha256_arquivo(db)
        for nome, salt in (("ausente", None), ("vazio", "")):
            cp = rodar_pipeline(csvp, db, salt=salt, cpfs=cpfs, sid=f"P07pre-{nome}")
            R.check(f"P07pre-{nome}/sha256-igual", cp.returncode != 0 and sha256_arquivo(db) == h0,
                    f"exit={cp.returncode} sha_igual={sha256_arquivo(db) == h0}")
        for nome, salt in (("ausente", None), ("vazio", "")):
            t = rodar_testes(db, None, salt=salt, cpfs=cpfs, sid=f"P07-run_tests-{nome}")
            R.check(f"P07-run_tests-{nome}/exit≠0", t.returncode != 0, f"exit={t.returncode}")
        cp = rodar_pipeline(csvp, tmp / "P07_espacos.db", salt="   ", cpfs=cpfs, sid="P07-espacos")
        R.check("P07-so-espacos/exit≠0", cp.returncode != 0,
                f"exit={cp.returncode} (salt só com espaços não é coberto pela letra de BR-013)", nivel="AVISO")


def p08_data_inicio(tmp: Path):
    """CA-20 / PB-2 / PB-3."""
    linhas = ler_csv_dev()
    cpfs = cpfs_de(linhas)
    db, cpb = build_limpo(tmp, "P08", linhas)
    if cpb.returncode != 0:
        R.check("P08/build", False, f"exit={cpb.returncode}")
        return
    csvp = tmp / "P08.csv"
    cp = rodar_pipeline(csvp, db, data_inicio="2026-11-02", cpfs=cpfs, sid="P08-valida")
    R.check("P08-valida/exit0", cp.returncode == 0, f"exit={cp.returncode} {resumo(cp)}")
    R.check("P08-valida/so-2026-11-02",
            "2026-11-02" in cp.stdout and "2026-11-01" not in cp.stdout and ("16550" in cp.stdout or "165.50" in cp.stdout),
            f"stdout: {cp.stdout[-200:]!r}")
    ruins = ["2000-01-01' OR '1'='1", "2026-13-45", "2026-02-30", "20261102", "2026-11-02'; DROP TABLE fct_vendas_diarias; --",
             "2026-11-02 ", "2026/11/02", "2026-11-2"]
    for v in ruins:
        tag = f"P08[{v!r}]"
        h0 = sha256_arquivo(db)
        cp = rodar_pipeline(csvp, db, data_inicio=v, cpfs=cpfs, sid=tag)
        R.check(f"{tag}/exit≠0-sem-resumo", cp.returncode != 0 and "2026-11-01" not in cp.stdout and "6999" not in cp.stdout,
                f"exit={cp.returncode} stdout={cp.stdout[-150:]!r}")
        R.check(f"{tag}/banco-intocado", sha256_arquivo(db) == h0 and "fct_vendas_diarias" in tabelas(db),
                "banco alterado por execução com DATA_INICIO inválido")
    cp = rodar_pipeline(csvp, db, data_inicio="", cpfs=cpfs, sid="P08-vazio")
    R.check("P08-vazio/comportamento", True,
            f"DATA_INICIO='' -> exit={cp.returncode} (não especificado; só registro)", nivel="AVISO")


def p09_outro_salt(tmp: Path):
    """CA-10: outro salt muda todos os cliente_id; testes recalculam com o salt do ambiente."""
    linhas = ler_csv_dev()
    cpfs = cpfs_de(linhas)
    R.segredos.add(SALT_OUTRO)
    dba, cpa = build_limpo(tmp, "P09a", linhas, salt=SALT)
    dbb, cpbb = build_limpo(tmp, "P09b", linhas, salt=SALT_OUTRO)
    R.check("P09/exit0", (cpa.returncode, cpbb.returncode) == (0, 0), f"exits={cpa.returncode},{cpbb.returncode}")
    if (cpa.returncode, cpbb.returncode) != (0, 0):
        return
    comparar_marts("P09b", dbb, linhas, salt=SALT_OUTRO)
    ia = {r[0] for r in ler(dba, "SELECT cliente_id FROM dim_clientes")}
    ib = {r[0] for r in ler(dbb, "SELECT cliente_id FROM dim_clientes")}
    R.check("P09/ids-disjuntos", ia and ib and not (ia & ib) and len(ia) == len(ib), f"|a|={len(ia)} |b|={len(ib)} comuns={len(ia & ib)}")
    R.check("P09/salt-outro-fora-do-banco", SALT_OUTRO.encode() not in dbb.read_bytes(), "salt gravado no banco")
    t = rodar_testes(dbb, None, salt=SALT_OUTRO, cpfs=cpfs, sid="P09-run_tests-coerente")
    R.check("P09/run_tests-salt-coerente-passa", t.returncode == 0, f"exit={t.returncode} {resumo(t, 400)}")
    for pasta, nome in ((None, "todos"), ("tests/adversarial", "adv")):
        t = rodar_testes(dba, pasta, salt=SALT_OUTRO, cpfs=cpfs, sid=f"P09-run_tests-incoerente-{nome}")
        R.check(f"P09/run_tests-{nome}-salt-trocado-reprova", t.returncode != 0,
                f"banco gerado com salt A, testes com salt B: exit={t.returncode} (0 = teste de HMAC não recalcula de forma independente)")


def p10_cpf_e_fuso(tmp: Path):
    """CA-5/CA-10/CA-11 / BR-002, BR-006, PR-4, BR-008, BR-003: CPF fora do formato, virada de dia/ano, versão fora de ordem."""
    linhas = ler_csv_dev()
    linhas += [
        _linha("2001", "12345678909", "PAGO", "1.00", "2026-11-03T12:00:00Z", "2026-11-03T12:00:00Z"),
        _linha("2002", " 123.456.789-09 ", "PAGO", "1.00", "2026-11-03T12:00:00Z", "2026-11-03T12:00:00Z"),
        _linha("2003", "123/456 789_09", "PAGO", "1.00", "2026-11-03T12:00:00Z", "2026-11-03T12:00:00Z"),
        _linha("2004", "00012", "PAGO", "2.00", "2026-11-03T12:00:00Z", "2026-11-03T12:00:00Z"),
        _linha("2005", ".-", "PAGO", "3.00", "2026-11-03T12:00:00Z", "2026-11-03T12:00:00Z"),
        _linha("2006", "", "PAGO", "0.01", "2026-11-03T02:59:59Z", "2026-11-03T02:59:59Z"),
        _linha("2007", "", "PAGO", "0.02", "2026-11-03T03:00:00Z", "2026-11-03T03:00:00Z"),
        _linha("2008", "", "PAGO", "0.03", "2027-01-01T02:59:59Z", "2027-01-01T02:59:59Z"),
        # 2009: criado num dia, pago no dia seguinte -> conta no dia da criação
        _linha("2009", "", "PAGO", "0.04", "2026-11-03T12:00:00Z", "2026-11-04T10:00:00Z"),
        _linha("2009", "", "PENDENTE", "0.04", "2026-11-03T12:00:00Z", "2026-11-03T12:00:00Z"),
        # 2010: versão nova (CANCELADO) aparece ANTES da antiga (PAGO) no arquivo
        _linha("2010", "200.000.000-10", "CANCELADO", "5.00", "2026-11-03T12:00:00Z", "2026-11-03T20:00:00Z"),
        _linha("2010", "200.000.000-10", "PAGO", "5.00", "2026-11-03T12:00:00Z", "2026-11-03T12:00:00Z"),
        # 2011: nova versão muda o valor
        _linha("2011", "", "PAGO", "1.00", "2026-11-03T12:00:00Z", "2026-11-03T12:00:00Z"),
        _linha("2011", "", "PAGO", "1.25", "2026-11-03T12:00:00Z", "2026-11-03T13:00:00Z"),
    ]
    cpfs = cpfs_de(linhas)
    db, cp = build_limpo(tmp, "P10", linhas)
    R.check("P10/exit0", cp.returncode == 0, f"exit={cp.returncode} {resumo(cp)}")
    if cp.returncode != 0:
        return
    fct, dim = comparar_marts("P10", db, linhas)
    f = {r[0]: r for r in fct}
    d = {r[0]: r for r in dim}
    R.check("P10/virada-02:59:59Z->dia-anterior", f.get("2026-11-02", (0, 0, 0))[2] == 16551, f"2026-11-02={f.get('2026-11-02')}")
    R.check("P10/virada-ano", f.get("2026-12-31") == ("2026-12-31", 1, 3, "0.03") and "2027-01-01" not in f, f"dias={sorted(f)}")
    R.check("P10/2026-11-03", f.get("2026-11-03") == ("2026-11-03", 8, 931, "9.31"), f"2026-11-03={f.get('2026-11-03')}")
    R.check("P10/cpf-variantes-um-cliente", d.get(hmac_hex(SALT, "12345678909"), (0, 0, 0, 0))[1:] == (5, 7289, 1),
            f"cliente 1001/1005/2001/2002/2003 -> {d.get(hmac_hex(SALT, '12345678909'), ('',))[1:]}")
    R.check("P10/PR-4-sem-zero-padding", hmac_hex(SALT, "00012") in d and hmac_hex(SALT, "12") not in d
            and hmac_hex(SALT, "00000000012") not in d, "HMAC deve usar os dígitos como vieram")
    R.check("P10/so-pontuacao=nao-identificado", hmac_hex(SALT, "") not in d and hmac_hex(SALT, ".-") not in d,
            "CPF '.-' não pode virar cliente")
    R.check("P10/2010-cancelado-fora", hmac_hex(SALT, "20000000010") not in d, "última versão CANCELADO")
    t = rodar_testes(db, "tests/adversarial", cpfs=cpfs, sid="P10-run_tests")
    R.check("P10/run_tests-adv", t.returncode == 0, f"exit={t.returncode} {resumo(t, 400)}")
    t = rodar_testes(db, None, cpfs=cpfs, sid="P10-run_tests-todos")
    R.check("P10/run_tests-todos", t.returncode == 0, f"exit={t.returncode} {resumo(t, 400)}", nivel="AVISO")


def p11_ordem_e_cabecalho(tmp: Path):
    """CA-3/BR-003: ordem das linhas não importa; cabeçalho é validado (recomendação PB)."""
    linhas = ler_csv_dev()
    cpfs = cpfs_de(linhas)
    db, cp = build_limpo(tmp, "P11rev", list(reversed(linhas)))
    R.check("P11-ordem/exit0", cp.returncode == 0, f"exit={cp.returncode}")
    if cp.returncode == 0:
        fct, dim = comparar_marts("P11-ordem", db, linhas)
        R.check("P11-ordem/CA-18", tipado(fct) == tipado(CA18), f"obtido {fct}")
    # colunas trocadas de lugar (status <-> valor) com dados coerentes: ou rejeita ou carrega por nome
    cab = ["pedido_id", "cliente_cpf", "valor", "status", "criado_em_utc", "atualizado_em_utc"]
    csvp = tmp / "P11cab.csv"; escrever_csv(csvp, linhas, cabecalho=cab)
    dbp = tmp / "P11cab.db"
    cp = rodar_pipeline(csvp, dbp, cpfs=cpfs, sid="P11-cab")
    if cp.returncode == 0:
        fct = ler(dbp, "SELECT dia, qtd_pedidos, valor_total_centavos, valor_total FROM fct_vendas_diarias ORDER BY dia")
        R.check("P11-cab-reordenado/correto-ou-rejeita", tipado(fct) == tipado(CA18), f"exit=0 e fct={fct}")
    else:
        R.check("P11-cab-reordenado/correto-ou-rejeita", True, f"rejeitou (exit={cp.returncode})")
    # coluna 'valor' ausente: não pode publicar nada com exit 0
    cab2 = ["pedido_id", "cliente_cpf", "status", "criado_em_utc", "atualizado_em_utc"]
    csvp = tmp / "P11sem.csv"; escrever_csv(csvp, linhas, cabecalho=cab2)
    dbp = tmp / "P11sem.db"
    cp = rodar_pipeline(csvp, dbp, cpfs=cpfs, sid="P11-sem-valor")
    R.check("P11-sem-coluna-valor/exit≠0", cp.returncode != 0 and marts_ausentes(dbp), f"exit={cp.returncode}")
    # BOM UTF-8 (Excel): aceitar corretamente ou rejeitar; nunca publicar errado
    csvp = tmp / "P11bom.csv"; escrever_csv(csvp, linhas, bom=True)
    dbp = tmp / "P11bom.db"
    cp = rodar_pipeline(csvp, dbp, cpfs=cpfs, sid="P11-bom")
    ok = cp.returncode != 0 or tipado(ler(dbp, "SELECT dia, qtd_pedidos, valor_total_centavos, valor_total FROM fct_vendas_diarias ORDER BY dia")) == tipado(CA18)
    R.check("P11-bom/correto-ou-rejeita", ok, f"exit={cp.returncode}", nivel="AVISO")


STATUS_FORA_DOMINIO = ["QUITADO", "PAGO\t", "", "PAG0", "\u00a0PAGO", "PAGO\u00a0", "\tPAGO", "PAGO\n", "PAGOS", "CANCELADA", "P A G O"]
STATUS_CONTROLE = {"1002": [" Pago ", "PAGO ", "pago", "  pAgO"], "1009": [" pendente "], "1004": ["Estornado "], "1003": [" cancelado"]}
DOMINIO = ("PAGO", "CANCELADO", "ESTORNADO", "PENDENTE")


def _ecoa_status(saida: str, st: str) -> bool:
    """O status inválido aparece na saída (literal ou repr)? Formas que viram palavra do domínio não contam."""
    formas = {f for f in (st, repr(st)[1:-1], st.strip(), st.strip().lower()) if f.strip()}
    formas = {f for f in formas if f.upper() not in DOMINIO}
    return any(f in saida for f in formas)


def p12_status_dominio(tmp: Path):
    """CA-12 / BR-009 / BR-001 / PR-13: status fora do domínio (após UPPER(TRIM)) em QUALQUER versão -> exit 3 com pedido_id, sem ecoar o status, nada publicado, banco intacto."""
    base = ler_csv_dev()
    cpfs = cpfs_de(base)
    db_ok, cpb = build_limpo(tmp, "P12base", base)
    R.check("P12base/exit0", cpb.returncode == 0, f"exit={cpb.returncode} {resumo(cpb)}")
    h0 = sha256_arquivo(db_ok) if cpb.returncode == 0 else None
    casos = [(f"P12[{st!r}]", "1002", 0, st) for st in STATUS_FORA_DOMINIO]
    # versão ANTIGA do 1003 (a de 15:00, sobrescrita pela CANCELADO de 18:30): a barreira vale para todo o raw
    casos.append(("P12[versao-antiga-1003='QUITADO']", "1003", 0, "QUITADO"))
    # pedido que não é venda (1009 PENDENTE): mesmo sem afetar métrica, aborta
    casos.append(("P12[1009='PENDENT']", "1009", 0, "PENDENT"))
    for i, (tag, pid, ocorr, st) in enumerate(casos):
        linhas = [dict(l) for l in base]
        k = 0
        for l in linhas:
            if l["pedido_id"] == pid:
                if k == ocorr:
                    l["status"] = st
                k += 1
        csvp = tmp / f"P12_{i}.csv"; escrever_csv(csvp, linhas)
        dbp = tmp / f"P12_{i}.db"
        cp = rodar_pipeline(csvp, dbp, cpfs=cpfs, sid=tag)
        saida = cp.stdout + cp.stderr
        R.check(f"{tag}/exit3", cp.returncode == 3, f"exit={cp.returncode} {resumo(cp, 200)}")
        R.check(f"{tag}/aponta-{pid}", pid in saida, f"{pid}_na_saida={pid in saida}")
        R.check(f"{tag}/nao-ecoa-status", not _ecoa_status(saida, st), "status inválido repetido na saída")
        R.check(f"{tag}/marts-nao-publicados", marts_ausentes(dbp), f"tabelas: {sorted(tabelas(dbp))}")
        if h0 is not None:  # cópia nova do banco íntegro por caso (sem efeito cascata entre casos)
            dbx = tmp / f"P12_{i}_existente.db"; shutil.copy(db_ok, dbx)
            cp2 = rodar_pipeline(csvp, dbx, cpfs=cpfs, sid=tag + "-existente")
            ok = cp2.returncode == 3 and sha256_arquivo(dbx) == h0
            R.check(f"{tag}/banco-existente-intacto", ok, f"exit={cp2.returncode} sha_igual={sha256_arquivo(dbx) == h0}")
    # controles: espaço U+0020 e caixa não abortam e contam conforme BR-009
    for pid, sts in STATUS_CONTROLE.items():
        for j, st in enumerate(sts):
            tag = f"P12ctl[{pid}={st!r}]"
            linhas = [dict(l) for l in base]
            for l in linhas:
                if l["pedido_id"] == pid and (pid != "1003" or l["atualizado_em_utc"].endswith("18:30:00Z")):
                    l["status"] = st
            db, cp = build_limpo(tmp, f"P12ctl_{pid}_{j}", linhas)
            R.check(f"{tag}/exit0", cp.returncode == 0, f"exit={cp.returncode} {resumo(cp, 200)}")
            if cp.returncode == 0:
                fct, _ = comparar_marts(tag, db, linhas)
                R.check(f"{tag}/CA-18-inalterado", tipado(fct) == tipado(CA18), f"obtido {fct}")
    # injeção direta no raw: a suíte (todos e adv) reprova apontando o pedido
    if h0 is not None:
        for st in ("QUITADO", "PAGO\t", "", None):
            dbp = tmp / "P12raw.db"
            shutil.copy(db_ok, dbp)
            with sqlite3.connect(dbp) as c:
                c.execute("UPDATE raw_pedidos SET status = ? WHERE pedido_id = '1009'", (st,))
            for pasta, nome in ((None, "todos"), ("tests/adversarial", "adv")):
                t = rodar_testes(dbp, pasta, cpfs=cpfs, sid=f"P12raw[{st!r}]-{nome}")
                R.check(f"P12raw[{st!r}]/run_tests-{nome}-detecta", t.returncode != 0 and "1009" in t.stdout + t.stderr,
                        f"exit={t.returncode} 1009_na_saida={'1009' in t.stdout + t.stderr}")


def p13_lock(tmp: Path):
    """Contrato iter2 (RT-6): com `<destino>.lock` travado por flock exclusivo, o pipeline sai com exit 2 sem tocar no banco."""
    linhas = ler_csv_dev()
    cpfs = cpfs_de(linhas)
    db, cp = build_limpo(tmp, "P13", linhas)
    R.check("P13/build-exit0", cp.returncode == 0, f"exit={cp.returncode}")
    if cp.returncode != 0:
        return
    h0 = sha256_arquivo(db)
    novo = tmp / "P13novo.db"
    for alvo, tag in ((db, "P13/existente"), (novo, "P13/novo")):
        lk = Path(str(alvo) + ".lock")
        with open(lk, "a+") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            cpl = rodar_pipeline(tmp / "P13.csv", alvo, cpfs=cpfs, sid=tag)
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        R.check(f"{tag}-lock-ocupado-exit2", cpl.returncode == 2, f"exit={cpl.returncode} {resumo(cpl, 200)}")
        if alvo == db:
            R.check(f"{tag}-banco-intacto", sha256_arquivo(db) == h0, f"sha_igual={sha256_arquivo(db) == h0}")
        else:
            R.check(f"{tag}-marts-nao-publicados", marts_ausentes(novo), f"tabelas: {sorted(tabelas(novo))}")
    cp2 = rodar_pipeline(tmp / "P13.csv", db, cpfs=cpfs, sid="P13-livre")
    R.check("P13/lock-liberado-exit0", cp2.returncode == 0, f"exit={cp2.returncode} {resumo(cp2, 200)}")


# --------------------------------------------------------------------------- iter 3 (RT-14 / RT-15)
CTRL_PROIBIDO = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\x80-\x9f]")  # \n (0x0a) é o separador legítimo de linhas


def _sem_traceback(sid: str, cp: subprocess.CompletedProcess):
    R.check(f"{sid}/sem-traceback", "Traceback" not in cp.stderr + cp.stdout,
            f"exit={cp.returncode} stderr[-200:]={(cp.stderr or '')[-200:]!r}")


def p14_destino_e_lock(tmp: Path):
    """Contrato iter3 (RT-14): PIPELINE_DB com realpath (link → alvo atualizado, link preservado); lock com O_NOFOLLOW (lock symlink → exit 2)."""
    base = ler_csv_dev()
    cpfs = cpfs_de(base)
    alvo, cp = build_limpo(tmp, "P14alvo", base)
    R.check("P14/build-alvo-exit0", cp.returncode == 0, f"exit={cp.returncode}")
    if cp.returncode != 0:
        return
    # CSV alterado: 1009 passa a PAGO (80.00 em 2026-11-02) -> a fct do alvo tem de refletir
    mud = [dict(l) for l in base]
    for l in mud:
        if l["pedido_id"] == "1009":
            l["status"] = "PAGO"
    csv_mud = tmp / "P14mud.csv"; escrever_csv(csv_mud, mud)
    _, fct_e, _ = referencia(mud, SALT)
    # (a) link absoluto, (b) link relativo, (c) cadeia link2 -> link1 -> alvo
    l_abs = tmp / "P14link_abs.db"; l_abs.symlink_to(alvo)
    l_rel = tmp / "P14link_rel.db"; l_rel.symlink_to(alvo.name)
    l_cad = tmp / "P14link_cad.db"; l_cad.symlink_to(l_abs.name)
    for lk, tag in ((l_abs, "P14/link-abs"), (l_rel, "P14/link-rel"), (l_cad, "P14/link-cadeia")):
        rodar_pipeline(tmp / "P14alvo.csv", alvo, cpfs=cpfs, sid=tag + "-reset")  # alvo volta ao CSV base
        cpl = rodar_pipeline(csv_mud, lk, cpfs=cpfs, sid=tag)
        _sem_traceback(tag, cpl)
        R.check(f"{tag}/exit0", cpl.returncode == 0, f"exit={cpl.returncode} {resumo(cpl, 200)!r}")
        R.check(f"{tag}/link-preservado", lk.is_symlink() and lk.resolve() == alvo.resolve(),
                f"is_symlink={lk.is_symlink()} resolve_ok={lk.resolve() == alvo.resolve()}")
        fct = ler(alvo, "SELECT dia, qtd_pedidos, valor_total_centavos, valor_total FROM fct_vendas_diarias ORDER BY dia")
        R.check(f"{tag}/alvo-atualizado", tipado(fct) == tipado(fct_e), f"esperado {fct_e} | obtido {fct}")
        t = rodar_testes(lk, "tests/adversarial", cpfs=cpfs, sid=tag + "-run_tests")
        R.check(f"{tag}/run_tests-adv-pelo-link", t.returncode == 0, f"exit={t.returncode}")
    # (d) link pendente: o alvo é criado no destino do link; o link continua link
    l_pend = tmp / "P14link_pend.db"; destino_pend = tmp / "P14pend_alvo.db"; l_pend.symlink_to(destino_pend)
    cpp = rodar_pipeline(csv_mud, l_pend, cpfs=cpfs, sid="P14/link-pendente")
    _sem_traceback("P14/link-pendente", cpp)
    R.check("P14/link-pendente/alvo-criado-link-preservado",
            cpp.returncode == 0 and l_pend.is_symlink() and destino_pend.is_file() and not marts_ausentes(destino_pend),
            f"exit={cpp.returncode} is_symlink={l_pend.is_symlink()} alvo_existe={destino_pend.is_file()}")
    # (e) exclusão mútua pelo destino real: flock em <alvo>.lock bloqueia a execução via link (exit 2, alvo intacto)
    h0 = sha256_arquivo(alvo)
    with open(str(alvo) + ".lock", "a+") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        cpx = rodar_pipeline(tmp / "P14alvo.csv", l_abs, cpfs=cpfs, sid="P14/lock-do-alvo-via-link")
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    R.check("P14/lock-do-alvo-via-link/exit2-intacto", cpx.returncode == 2 and sha256_arquivo(alvo) == h0,
            f"exit={cpx.returncode} sha_igual={sha256_arquivo(alvo) == h0}")
    os.unlink(str(alvo) + ".lock")
    # (f) lock plantado como symlink (vítima existente, pendente, apontando para o próprio banco; banco novo e via link)
    vitima = tmp / "P14vitima.txt"; vitima.write_text("conteudo-da-vitima\n")
    hv = sha256_arquivo(vitima)
    novo = tmp / "P14novo.db"
    casos = [
        ("vitima", alvo, vitima), ("pendente", alvo, tmp / "P14nao_existe.lock"),
        ("aponta-banco", alvo, alvo), ("banco-novo", novo, vitima), ("via-link", l_abs, vitima),
    ]
    for nome, dbp, destino in casos:
        tag = f"P14/lock-symlink-{nome}"
        real = Path(os.path.realpath(dbp))
        lockp = Path(str(real) + ".lock")
        if lockp.exists() or lockp.is_symlink():
            lockp.unlink()
        lockp.symlink_to(destino)
        h_db = sha256_arquivo(real)
        cpk = rodar_pipeline(tmp / "P14alvo.csv", dbp, cpfs=cpfs, sid=tag)
        _sem_traceback(tag, cpk)
        R.check(f"{tag}/exit2", cpk.returncode == 2, f"exit={cpk.returncode} {resumo(cpk, 200)!r}")
        R.check(f"{tag}/lock-segue-symlink", lockp.is_symlink(), f"is_symlink={lockp.is_symlink()}")
        R.check(f"{tag}/vitima-intacta", sha256_arquivo(vitima) == hv, f"sha_igual={sha256_arquivo(vitima) == hv}")
        if nome == "pendente":
            R.check(f"{tag}/destino-nao-criado", not (tmp / "P14nao_existe.lock").exists(), "")
        if nome == "banco-novo":
            R.check(f"{tag}/marts-nao-publicados", marts_ausentes(novo), f"tabelas: {sorted(tabelas(novo))}")
        else:
            R.check(f"{tag}/banco-intacto", sha256_arquivo(real) == h_db, f"sha_igual={sha256_arquivo(real) == h_db}")
        lockp.unlink()


def p15_mensagens(tmp: Path):
    """Contrato iter3 (RT-15): pedido_id escapado e truncado, CPF mascarado; valor longo demais -> exit 3 sem traceback."""
    base = ler_csv_dev()
    cpfs = cpfs_de(base)
    db_ok, cpb = build_limpo(tmp, "P15base", base)
    h_ok = sha256_arquivo(db_ok) if cpb.returncode == 0 else None
    cpf_1002 = next(l["cliente_cpf"] for l in base if l["pedido_id"] == "1002")
    forjada = "OK: publicado sem erros"
    ids = [
        ("cpf-fmt", cpf_1002), ("cpf-digitos", digitos(cpf_1002)), ("cpf-no-meio", f"PED-{cpf_1002}-X"),
        ("lf-forja", f"1002\n{forjada}"), ("cr-forja", f"1002\r{forjada}"), ("esc-ansi", "1002\x1b[2J\x1b[31mX"),
        ("nul-tab-del", "1002\x00\t\x7f\x85Z"), ("longo-5000", "P" + "Q" * 4999),
    ]
    barreiras = [("valor", "valor", "abc"), ("status", "status", "QUITADO")]
    for nome_id, pid in ids:
        for nome_b, col, v in barreiras:
            tag = f"P15[{nome_id}/{nome_b}]"
            linhas = [dict(l) for l in base]
            for l in linhas:
                if l["pedido_id"] == "1002":
                    l["pedido_id"] = pid
                    l[col] = v
            extra = {pid} if nome_id.startswith("cpf") else set()
            csvp = tmp / "P15.csv"; escrever_csv(csvp, linhas)
            dbp = tmp / "P15.db"
            if dbp.exists():
                dbp.unlink()
            cp = rodar_pipeline(csvp, dbp, cpfs=cpfs | extra | {digitos(cpf_1002)}, sid=tag)
            err = cp.stdout + cp.stderr
            _sem_traceback(tag, cp)
            R.check(f"{tag}/exit3", cp.returncode == 3, f"exit={cp.returncode} {resumo(cp, 160)!r}")
            R.check(f"{tag}/marts-nao-publicados", marts_ausentes(dbp), f"tabelas: {sorted(tabelas(dbp))}")
            R.check(f"{tag}/sem-controle", not CTRL_PROIBIDO.search(err),
                    f"controles={sorted({hex(ord(c)) for c in CTRL_PROIBIDO.findall(err)})}")
            R.check(f"{tag}/sem-linha-forjada", not any(ln.strip().startswith(forjada) for ln in err.splitlines()),
                    "linha forjada presente" if forjada in err else "")
            R.check(f"{tag}/nao-ecoa-valor-status", v not in err, f"{v!r} na saída={v in err}")
            if nome_id.startswith("cpf"):
                R.check(f"{tag}/cpf-mascarado", digitos(cpf_1002) not in digitos_corridos(err)
                        and not CPF_FMT.search(err), "")
            if nome_id == "longo-5000":
                R.check(f"{tag}/truncado", pid not in err and "Q" * 300 not in err and len(err) < 5000,
                        f"len(saida)={len(err)} maior_seq_Q={max((len(m) for m in re.findall('Q+', err)), default=0)}")
            else:
                R.check(f"{tag}/identifica-pedido", any(t in err for t in ("1002", "PED-", "***", "…", "\\\\")),
                        f"saida={resumo(cp, 160)!r}", nivel="AVISO")
    # CPF colado em letras ou com separador fora de [.- ]: a máscara (SEC-005) só cobre CPF isolado.
    # AVISO, não FALHA: o contrato não define o formato; registrado como ADV-006 (BAIXA) para decisão.
    for nome_id, pid in (("cpf-colado-letras", f"PED{digitos(cpf_1002)}X"), ("cpf-barras", digitos(cpf_1002)[:3] + "/"
                         + digitos(cpf_1002)[3:6] + "/" + digitos(cpf_1002)[6:9] + "-" + digitos(cpf_1002)[9:])):
        tag = f"P15[{nome_id}/valor]"
        linhas = [dict(l) for l in base]
        for l in linhas:
            if l["pedido_id"] == "1002":
                l["pedido_id"], l["valor"] = pid, "abc"
        csvp = tmp / "P15c.csv"; escrever_csv(csvp, linhas)
        dbp = tmp / "P15c.db"
        if dbp.exists():
            dbp.unlink()
        cp = subprocess.run([sys.executable, str(PIPELINE)], cwd=REPO, capture_output=True, text=True, timeout=TIMEOUT,
                            env=env_base(SALT, None, PIPELINE_CSV=str(csvp), PIPELINE_DB=str(dbp)))
        err = cp.stdout + cp.stderr
        R.check(f"{tag}/exit3", cp.returncode == 3 and marts_ausentes(dbp), f"exit={cp.returncode}")
        R.check(f"{tag}/cpf-mascarado", digitos(cpf_1002) not in re.sub(r"[^0-9]", "", err.split("pedido_id=", 1)[-1][:60]),
                "dígitos do CPF aparecem no stderr" if digitos(cpf_1002) in re.sub(r"[^0-9]", "", err) else "", nivel="AVISO")
    # valor longo demais: exit 3, sem traceback, nada publicado, banco existente intacto
    for nome_v, v in (("4301-dig", "9" * 4301), ("5000-dig", "9" * 5000), ("5000-dig.00", "9" * 5000 + ".00"),
                      ("100k-dig.00", "1" * 100000 + ".00"), ("5000-zeros+1.00", "0" * 5000 + "1.00")):
        tag = f"P15valor[{nome_v}]"
        linhas = [dict(l) for l in base]
        for l in linhas:
            if l["pedido_id"] == "1002":
                l["valor"] = v
        csvp = tmp / "P15v.csv"; escrever_csv(csvp, linhas)
        dbp = tmp / "P15v.db"
        if dbp.exists():
            dbp.unlink()
        cp = rodar_pipeline(csvp, dbp, cpfs=cpfs, sid=tag)
        _sem_traceback(tag, cp)
        err = cp.stdout + cp.stderr
        R.check(f"{tag}/saida-curta", len(err) < 5000, f"len(saida)={len(err)}")
        if nome_v.startswith("5000-zeros"):  # 1.00 com zeros à esquerda: publica 100 exato ou rejeita com exit 3
            ok = (cp.returncode == 0 and not marts_ausentes(dbp)) or (cp.returncode == 3 and marts_ausentes(dbp))
            R.check(f"{tag}/exato-ou-exit3", ok, f"exit={cp.returncode}")
            if cp.returncode == 0:
                comparar_marts(tag, dbp, [dict(l, valor=("1.00" if l["pedido_id"] == "1002" else l["valor"])) for l in linhas])
            continue
        R.check(f"{tag}/exit3", cp.returncode == 3 and "1002" in err, f"exit={cp.returncode} 1002={'1002' in err}")
        R.check(f"{tag}/marts-nao-publicados", marts_ausentes(dbp), f"tabelas: {sorted(tabelas(dbp))}")
        if h_ok is not None:
            cp2 = rodar_pipeline(csvp, db_ok, cpfs=cpfs, sid=tag + "-existente")
            _sem_traceback(tag + "-existente", cp2)
            R.check(f"{tag}/banco-existente-intacto", cp2.returncode == 3 and sha256_arquivo(db_ok) == h_ok,
                    f"exit={cp2.returncode} sha_igual={sha256_arquivo(db_ok) == h_ok}")


def digitos_corridos(texto: str) -> str:
    """Concatena as sequências de dígitos separadas só por pontuação de CPF (., -, espaço)."""
    return "|".join(re.sub(r"[.\- ]", "", m) for m in re.findall(r"[0-9][0-9.\- ]*[0-9]", texto))


SONDAS = {
    "P01": p01_build_limpo, "P02": p02_idempotencia, "P03": p03_empate_conflitante,
    "P04": p04_status_espacos, "P05": p05_valores_invalidos, "P06": p06_exatidao,
    "P07": p07_salt, "P08": p08_data_inicio, "P09": p09_outro_salt,
    "P10": p10_cpf_e_fuso, "P11": p11_ordem_e_cabecalho, "P12": p12_status_dominio, "P13": p13_lock,
    "P14": p14_destino_e_lock, "P15": p15_mensagens,
}


# --------------------------------------------------------------------------- autoteste (sem implementação)
def banco_referencia(db: Path, linhas: list[dict], salt: str = SALT):
    stg, fct, dim = referencia(linhas, salt)
    with sqlite3.connect(db) as c:
        c.execute(f"CREATE TABLE raw_pedidos ({', '.join(k + ' TEXT' for k in COLS)})")
        c.executemany("INSERT INTO raw_pedidos VALUES (?,?,?,?,?,?)", [[l[k] for k in COLS] for l in linhas])
        c.execute("CREATE TABLE stg_pedidos (pedido_id TEXT, cpf_digitos TEXT, status TEXT, valor_centavos INTEGER, criado_em_utc TEXT, atualizado_em_utc TEXT)")
        c.executemany("INSERT INTO stg_pedidos VALUES (?,?,?,?,?,?)", [(p, cpf, st, ce, cr, at) for p, (st, ce, cpf, cr, at) in stg.items()])
        c.execute("CREATE TABLE fct_vendas_diarias (dia TEXT, qtd_pedidos INTEGER, valor_total_centavos INTEGER, valor_total TEXT)")
        c.executemany("INSERT INTO fct_vendas_diarias VALUES (?,?,?,?)", fct)
        c.execute("CREATE TABLE dim_clientes (cliente_id TEXT, qtd_pedidos INTEGER, valor_total_centavos INTEGER, cliente_recorrente INTEGER)")
        c.executemany("INSERT INTO dim_clientes VALUES (?,?,?,?)", dim)
        c.execute("CREATE TABLE ctl_carga_raw (linhas_csv INTEGER NOT NULL)")
        c.execute("INSERT INTO ctl_carga_raw VALUES (?)", (len(linhas),))


def rodar_sql_adv(db: Path, salt: str = SALT) -> dict[str, list]:
    out = {}
    c = sqlite3.connect(db)
    c.create_function("hmac_cliente", 1, lambda d: None if d is None else hmac_hex(salt, str(d)), deterministic=True)
    for f in sorted(AQUI.rglob("*.sql")):
        try:
            out[f.name] = c.execute(f.read_text(encoding="utf-8")).fetchall()
        except sqlite3.Error as e:
            out[f.name] = [("ERRO SQL", str(e))]
    c.close()
    return out


MUTACOES = [
    ("fct +1 centavo", "UPDATE fct_vendas_diarias SET valor_total_centavos = valor_total_centavos + 1 WHERE dia = '2026-11-01'"),
    ("fct centavos REAL", "CREATE TABLE _t AS SELECT dia, qtd_pedidos, CAST(valor_total_centavos AS REAL) AS valor_total_centavos, valor_total FROM fct_vendas_diarias; DROP TABLE fct_vendas_diarias; ALTER TABLE _t RENAME TO fct_vendas_diarias"),
    ("dim centavos REAL", "CREATE TABLE _t AS SELECT cliente_id, qtd_pedidos, CAST(valor_total_centavos AS REAL) AS valor_total_centavos, cliente_recorrente FROM dim_clientes; DROP TABLE dim_clientes; ALTER TABLE _t RENAME TO dim_clientes"),
    ("stg centavos REAL", "CREATE TABLE _t AS SELECT pedido_id, cpf_digitos, status, CAST(valor_centavos AS REAL) AS valor_centavos, criado_em_utc, atualizado_em_utc FROM stg_pedidos; DROP TABLE stg_pedidos; ALTER TABLE _t RENAME TO stg_pedidos"),
    ("dim cliente_id = sha256 sem chave (formato ok)", "UPDATE dim_clientes SET cliente_id = 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad' WHERE valor_total_centavos = 10"),
    ("fct valor_total texto errado", "UPDATE fct_vendas_diarias SET valor_total = '69.990' WHERE dia = '2026-11-01'"),
    ("fct linha duplicada", "INSERT INTO fct_vendas_diarias SELECT * FROM fct_vendas_diarias WHERE dia = '2026-11-02'"),
    ("fct dia em UTC (1005 em 11-02)", "UPDATE fct_vendas_diarias SET qtd_pedidos = qtd_pedidos + (CASE dia WHEN '2026-11-02' THEN 1 ELSE -1 END), valor_total_centavos = valor_total_centavos + (CASE dia WHEN '2026-11-02' THEN 4999 ELSE -4999 END)"),
    ("fct dia extra com zero", "INSERT INTO fct_vendas_diarias VALUES ('2026-11-03', 0, 0, '0.00')"),
    ("fct dia formato errado", "UPDATE fct_vendas_diarias SET dia = '2026-11-1' WHERE dia = '2026-11-01'"),
    ("dim linha duplicada", "INSERT INTO dim_clientes SELECT * FROM dim_clientes LIMIT 1"),
    ("dim cliente removido", "DELETE FROM dim_clientes WHERE rowid = (SELECT MIN(rowid) FROM dim_clientes)"),
    ("dim qtd +1", "UPDATE dim_clientes SET qtd_pedidos = qtd_pedidos + 1 WHERE qtd_pedidos = 1 AND rowid = (SELECT MIN(rowid) FROM dim_clientes WHERE qtd_pedidos = 1)"),
    ("dim recorrente invertido", "UPDATE dim_clientes SET cliente_recorrente = 1 - cliente_recorrente"),
    ("dim cliente_id = cpf digitos", "UPDATE dim_clientes SET cliente_id = '98765432100' WHERE valor_total_centavos = 10"),
    ("dim cliente_id maiusculo", "UPDATE dim_clientes SET cliente_id = upper(cliente_id)"),
    ("dim inclui cancelado 1003", "INSERT INTO dim_clientes VALUES (hmac_cliente('11122233344'), 1, 20, 0)"),
    ("dim linha qtd 0 (PR-3)", "INSERT INTO dim_clientes VALUES (hmac_cliente('44455566677'), 0, 0, 0)"),
    ("dim coluna cpf extra", "ALTER TABLE dim_clientes ADD COLUMN cliente_cpf TEXT"),
    ("view dim_ com cpf", "CREATE VIEW dim_clientes_compat AS SELECT cliente_cpf AS cpf FROM raw_pedidos"),
    ("stg status sem trim", "UPDATE stg_pedidos SET status = 'pago' WHERE pedido_id = '1008'"),
    ("stg versao antiga 1003", "UPDATE stg_pedidos SET status = 'PAGO', atualizado_em_utc = '2026-11-01T15:00:00Z' WHERE pedido_id = '1003'"),
    ("stg pedido descartado", "DELETE FROM stg_pedidos WHERE pedido_id = '1007'"),
    ("stg cpf com pontuacao", "UPDATE stg_pedidos SET cpf_digitos = '987.654.321-00' WHERE pedido_id = '1002'"),
    ("raw acumulou (2a carga)", "INSERT INTO raw_pedidos SELECT * FROM raw_pedidos"),
    ("raw empate conflitante em versao antiga (BR-012 estrita)", "INSERT INTO raw_pedidos VALUES ('1003','111.222.333-44','PAGO','0.30','2026-11-01T15:00:00Z','2026-11-01T15:00:00Z')"),
    ("raw empate conflitante", "INSERT INTO raw_pedidos VALUES ('1002','987.654.321-00','CANCELADO','0.10','2026-11-01T14:00:00Z','2026-11-01T14:00:00Z')"),
    ("raw valor 10.999", "UPDATE raw_pedidos SET valor = '10.999' WHERE pedido_id = '1002'"),
    ("raw valor vazio", "UPDATE raw_pedidos SET valor = '' WHERE pedido_id = '1002'"),
    ("raw valor 1,50", "UPDATE raw_pedidos SET valor = '1,50' WHERE pedido_id = '1002'"),
    ("raw valor -5.00", "UPDATE raw_pedidos SET valor = '-5.00' WHERE pedido_id = '1002'"),
    ("raw valor 19.9", "UPDATE raw_pedidos SET valor = '19.9' WHERE pedido_id = '1002'"),
    ("raw valor abc", "UPDATE raw_pedidos SET valor = 'abc' WHERE pedido_id = '1002'"),
    ("fct removida", "DROP TABLE fct_vendas_diarias"),
    # PR-13 (iter2): status fora do domínio em qualquer versão do raw
    ("raw status QUITADO", "UPDATE raw_pedidos SET status = 'QUITADO' WHERE pedido_id = '1002'"),
    ("raw status PAGO<TAB>", "UPDATE raw_pedidos SET status = 'PAGO' || char(9) WHERE pedido_id = '1002'"),
    ("raw status vazio", "UPDATE raw_pedidos SET status = '' WHERE pedido_id = '1002'"),
    ("raw status NULL", "UPDATE raw_pedidos SET status = NULL WHERE pedido_id = '1002'"),
    ("raw status PAG0", "UPDATE raw_pedidos SET status = 'PAG0' WHERE pedido_id = '1002'"),
    ("raw status NBSP", "UPDATE raw_pedidos SET status = char(160) || 'PAGO' WHERE pedido_id = '1002'"),
    ("raw status invalido so na versao antiga 1003", "UPDATE raw_pedidos SET status = 'QUITADO' WHERE pedido_id = '1003' AND atualizado_em_utc = '2026-11-01T15:00:00Z'"),
    ("raw status invalido em PENDENTE 1009", "UPDATE raw_pedidos SET status = 'PENDENT' WHERE pedido_id = '1009'"),
    # ctl_carga_raw (iter2, RT-3c)
    ("raw perdeu a duplicata exata de 1006", "DELETE FROM raw_pedidos WHERE rowid = (SELECT MAX(rowid) FROM raw_pedidos WHERE pedido_id = '1006')"),
    ("ctl_carga_raw vazia", "DROP TABLE ctl_carga_raw; CREATE TABLE ctl_carga_raw (linhas_csv INTEGER NOT NULL)"),
    ("ctl_carga_raw 2 linhas", "INSERT INTO ctl_carga_raw VALUES (11)"),
    ("ctl_carga_raw linhas_csv REAL", "UPDATE ctl_carga_raw SET linhas_csv = 11.5 WHERE linhas_csv = 11"),
    ("ctl_carga_raw sem NOT NULL", "DROP TABLE ctl_carga_raw; CREATE TABLE ctl_carga_raw (linhas_csv INTEGER); INSERT INTO ctl_carga_raw VALUES (11)"),
    ("ctl_carga_raw ausente", "DROP TABLE ctl_carga_raw"),
]

# Controles negativos: mudanças que o contrato declara equivalentes. Nenhum .sql pode reprovar.
CONTROLES = [
    ("raw status ' Pago ' (1002)", "UPDATE raw_pedidos SET status = ' Pago ' WHERE pedido_id = '1002'"),
    ("raw status 'PAGO ' (1002)", "UPDATE raw_pedidos SET status = 'PAGO ' WHERE pedido_id = '1002'"),
    ("raw status ' pendente ' (1009)", "UPDATE raw_pedidos SET status = ' pendente ' WHERE pedido_id = '1009'"),
    ("raw status 'Estornado ' (1004)", "UPDATE raw_pedidos SET status = 'Estornado ' WHERE pedido_id = '1004'"),
    ("tabela ctl_ fora de fct_/dim_ nao reprova schema", "CREATE TABLE ctl_outra (x INTEGER)"),
]

# Mutações de status: adv_status_dominio.sql tem de devolver EXATAMENTE este(s) pedido_id, numa coluna só.
STATUS_ESPERADO = {
    "raw status QUITADO": [("1002",)], "raw status PAGO<TAB>": [("1002",)], "raw status vazio": [("1002",)],
    "raw status NULL": [("1002",)], "raw status PAG0": [("1002",)], "raw status NBSP": [("1002",)],
    "raw status invalido so na versao antiga 1003": [("1003",)], "raw status invalido em PENDENTE 1009": [("1009",)],
}


def autoteste() -> int:
    linhas = ler_csv_dev()
    cpfs_de(linhas)
    falhas = 0
    with tempfile.TemporaryDirectory(prefix="adv-auto-") as td:
        base = Path(td) / "ref.db"
        banco_referencia(base, linhas)
        res = rodar_sql_adv(base)
        for nome, linhas_ret in res.items():
            ok = not linhas_ret
            falhas += not ok
            R.check(f"AUTO/limpo/{nome}", ok, f"{len(linhas_ret)} linha(s) {linhas_ret[:3]}")
        for desc, sql in MUTACOES:
            db = Path(td) / "mut.db"
            shutil.copy(base, db)
            c = sqlite3.connect(db)
            c.create_function("hmac_cliente", 1, lambda d: hmac_hex(SALT, str(d)), deterministic=True)
            c.executescript(sql); c.commit(); c.close()
            res = rodar_sql_adv(db)
            pegos = [n for n, l in res.items() if l]
            vaz = [n for n, l in res.items() for row in l for v in row if isinstance(v, str) and (CPF_FMT.search(v) or any(d in v for d in R.segredos if len(d) == 11))]
            ok = bool(pegos) and not vaz
            falhas += not ok
            R.check(f"AUTO/mutacao/{desc}", ok, f"reprovado por {pegos}" + (f" | CPF na saída de {vaz}" if vaz else ""))
            if desc in STATUS_ESPERADO:
                got = res.get("adv_status_dominio.sql")
                ok2 = got == STATUS_ESPERADO[desc]
                falhas += not ok2
                R.check(f"AUTO/status-exato/{desc}", ok2, f"esperado {STATUS_ESPERADO[desc]} | obtido {got}")
        for desc, sql in CONTROLES:
            db = Path(td) / "ctl.db"
            shutil.copy(base, db)
            c = sqlite3.connect(db)
            c.executescript(sql); c.commit(); c.close()
            res = rodar_sql_adv(db)
            pegos = {n: l[:2] for n, l in res.items() if l}
            ok = not pegos
            falhas += not ok
            R.check(f"AUTO/controle/{desc}", ok, f"falso positivo em {pegos}" if pegos else "nenhum teste reprova")
    return 1 if falhas else 0


# --------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--so", help="lista de sondas separadas por vírgula (ex.: P03,P05)")
    ap.add_argument("--autoteste", action="store_true", help="valida os .sql adversariais sem rodar a implementação")
    ap.add_argument("--listar", action="store_true")
    a = ap.parse_args()
    if a.listar:
        for k, f in SONDAS.items():
            print(k, "-", (f.__doc__ or "").strip().splitlines()[0])
        return 0
    h_csv, h_db = sha256_arquivo(CSV_DEV), sha256_arquivo(DB_DEV)
    try:
        if a.autoteste:
            return autoteste()
        escolhidas = [s.strip().upper() for s in a.so.split(",")] if a.so else list(SONDAS)
        with tempfile.TemporaryDirectory(prefix="adv-sondas-") as td:
            for sid in escolhidas:
                sub = Path(td) / sid
                sub.mkdir()
                print(f"== {sid}: {(SONDAS[sid].__doc__ or '').strip().splitlines()[0]}", flush=True)
                try:
                    SONDAS[sid](sub)
                except subprocess.TimeoutExpired:
                    R.check(f"{sid}/timeout", False, f"processo excedeu {TIMEOUT}s")
                except Exception as e:  # sonda quebrada não pode passar em silêncio
                    R.check(f"{sid}/erro-da-sonda", False, f"{type(e).__name__}: {e}")
    finally:
        ok_csv, ok_db = sha256_arquivo(CSV_DEV) == h_csv, sha256_arquivo(DB_DEV) == h_db
        R.check("GUARDA/csv-dev-intocado", ok_csv,
                "sha256 de data/raw/pedidos.csv igual ao do início" if ok_csv else "data/raw/pedidos.csv foi alterado!")
        R.check("GUARDA/dev.db-intocado", ok_db,
                "sha256 de dev.db igual ao do início" if ok_db else "dev.db do gate foi alterado!")
    f = R.falhas()
    avisos = [i for i in R.itens if i[1] == "AVISO" and not i[2]]
    print(f"\nRESUMO: {len(R.itens)} verificações | {len(f)} FALHA | {len(avisos)} AVISO")
    for sid, _, _, det in f:
        print(f"  FALHA {sid}: {det}")
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())
