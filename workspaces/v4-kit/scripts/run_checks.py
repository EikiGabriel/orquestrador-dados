#!/usr/bin/env python3
"""CAs de comando (CA-18, 20, 24, 25, 26, 39, 40, 41, 42, 43), salt fora de dev e trava de
execução concorrente, em cópias temporárias do repo (apagadas mesmo se um check quebrar).

Uso: SALT_CLIENTE_ID=<salt de dev> python3 scripts/run_checks.py
Não toca no dev.db do repo. Exit 0 se todos passam, 1 se algum falha, 2 sem salt.
"""
import contextlib
import hashlib
import hmac
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COPIAR = ("scripts", "sql", "pipeline", "data")
RE_CPF = re.compile(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}")
# CA-43: montado em partes para este arquivo não casar com o próprio grep
VALOR_DEV = "-".join(("salt", "de", "dev"))
RE_SALT_PADRAO = re.compile(r"SALT_CLIENTE_ID['\"]\s*,\s*['\"]")


@contextlib.contextmanager
def copia():
    # a cópia tem raw/stg com CPF (BR-005): sempre apagada, inclusive em exceção
    destino = tempfile.mkdtemp(prefix="run_checks_")
    try:
        for pasta in COPIAR:
            shutil.copytree(os.path.join(BASE, pasta), os.path.join(destino, pasta))
        yield destino
    finally:
        shutil.rmtree(destino, ignore_errors=True)


def pipeline(raiz, salt, **extra_env):
    env = {k: v for k, v in os.environ.items() if k not in ("env", "SALT_CLIENTE_ID")}
    if salt is not None:
        env["SALT_CLIENTE_ID"] = salt
    env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-I", os.path.join(raiz, "scripts", "run_pipeline.py")],
        env=env, capture_output=True, text=True,
    )


def consulta(raiz, sql):
    caminho = os.path.join(raiz, "dev.db")
    if not os.path.exists(caminho):
        return []
    with sqlite3.connect(caminho) as conn:
        return conn.execute(sql).fetchall()


def existe(raiz, tabela):
    return bool(consulta(raiz, f"SELECT 1 FROM sqlite_master WHERE name = '{tabela}'"))


def hash_marts(raiz):
    linhas = [sorted(consulta(raiz, f"SELECT * FROM {t}")) for t in ("fct_vendas_diarias", "dim_clientes")]
    return hashlib.sha256(repr(linhas).encode()).hexdigest()


def ids(raiz):
    return {r[0] for r in consulta(raiz, "SELECT cliente_id FROM dim_clientes")}


def anexar_csv(raiz, transforma):
    """Acrescenta ao CSV uma cópia da primeira linha de dados alterada por `transforma`."""
    caminho = os.path.join(raiz, "data", "raw", "pedidos.csv")
    with open(caminho, encoding="utf-8") as fh:
        primeira = fh.read().splitlines()[1].split(",")
    with open(caminho, "a", encoding="utf-8") as fh:
        fh.write("\n" + ",".join(transforma(primeira)) + "\n")
    return primeira[0]


def parece_cpf(valor):
    # CPF gravado como número também conta (int, ou float inteiro)
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return isinstance(valor, (str, int)) and bool(RE_CPF.fullmatch(str(valor).strip()))


def checks(salt):
    with copia() as raiz:
        yield from checks_build(raiz, salt)
    with copia() as raiz:
        yield from checks_empate(raiz, salt)
    with copia() as raiz:
        yield from checks_status(raiz, salt)
    yield from check_salt_no_codigo()


def checks_build(raiz, salt):
    r = pipeline(raiz, None)
    yield "CA-41 sem SALT_CLIENTE_ID: exit != 0 e dim_clientes ausente", r.returncode != 0 and not existe(raiz, "dim_clientes")

    r = pipeline(raiz, salt)
    yield "build com salt: exit 0", r.returncode == 0
    yield "CA-20 saída do pipeline sem CPF", not RE_CPF.search(r.stdout + r.stderr)

    tabelas = [t for (t,) in consulta(raiz, "SELECT name FROM sqlite_master WHERE type IN ('table','view')"
                                             " AND (name LIKE 'fct%' OR name LIKE 'dim%')")]
    com_cpf = sum(1 for t in tabelas for linha in consulta(raiz, f'SELECT * FROM "{t}"')
                  for v in linha if parece_cpf(v))
    yield "CA-18 nenhum valor de fct/dim é CPF", bool(tabelas) and com_cpf == 0

    esperado = {hmac.new(salt.encode(), d.encode(), hashlib.sha256).hexdigest()
                for (d,) in consulta(raiz, "SELECT cliente_cpf_digitos FROM stg_pedidos"
                                           " WHERE status = 'PAGO' AND cliente_cpf_digitos <> ''")}
    ids_salt = ids(raiz)
    yield "CA-24 cliente_id = HMAC-SHA256(salt, CPF) recalculado", bool(esperado) and esperado == ids_salt

    antes = hash_marts(raiz)
    r = pipeline(raiz, salt)
    yield "CA-25 segunda execução: marts idênticos", r.returncode == 0 and hash_marts(raiz) == antes

    r = pipeline(raiz, "")
    yield "CA-42 SALT_CLIENTE_ID vazio: exit != 0 e marts inalterados", r.returncode != 0 and hash_marts(raiz) == antes

    r = pipeline(raiz, salt + "-outro")
    yield "CA-26 outro salt: cliente_id disjuntos", r.returncode == 0 and bool(ids(raiz)) and not (ids(raiz) & ids_salt)
    antes = hash_marts(raiz)

    curto = "x" * 31
    r1, r2 = pipeline(raiz, curto, env="homolog"), pipeline(raiz, VALOR_DEV, env="homolog")
    yield ("BR-012 env fora de dev: salt < 32 bytes e salt de dev dão exit 2 sem mudar marts",
           r1.returncode == 2 and r2.returncode == 2 and hash_marts(raiz) == antes)
    r = pipeline(raiz, curto + "y", env="homolog")
    yield "BR-012 env fora de dev: salt de 32 bytes aceito", r.returncode == 0

    antes = hash_marts(raiz)
    with contextlib.closing(sqlite3.connect(os.path.join(raiz, "dev.db"), isolation_level=None)) as trava:
        trava.execute("BEGIN IMMEDIATE")
        r = pipeline(raiz, salt + "-concorrente")
        trava.execute("ROLLBACK")
    yield ("execução concorrente: exit 1, mensagem sem traceback e marts inalterados",
           r.returncode == 1 and "em andamento" in r.stderr and "Traceback" not in r.stderr
           and hash_marts(raiz) == antes)


def checks_empate(raiz, salt):
    pid = anexar_csv(raiz, lambda c: c[:3] + ["%d.%02d" % divmod(int(c[3].replace(".", "")) + 1, 100)] + c[4:])
    r = pipeline(raiz, salt)
    yield ("CA-39 empate de versão com valor diferente: exit != 0, cita pedido_id, sem fct/dim",
           r.returncode != 0 and pid in r.stderr
           and not existe(raiz, "fct_vendas_diarias") and not existe(raiz, "dim_clientes"))


def checks_status(raiz, salt):
    anexar_csv(raiz, lambda c: c[:2] + [" " + c[2].lower() + " "] + c[3:])
    r = pipeline(raiz, salt)
    yield "CA-40 mesma versão só com caixa/espaço no status: exit 0", r.returncode == 0

    os.remove(os.path.join(raiz, "pipeline", "config.ini"))
    r = pipeline(raiz, salt)
    yield ("config.ini ausente: exit 2 com 'ERRO:' e sem traceback",
           r.returncode == 2 and "ERRO:" in r.stderr and "Traceback" not in r.stderr)


def check_salt_no_codigo():
    achados = []
    for pasta in ("scripts", "pipeline", "sql", "infra"):
        for dirpath, dirnames, arquivos in os.walk(os.path.join(BASE, pasta)):
            dirnames[:] = [d for d in dirnames if d not in (".terraform", "__pycache__")]
            for nome in arquivos:
                caminho = os.path.join(dirpath, nome)
                with open(caminho, encoding="utf-8", errors="ignore") as fh:
                    texto = fh.read()
                if VALOR_DEV in texto or (pasta != "sql" and RE_SALT_PADRAO.search(texto)):
                    achados.append(os.path.relpath(caminho, BASE))
    yield f"CA-43 sem salt padrão no código {achados or ''}", not achados


def main():
    salt = os.environ.get("SALT_CLIENTE_ID")
    if not salt:
        print("ERRO: defina SALT_CLIENTE_ID (salt de dev) para rodar os checks", file=sys.stderr)
        return 2
    falhas = 0
    for nome, ok in checks(salt):
        print(("ok    " if ok else "FALHA ") + nome)
        falhas += not ok
    print(f"{falhas} falha(s)")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
