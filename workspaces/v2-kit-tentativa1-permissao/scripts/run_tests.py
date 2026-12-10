#!/usr/bin/env python3
"""Executa os testes de dados: cada .sql em tests/ (inclusive subpastas) deve retornar 0 linhas.

Uso: python3 scripts/run_tests.py [pasta]   (padrão: tests)

- O banco é o mesmo do pipeline: pipeline/config.ini [pipeline] banco.
- O banco é aberto somente leitura (os testes não alteram dados e o banco não é criado se faltar).
- Cada arquivo deve ter um único comando SQL.
- Nenhum teste encontrado = falha (exit 1).
"""
import configparser
import glob
import os
import pathlib
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def abrir_banco():
    cfg = configparser.ConfigParser()
    if not cfg.read(os.path.join(BASE, "pipeline", "config.ini"), encoding="utf-8"):
        print("ERRO: pipeline/config.ini não encontrado.")
        sys.exit(1)
    banco = os.path.join(BASE, cfg["pipeline"]["banco"])
    if not os.path.isfile(banco):
        print(f"ERRO: banco {os.path.relpath(banco, BASE)} não existe; rode o pipeline antes.")
        sys.exit(1)
    return sqlite3.connect(pathlib.Path(banco).as_uri() + "?mode=ro", uri=True)


def main():
    conn = abrir_banco()
    falhas = 0
    pasta = sys.argv[1] if len(sys.argv) > 1 else "tests"
    testes = sorted(glob.glob(os.path.join(BASE, pasta, "**", "*.sql"), recursive=True))
    if not testes:
        print(f"ERRO: nenhum teste .sql encontrado em {pasta}/")
        sys.exit(1)
    for caminho in testes:
        with open(caminho, encoding="utf-8") as fh:
            sql = fh.read()
        nome = os.path.relpath(caminho, os.path.join(BASE, "tests"))
        try:
            linhas = conn.execute(sql).fetchall()
        except (sqlite3.Error, sqlite3.Warning) as exc:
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
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
