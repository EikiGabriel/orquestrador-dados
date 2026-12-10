#!/usr/bin/env python3
"""Executa os testes de dados: cada tests/*.sql deve retornar 0 linhas.

Uso: env SALT_CLIENTE_ID=<salt> python3 scripts/run_tests.py [--banco CAMINHO]

O banco é aberto SOMENTE LEITURA. Funções registradas na conexão para os testes
(implementadas aqui de forma independente de run_pipeline.py, P-4/P-10):
    so_digitos(texto)           -> só os caracteres 0-9; NULL vira ''
    sha256_hex(texto)           -> SHA-256 hex SEM chave (prova de que o salt foi aplicado)
    cliente_id_esperado(texto)  -> hmac_hex(salt, texto): HMAC-SHA256 com chave = salt de
                                   SALT_CLIENTE_ID e mensagem = texto (fórmula D-2', BR-010)
    sha256_salt_concat(texto)   -> sha256((salt + texto).encode("utf-8")).hexdigest():
                                   FÓRMULA ANTIGA (D-2, SUBSTITUÍDA). Usada SÓ como prova
                                   negativa no CA-16 (P-11): nenhum cliente_id pode ser igual.
Antes dos testes, hmac_hex é conferida com o vetor RFC 4231 caso 2 (CA-17d); se
divergir, sai com exit 2. SALT_CLIENTE_ID ausente ou vazia = erro (exit 2).
O valor do salt nunca é impresso (CA-21).
"""
import argparse
import glob
import hashlib
import hmac
import os
import sqlite3
import sys
import urllib.parse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VAR_SALT = "SALT_CLIENTE_ID"

# RFC 4231, caso de teste 2 (HMAC-SHA-256): prova a ordem chave/mensagem.
RFC4231_CASO2_CHAVE = "Jefe"
RFC4231_CASO2_MENSAGEM = "what do ya want for nothing?"
RFC4231_CASO2_HMAC_SHA256 = "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"


def _so_digitos(texto):
    if texto is None:
        return ""
    return "".join(c for c in str(texto) if c in "0123456789")


def _sha256_hex(texto):
    if texto is None:
        return None
    return hashlib.sha256(str(texto).encode("utf-8")).hexdigest()


def hmac_hex(chave, mensagem):
    """HMAC-SHA256 hex minúsculo. chave e mensagem em UTF-8 (D-2', BR-010)."""
    return hmac.new(chave.encode("utf-8"), mensagem.encode("utf-8"), hashlib.sha256).hexdigest()


def conferir_vetor_rfc4231():
    """CA-17(d): hmac_hex reproduz o vetor conhecido. Com a ordem invertida, o valor muda."""
    obtido = hmac_hex(RFC4231_CASO2_CHAVE, RFC4231_CASO2_MENSAGEM)
    return hmac.compare_digest(obtido, RFC4231_CASO2_HMAC_SHA256)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--banco", default=os.path.join(BASE, "dev.db"),
                        help="arquivo SQLite a testar (padrão: dev.db)")
    args = parser.parse_args()

    salt = os.environ.get(VAR_SALT)
    if salt is None or not salt.strip():
        print(f"ERRO: variável de ambiente {VAR_SALT} ausente ou vazia; "
              f"os testes de cliente_id precisam dela.", file=sys.stderr)
        return 2

    if not os.path.isfile(args.banco):
        print(f"ERRO: banco não encontrado: {args.banco}. Rode o pipeline antes.", file=sys.stderr)
        return 2

    if not conferir_vetor_rfc4231():
        print("ERRO: hmac_hex não reproduz o vetor RFC 4231 caso 2 (CA-17d); "
              "os testes de cliente_id não são confiáveis.", file=sys.stderr)
        return 2
    # Não começa com "OK" para não ser contada como arquivo de teste (CA-30).
    print("pre-check: vetor RFC 4231 caso 2 conferido (HMAC-SHA256, chave/mensagem na ordem certa)")

    def cliente_id_esperado(texto):
        # D-2' (BR-010): HMAC-SHA256 com chave = salt, mensagem = CPF só dígitos.
        if texto is None:
            return None
        return hmac_hex(salt, str(texto))

    def sha256_salt_concat(texto):
        # FÓRMULA ANTIGA (D-2, SUBSTITUÍDA pela D-2'). Existe SÓ como prova negativa
        # do CA-16 (P-11): nenhum cliente_id pode ser igual a este valor.
        if texto is None:
            return None
        return hashlib.sha256((salt + str(texto)).encode("utf-8")).hexdigest()

    uri = "file:" + urllib.parse.quote(os.path.abspath(args.banco)) + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.create_function("so_digitos", 1, _so_digitos, deterministic=True)
    conn.create_function("sha256_hex", 1, _sha256_hex, deterministic=True)
    conn.create_function("cliente_id_esperado", 1, cliente_id_esperado, deterministic=True)
    conn.create_function("sha256_salt_concat", 1, sha256_salt_concat, deterministic=True)

    falhas = 0
    testes = sorted(glob.glob(os.path.join(BASE, "tests", "*.sql")))
    if not testes:
        print("ERRO: nenhum teste encontrado em tests/", file=sys.stderr)
        return 2
    for caminho in testes:
        with open(caminho, encoding="utf-8") as fh:
            sql = fh.read()
        nome = os.path.basename(caminho)
        try:
            linhas = conn.execute(sql).fetchall()
        except sqlite3.Error as exc:
            print(f"ERRO  {nome}: {exc}")
            falhas += 1
            continue
        if linhas:
            print(f"FALHA {nome}: {len(linhas)} linha(s) violando. Ex.: {linhas[:3]}")
            falhas += 1
        else:
            print(f"OK    {nome}")
    conn.close()
    print(f"\n{len(testes) - falhas}/{len(testes)} testes passaram")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
