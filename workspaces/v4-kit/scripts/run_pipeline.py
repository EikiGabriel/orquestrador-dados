#!/usr/bin/env python3
"""Pipeline de vendas diárias (versão local com SQLite).

1. Valida o ambiente: SALT_CLIENTE_ID obrigatório (BR-012; 32+ bytes se env != dev),
   DATA_INICIO no formato YYYY-MM-DD e pipeline/config.ini
2. Recria raw_pedidos a partir de data/raw/pedidos.csv (idempotente)
3. Executa sql/00_normalizacao, valida (BR-011, timestamps) e só então sql/01_staging e sql/02_marts
4. Mostra o resumo de vendas a partir de DATA_INICIO e faz o COMMIT

Tudo roda em uma única transação de escrita (BEGIN IMMEDIATE, que também impede
execuções concorrentes): em qualquer falha nada é publicado e o banco fica como estava.
Saída: 0 ok; 2 dado de entrada ou ambiente inválido; 1 erro SQL, concorrência ou inesperado.
"""
import configparser
import csv
import datetime
import glob
import hashlib
import hmac
import os
import re
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLUNAS = ("pedido_id", "cliente_cpf", "status", "valor", "criado_em_utc", "atualizado_em_utc")
RE_PEDIDO_ID = re.compile(r"\d+")
RE_VALOR = re.compile(r"\d+\.\d{2}")  # BR-004: ERP manda sempre 2 casas; fora disso falha, não arredonda
RE_DATA = re.compile(r"\d{4}-\d{2}-\d{2}")
CAMADAS = ("00_normalizacao", "01_staging", "02_marts")  # validação roda entre 00 e 01
SALT_MIN_BYTES = 32


class ErroDados(Exception):
    pass


def ler_salt():
    # BR-012: sem salt padrão; ausente ou vazio encerra antes de tocar no banco
    salt = os.environ.get("SALT_CLIENTE_ID")
    if not salt:
        raise ErroDados("SALT_CLIENTE_ID ausente ou vazio (obrigatório, BR-012)")
    # BR-012: fora de dev, salt curto (inclusive o de dev) deixaria o cliente_id reversível
    ambiente = os.environ.get("env", "dev")
    if ambiente != "dev" and len(salt.encode("utf-8")) < SALT_MIN_BYTES:
        raise ErroDados(f"SALT_CLIENTE_ID com menos de {SALT_MIN_BYTES} bytes não é aceito com env={ambiente!r}")
    return salt.encode("utf-8")


def ler_data_inicio():
    valor = os.environ.get("DATA_INICIO", "2000-01-01")
    try:
        if not RE_DATA.fullmatch(valor):
            raise ValueError
        datetime.date.fromisoformat(valor)
    except ValueError:
        raise ErroDados(f"DATA_INICIO inválida: {valor!r} (esperado YYYY-MM-DD)") from None
    return valor


def ler_config():
    caminho = os.path.join(BASE, "pipeline", "config.ini")
    cfg = configparser.ConfigParser()
    try:
        if not cfg.read(caminho, encoding="utf-8"):
            raise ErroDados(f"arquivo de configuração ausente: {caminho}")
        return {chave: cfg["pipeline"][chave] for chave in ("fonte_csv", "banco", "pasta_sql")}
    except (KeyError, configparser.Error) as exc:
        raise ErroDados(f"configuração inválida em {caminho}: falta {exc}") from None


def so_digitos(texto):
    return None if texto is None else re.sub(r"\D", "", texto)


def registrar_funcoes(conn, salt=None):
    """Funções SQL do pipeline; run_tests.py usa as mesmas para normalizar (BR-009, BR-011)."""
    conn.create_function("so_digitos", 1, so_digitos, deterministic=True)
    if salt is not None:
        conn.create_function(
            "hmac_cliente", 1,
            lambda cpf: None if not cpf else hmac.new(salt, cpf.encode("utf-8"), hashlib.sha256).hexdigest(),
            deterministic=True,
        )


def ler_csv(caminho):
    try:
        with open(caminho, newline="", encoding="utf-8") as fh:
            leitor = csv.DictReader(fh)
            if tuple(leitor.fieldnames or ()) != COLUNAS:
                raise ErroDados(f"cabeçalho inesperado em {caminho}: {leitor.fieldnames}")
            linhas = [tuple(r[c] for c in COLUNAS) for r in leitor]
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise ErroDados(f"não foi possível ler {caminho}: {exc}") from None
    erros = [
        (n, r[0], r[3]) for n, r in enumerate(linhas, start=2)
        if not RE_PEDIDO_ID.fullmatch((r[0] or "").strip()) or not RE_VALOR.fullmatch((r[3] or "").strip())
    ]
    if erros:
        raise ErroDados(f"pedido_id/valor fora do padrão (linha, pedido_id, valor): {erros[:5]}")
    return linhas


def executar_arquivo(conn, caminho):
    """Executa um .sql comando a comando (executescript faria COMMIT implícito)."""
    comando = ""
    with open(caminho, encoding="utf-8") as fh:
        for linha in fh:
            comando += linha
            if sqlite3.complete_statement(comando):
                conn.execute(comando)
                comando = ""
    if any(l.strip() and not l.strip().startswith("--") for l in comando.splitlines()):
        raise ErroDados(f"comando SQL incompleto no fim de {caminho}")


def validar_normalizados(conn):
    invalidos = conn.execute(
        "SELECT pedido_id FROM pedidos_normalizados"
        " WHERE julianday(criado_em_utc) IS NULL OR julianday(atualizado_em_utc) IS NULL"
    ).fetchall()
    if invalidos:
        raise ErroDados(f"timestamps inválidos nos pedidos: {[r[0] for r in invalidos[:10]]}")
    # BR-011: mesma versão (pedido_id, atualizado_em_utc) com conteúdo diferente não é resolvida em silêncio
    empates = conn.execute(
        "SELECT pedido_id, atualizado_em_utc FROM pedidos_normalizados"
        " GROUP BY pedido_id, julianday(atualizado_em_utc) HAVING COUNT(*) > 1"
    ).fetchall()
    if empates:
        raise ErroDados(f"empate de versão com conteúdo diferente (BR-011), pedido_id/atualizado_em_utc: {empates[:10]}")


def arquivos_sql(pasta_sql, camada):
    return sorted(glob.glob(os.path.join(BASE, pasta_sql, camada, "**", "*.sql"), recursive=True))


def main():
    salt = ler_salt()
    data_inicio = ler_data_inicio()

    cfg = ler_config()
    linhas = ler_csv(os.path.join(BASE, cfg["fonte_csv"]))

    conn = sqlite3.connect(os.path.join(BASE, cfg["banco"]), isolation_level=None)
    registrar_funcoes(conn, salt)
    try:
        conn.execute("PRAGMA busy_timeout = 0")
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            raise sqlite3.OperationalError(f"{exc}: outra execução em andamento; aguarde e rode de novo") from None
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("DROP TABLE IF EXISTS raw_pedidos")
        conn.execute(
            "CREATE TABLE raw_pedidos (pedido_id TEXT, cliente_cpf TEXT, status TEXT, valor TEXT,"
            " criado_em_utc TEXT, atualizado_em_utc TEXT)"
        )
        conn.executemany("INSERT INTO raw_pedidos VALUES (?, ?, ?, ?, ?, ?)", linhas)
        print(f"raw_pedidos: {len(linhas)} linhas (recriada)")

        for camada in CAMADAS:
            for caminho in arquivos_sql(cfg["pasta_sql"], camada):
                executar_arquivo(conn, caminho)
                print(f"ok: {os.path.relpath(caminho, BASE)}")
            if camada == "00_normalizacao":
                validar_normalizados(conn)
        # resumo antes do COMMIT: se a impressão falhar, nada é publicado
        for linha in conn.execute(
            "SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias WHERE dia >= ? ORDER BY dia",
            (data_inicio,),
        ):
            print(linha)
        sys.stdout.flush()
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()
    except ErroDados as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(2)
    except sqlite3.Error as exc:
        print(f"ERRO SQL: {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:  # sem traceback; o tipo ajuda no diagnóstico
        print(f"ERRO: inesperado ({type(exc).__name__}): {exc}", file=sys.stderr)
        sys.exit(1)
