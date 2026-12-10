#!/usr/bin/env python3
"""Pipeline de vendas diárias (versão local com SQLite, ambiente dev).

1. Valida a configuração (SALT_CLIENTE_ID e DATA_INICIO) ANTES de abrir o banco.
2. Recria raw_pedidos a partir de data/raw/pedidos.csv (sem acúmulo entre execuções).
3. Executa os .sql de sql/ em ordem alfabética (staging -> marts).
4. Mostra o resumo de vendas a partir de DATA_INICIO (consulta parametrizada).

Passos 2 e 3 rodam em uma única transação: ou tudo é gravado, ou nada.

Fail-fast (BR-014): conflito de versão (BR-005) ou valor fora do formato N.NN
(BR-006) viola a PRIMARY KEY de stg_pedidos.pedido_id ou o NOT NULL de
stg_pedidos.valor_centavos. O pipeline faz ROLLBACK, sai com exit 1 e nenhum mart
com dado errado é publicado (os marts anteriores, se houver, ficam intactos).

Variáveis de ambiente
---------------------
SALT_CLIENTE_ID (obrigatória)
    Chave do pseudônimo do cliente (BR-010). Nunca fica no repositório, no código,
    em tabelas nem na saída. Vazia ou só com espaços conta como ausente (D-3). Sem
    ela o pipeline sai com erro antes de gravar qualquer tabela.
    Exemplo: env SALT_CLIENTE_ID=<salt> python3 scripts/run_pipeline.py
DATA_INICIO (opcional, padrão 2000-01-01)
    Data AAAA-MM-DD a partir da qual o resumo é exibido. Formato inválido = erro.

Fórmula do cliente_id (BR-010, decisão D-2')
--------------------------------------------
    cpf_digitos = cliente_cpf só com os caracteres 0-9 (D-4)
    cliente_id  = hmac.new(salt.encode('utf-8'), cpf_digitos.encode('utf-8'),
                           hashlib.sha256).hexdigest()

HMAC-SHA256 (RFC 2104): chave = salt, mensagem = CPF só dígitos, UTF-8, hex
minúsculo com 64 caracteres. Substitui a concatenação simples salt+CPF da
iteração 1 (D-2, SUBSTITUÍDA). Trocar o salt muda todos os cliente_id (quebra o
histórico do CRM).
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

VAR_SALT = "SALT_CLIENTE_ID"
VAR_DATA_INICIO = "DATA_INICIO"
COLUNAS_RAW = ("pedido_id", "cliente_cpf", "status", "valor", "criado_em_utc", "atualizado_em_utc")
RE_DATA = re.compile(r"\d{4}-\d{2}-\d{2}")


class ErroConfiguracao(Exception):
    """Configuração inválida: o pipeline não grava nada."""


def ler_salt():
    """Lê o salt do ambiente. Ausente, vazio ou só espaços = erro (D-3, P-5).

    A mensagem de erro cita só o NOME da variável, nunca o valor.
    """
    salt = os.environ.get(VAR_SALT)
    if salt is None or not salt.strip():
        raise ErroConfiguracao(
            f"variável de ambiente {VAR_SALT} ausente ou vazia; "
            f"defina-a com o salt do pseudônimo do cliente (BR-010)."
        )
    return salt


def ler_data_inicio():
    """DATA_INICIO precisa ser uma data AAAA-MM-DD válida (P-6)."""
    valor = os.environ.get(VAR_DATA_INICIO, "2000-01-01")
    if not RE_DATA.fullmatch(valor):
        raise ErroConfiguracao(f"{VAR_DATA_INICIO} precisa estar no formato AAAA-MM-DD.")
    try:
        datetime.date.fromisoformat(valor)
    except ValueError:
        raise ErroConfiguracao(f"{VAR_DATA_INICIO} não é uma data válida.") from None
    return valor


def so_digitos(texto):
    """Mantém só os caracteres 0-9 (D-4). NULL vira ''."""
    if texto is None:
        return ""
    return "".join(c for c in str(texto) if "0" <= c <= "9")


def criar_funcao_cliente_id(salt):
    """Devolve cliente_id_hash(cpf) com o salt preso por closure (P-4).

    O salt nunca é passado como literal SQL nem gravado em tabela.
    CPF sem dígitos devolve NULL (nunca gera hash sem CPF); a coluna
    dim_clientes.cliente_id é NOT NULL, então isso faria o build falhar.
    """
    chave = salt.encode("utf-8")

    def cliente_id_hash(cpf):
        cpf_digitos = so_digitos(cpf)
        if not cpf_digitos:
            return None
        # D-2' (BR-010): HMAC-SHA256, chave = salt, mensagem = CPF só dígitos.
        return hmac.new(chave, cpf_digitos.encode("utf-8"), hashlib.sha256).hexdigest()

    return cliente_id_hash


def ler_csv(caminho):
    """Lê o CSV do ERP pelos nomes de coluna (não pela posição)."""
    with open(caminho, newline="", encoding="utf-8") as fh:
        leitor = csv.DictReader(fh)
        faltando = [c for c in COLUNAS_RAW if c not in (leitor.fieldnames or [])]
        if faltando:
            raise ErroConfiguracao(f"CSV sem as colunas obrigatórias: {', '.join(faltando)}")
        return [tuple(linha[c] for c in COLUNAS_RAW) for linha in leitor]


def dividir_sql(texto):
    """Divide um script em instruções completas (sqlite3.complete_statement).

    Necessário porque executescript() faz COMMIT implícito e quebraria a
    transação única do pipeline.
    """
    instrucoes, buffer = [], ""
    for linha in texto.splitlines(keepends=True):
        buffer += linha
        if sqlite3.complete_statement(buffer):
            instrucoes.append(buffer)
            buffer = ""
    if buffer.strip():
        if any(l.strip() and not l.strip().startswith("--") for l in buffer.splitlines()):
            raise ErroConfiguracao("arquivo SQL termina com instrução incompleta (falta ';').")
    return instrucoes


def main():
    # 1. Configuração: falha antes de abrir/gravar o banco.
    try:
        salt = ler_salt()
        data_inicio = ler_data_inicio()
    except ErroConfiguracao as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2

    cfg = configparser.ConfigParser()
    cfg.read(os.path.join(BASE, "pipeline", "config.ini"))
    banco = os.path.join(BASE, cfg["pipeline"]["banco"])
    fonte_csv = os.path.join(BASE, cfg["pipeline"]["fonte_csv"])
    pasta_sql = os.path.join(BASE, cfg["pipeline"]["pasta_sql"])

    try:
        linhas = ler_csv(fonte_csv)
        scripts_sql = sorted(glob.glob(os.path.join(pasta_sql, "**", "*.sql"), recursive=True))
        instrucoes_por_arquivo = []
        for caminho in scripts_sql:
            with open(caminho, encoding="utf-8") as fh:
                instrucoes_por_arquivo.append((caminho, dividir_sql(fh.read())))
    except ErroConfiguracao as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2

    conn = sqlite3.connect(banco, isolation_level=None)
    conn.create_function("so_digitos", 1, so_digitos, deterministic=True)
    conn.create_function("cliente_id_hash", 1, criar_funcao_cliente_id(salt), deterministic=True)
    cur = conn.cursor()
    try:
        cur.execute("BEGIN")

        # 2. raw: recriada a cada execução (idempotência, CA-20).
        cur.execute("DROP TABLE IF EXISTS raw_pedidos")
        cur.execute("""
            CREATE TABLE raw_pedidos (
                pedido_id TEXT, cliente_cpf TEXT, status TEXT, valor TEXT,
                criado_em_utc TEXT, atualizado_em_utc TEXT
            )""")
        cur.executemany(
            "INSERT INTO raw_pedidos "
            "(pedido_id, cliente_cpf, status, valor, criado_em_utc, atualizado_em_utc) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            linhas,
        )
        print(f"raw_pedidos: {len(linhas)} linhas (tabela recriada)")

        # 3. transformações
        for caminho, instrucoes in instrucoes_por_arquivo:
            for instrucao in instrucoes:
                cur.execute(instrucao)
            print(f"ok: {os.path.relpath(caminho, BASE)}")

        cur.execute("COMMIT")
    except Exception as exc:
        if conn.in_transaction:
            cur.execute("ROLLBACK")
        conn.close()
        # A mensagem do SQLite cita só tabela.coluna (ex.: "UNIQUE constraint failed:
        # stg_pedidos.pedido_id"), nunca valores: não vaza CPF nem salt (CA-21).
        print(f"ERRO no pipeline (ROLLBACK, nada foi gravado; marts anteriores intactos): "
              f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    # 4. resumo (parametrizado, CA-22)
    consulta = (
        "SELECT dia, qtd_pedidos, valor_total FROM fct_vendas_diarias "
        "WHERE dia >= ? ORDER BY dia"
    )
    for linha in cur.execute(consulta, (data_inicio,)):
        print(linha)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
