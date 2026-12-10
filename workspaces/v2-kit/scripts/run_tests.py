#!/usr/bin/env python3
"""Executa os testes de dados: cada .sql em tests/ (inclusive subpastas) deve retornar 0 linhas.

Uso: python3 scripts/run_tests.py [pasta|arquivo.sql]   (padrão: tests)

Variáveis de ambiente:
  SALT_CLIENTE_ID  obrigatória, não vazia (BR-013); usada pela função SQL hmac_cliente.
  PIPELINE_DB      caminho do banco (padrão: `banco` do pipeline/config.ini).

Funções SQL registradas (implementação própria, independente do run_pipeline.py):
  hmac_cliente(cpf_digitos)  HMAC-SHA256(chave=SALT_CLIENTE_ID, msg=dígitos), hex minúsculo (BR-006)
  sha256_hex(texto)          SHA-256 sem chave, para provar que cliente_id NÃO é hash sem segredo (BR-005)

O banco é aberto somente leitura. Mensagens de falha mascaram qualquer coisa com cara de CPF.
"""
import configparser
import glob
import hashlib
import hmac
import os
import re
import sqlite3
import sys
from pathlib import Path

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# SEC-005: 11 dígitos de CPF com separadores opcionais [.- espaço] entre os grupos 3-3-3-2
# (123.456.789-09, 12345678909, 123456789-09, 123 456 789-09), isolados: nunca parte de um
# token alfanumérico maior, como o hex de 64 do cliente_id.
RE_CPF = re.compile(
    r"(?<![0-9A-Za-z])[0-9]{3}[.\- ]?[0-9]{3}[.\- ]?[0-9]{3}[.\- ]?[0-9]{2}(?![0-9A-Za-z])"
)
SALT_MIN_BYTES = 32


def mascarar(texto):
    return RE_CPF.sub("***CPF***", texto)


def caminho_banco():
    valor = os.environ.get("PIPELINE_DB")
    if valor:
        return os.path.abspath(valor)
    cfg = configparser.ConfigParser()
    cfg.read(os.path.join(BASE, "pipeline", "config.ini"), encoding="utf-8")
    return os.path.join(BASE, cfg["pipeline"]["banco"])


def registrar_funcoes(conn, salt):
    chave = salt.encode("utf-8")

    def hmac_cliente(cpf_digitos):
        if cpf_digitos is None:
            return None
        return hmac.digest(chave, str(cpf_digitos).encode("utf-8"), "sha256").hex()

    def sha256_hex(texto):
        if texto is None:
            return None
        return hashlib.sha256(str(texto).encode("utf-8")).hexdigest()

    conn.create_function("hmac_cliente", 1, hmac_cliente, deterministic=True)
    conn.create_function("sha256_hex", 1, sha256_hex, deterministic=True)


def main():
    salt = os.environ.get("SALT_CLIENTE_ID")
    if salt is None or not salt.strip():
        print("ERRO: SALT_CLIENTE_ID ausente ou vazia (BR-013); testes não executados", file=sys.stderr)
        sys.exit(2)
    if len(salt.encode("utf-8")) < SALT_MIN_BYTES:  # SEC-006: só aviso, sem valor nem tamanho
        print("AVISO: SALT_CLIENTE_ID com menos de 32 bytes: aceitável só em dev", file=sys.stderr)
    banco = caminho_banco()
    if not os.path.isfile(banco):
        print(f"ERRO: banco não encontrado: {banco} (rode scripts/run_pipeline.py)", file=sys.stderr)
        sys.exit(2)

    conn = sqlite3.connect(Path(banco).resolve().as_uri() + "?mode=ro", uri=True)
    registrar_funcoes(conn, salt)

    falhas = 0
    pasta = sys.argv[1] if len(sys.argv) > 1 else "tests"
    alvo = os.path.join(BASE, pasta)
    if os.path.isfile(alvo):
        testes = [alvo]  # um arquivo .sql isolado
    else:
        testes = sorted(glob.glob(os.path.join(alvo, "**", "*.sql"), recursive=True))
    if not testes:
        print(f"ERRO: nenhum teste .sql encontrado em {pasta}", file=sys.stderr)
        sys.exit(1)
    for caminho in testes:
        with open(caminho, encoding="utf-8") as fh:
            sql = fh.read()
        nome = os.path.relpath(caminho, os.path.join(BASE, "tests"))
        try:
            linhas = conn.execute(sql).fetchall()
        except sqlite3.Error as exc:
            print(mascarar(f"ERRO  {nome}: {exc}"))
            falhas += 1
            continue
        if linhas:
            print(mascarar(f"FALHA {nome}: {len(linhas)} linha(s) violando. Ex.: {linhas[:3]}"))
            falhas += 1
        else:
            print(f"OK    {nome}")
    conn.close()
    print(f"\n{len(testes) - falhas}/{len(testes)} testes passaram")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
