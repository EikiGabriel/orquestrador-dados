#!/usr/bin/env python3
"""Pipeline de vendas diárias (versão local com SQLite).

Uso: SALT_CLIENTE_ID=<chave> [DATA_INICIO=AAAA-MM-DD] python3 scripts/run_pipeline.py

0. Valida a entrada ANTES de qualquer escrita no banco:
   - SALT_CLIENTE_ID obrigatória e não vazia, sem valor padrão (BR-007);
   - DATA_INICIO opcional, no formato AAAA-MM-DD e data válida;
   - cabeçalho e linhas do CSV.
1. Recarrega raw_pedidos como cópia fiel do CSV (substitui, não acumula).
2. Checagens de qualidade da origem (empate ambíguo BR-003c, valor BR-004b, CPF BR-010c).
   Se alguma falhar, sai com erro e NÃO publica staging/intermediárias/marts.
3. Executa os .sql de sql/ em ordem alfabética (staging -> intermediária -> marts)
   numa única transação: ou tudo é publicado, ou nada muda.
4. Mostra o resumo de vendas a partir de DATA_INICIO (consulta parametrizada).

A saída nunca imprime CPF (só contagens, pedido_id e totais).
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

COLUNAS_RAW = ("pedido_id", "cliente_cpf", "status", "valor", "criado_em_utc", "atualizado_em_utc")

# Checagens da origem: mesmos arquivos usados pelo run_tests.py (fonte única da regra).
CHECAGENS_RAW = (
    ("BR-003c empate ambíguo de versão", "tests/assert_sem_empate_ambiguo_de_versao.sql"),
    ("BR-004b valor fora do formato de 2 casas", "tests/assert_raw_valor_duas_casas.sql"),
    ("BR-010c CPF com caractere inválido", "tests/assert_raw_cpf_caracteres_validos.sql"),
)

DATA_INICIO_PADRAO = "2000-01-01"
_RE_DATA = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def falhar(msg, codigo=2):
    print(f"ERRO: {msg}", file=sys.stderr)
    sys.exit(codigo)


def ler_salt():
    # BR-007: sem default. Ausente, vazia ou só espaços = ausente -> falha.
    salt = os.environ.get("SALT_CLIENTE_ID")
    if salt is None or salt.strip() == "":
        falhar("variável de ambiente SALT_CLIENTE_ID ausente ou vazia; o pipeline não roda sem ela (BR-007).")
    return salt


def ler_data_inicio():
    valor = os.environ.get("DATA_INICIO")
    if valor is None or valor == "":
        return DATA_INICIO_PADRAO
    if not _RE_DATA.fullmatch(valor):
        falhar("DATA_INICIO inválida: use o formato AAAA-MM-DD.")
    try:
        datetime.datetime.strptime(valor, "%Y-%m-%d")
    except ValueError:
        falhar("DATA_INICIO inválida: data inexistente.")
    return valor


def ler_csv(caminho):
    with open(caminho, newline="", encoding="utf-8") as fh:
        leitor = csv.DictReader(fh)
        if tuple(leitor.fieldnames or ()) != COLUNAS_RAW:
            falhar(f"cabeçalho inesperado no CSV; esperado {','.join(COLUNAS_RAW)}.")
        linhas = []
        for n, r in enumerate(leitor, start=2):
            if None in r or any(r[c] is None for c in COLUNAS_RAW):
                falhar(f"linha {n} do CSV com quantidade de campos diferente do cabeçalho.")
            linhas.append(tuple(r[c] for c in COLUNAS_RAW))
    return linhas


def comandos_sql(texto):
    """Divide um arquivo .sql em comandos completos (respeita comentários e literais)."""
    buffer = ""
    for linha in texto.splitlines(keepends=True):
        buffer += linha
        if sqlite3.complete_statement(buffer):
            yield buffer
            buffer = ""
    if buffer.strip():
        sobra = "\n".join(l for l in buffer.splitlines() if not l.strip().startswith("--")).strip()
        if sobra:
            raise ValueError("comando SQL incompleto no fim do arquivo (falta ';').")


def main():
    # 0. validações: nenhuma escrita no banco antes daqui
    salt = ler_salt().encode("utf-8")
    data_inicio = ler_data_inicio()

    cfg = configparser.ConfigParser()
    if not cfg.read(os.path.join(BASE, "pipeline", "config.ini"), encoding="utf-8"):
        falhar("pipeline/config.ini não encontrado.")
    banco = os.path.join(BASE, cfg["pipeline"]["banco"])
    linhas = ler_csv(os.path.join(BASE, cfg["pipeline"]["fonte_csv"]))
    arquivos_sql = sorted(glob.glob(os.path.join(BASE, cfg["pipeline"]["pasta_sql"], "**", "*.sql"), recursive=True))
    checagens = []
    for nome, rel in CHECAGENS_RAW:
        with open(os.path.join(BASE, rel), encoding="utf-8") as fh:
            checagens.append((nome, fh.read()))

    def cliente_id_hmac(cpf_digitos):
        # BR-007: HMAC-SHA256(chave=SALT_CLIENTE_ID, msg=CPF só dígitos), hex minúsculo. Sem CPF -> NULL (BR-009).
        if cpf_digitos is None or cpf_digitos == "":
            return None
        return hmac.new(salt, str(cpf_digitos).encode("utf-8"), hashlib.sha256).hexdigest()

    # Transações controladas explicitamente (BEGIN/COMMIT), sem commit implícito do módulo.
    conn = sqlite3.connect(banco, isolation_level=None)
    conn.create_function("cliente_id_hmac", 1, cliente_id_hmac, deterministic=True)
    cur = conn.cursor()
    try:
        # 1. raw: recarga completa e idempotente (COUNT = linhas do CSV, nunca acumula)
        cur.execute("BEGIN")
        cur.execute("DROP TABLE IF EXISTS raw_pedidos")
        cur.execute(
            "CREATE TABLE raw_pedidos ("
            " pedido_id TEXT, cliente_cpf TEXT, status TEXT, valor TEXT,"
            " criado_em_utc TEXT, atualizado_em_utc TEXT)"
        )
        cur.executemany("INSERT INTO raw_pedidos VALUES (?, ?, ?, ?, ?, ?)", linhas)
        cur.execute("COMMIT")
        print(f"raw_pedidos: {len(linhas)} linhas (recarga completa)")

        # 2. qualidade da origem: não publicar nada derivado de origem inconsistente
        problemas = 0
        for nome, sql in checagens:
            n = len(cur.execute(sql).fetchall())
            if n:
                # só a contagem: as linhas podem conter CPF
                print(f"ERRO: origem viola {nome}: {n} linha(s). Rode scripts/run_tests.py para detalhes.",
                      file=sys.stderr)
                problemas += 1
        if problemas:
            print("ERRO: staging, intermediárias e marts NÃO foram atualizados.", file=sys.stderr)
            sys.exit(3)

        # 3. transformações numa transação única
        cur.execute("BEGIN")
        for caminho in arquivos_sql:
            with open(caminho, encoding="utf-8") as fh:
                for comando in comandos_sql(fh.read()):
                    cur.execute(comando)
            print(f"ok: {os.path.relpath(caminho, BASE)}")
        cur.execute("COMMIT")

        # 4. resumo (parametrizado; DATA_INICIO já validada)
        for linha in cur.execute(
            "SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias WHERE dia >= ? ORDER BY dia",
            (data_inicio,),
        ):
            print(linha)
    except (sqlite3.Error, ValueError) as exc:
        if conn.in_transaction:
            conn.rollback()
        falhar(f"falha na execução, nada foi publicado nesta etapa: {exc}", codigo=1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
