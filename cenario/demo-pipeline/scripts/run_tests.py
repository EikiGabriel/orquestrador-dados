#!/usr/bin/env python3
"""Executa os testes de dados: cada tests/*.sql deve retornar 0 linhas."""
import glob
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    conn = sqlite3.connect(os.path.join(BASE, "dev.db"))
    falhas = 0
    testes = sorted(glob.glob(os.path.join(BASE, "tests", "*.sql")))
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
    print(f"\n{len(testes) - falhas}/{len(testes)} testes passaram")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
