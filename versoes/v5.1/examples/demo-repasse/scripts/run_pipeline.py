#!/usr/bin/env python3
"""Pipeline do marketplace (versão local com SQLite, simula o warehouse de dev).

1. Carrega data/raw/*.csv em raw_<arquivo> (recria a cada execução)
2. Executa os .sql de sql/ em ordem alfabética (staging -> marts)
"""
import configparser
import csv
import glob
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def carregar(cur, caminho, tabela, delimitador=","):
    with open(caminho, newline="", encoding="utf-8") as fh:
        leitor = csv.DictReader(fh, delimiter=delimitador)
        colunas = leitor.fieldnames
        linhas = [tuple(r[c] for c in colunas) for r in leitor]
    cur.execute(f"DROP TABLE IF EXISTS {tabela}")
    cur.execute(f"CREATE TABLE {tabela} ({', '.join(c + ' TEXT' for c in colunas)})")
    cur.executemany(f"INSERT INTO {tabela} VALUES ({', '.join('?' for _ in colunas)})", linhas)
    print(f"{tabela}: {len(linhas)} linhas")


def main():
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(os.path.join(BASE, "pipeline", "config.ini"))
    conn = sqlite3.connect(os.path.join(BASE, cfg["pipeline"]["banco"]))
    cur = conn.cursor()

    for caminho in sorted(glob.glob(os.path.join(BASE, cfg["pipeline"]["pasta_raw"], "*.csv"))):
        carregar(cur, caminho, "raw_" + os.path.splitext(os.path.basename(caminho))[0])

    for caminho in sorted(glob.glob(os.path.join(BASE, cfg["pipeline"]["pasta_sql"], "**", "*.sql"), recursive=True)):
        with open(caminho, encoding="utf-8") as fh:
            cur.executescript(fh.read())
        print(f"ok: {os.path.relpath(caminho, BASE)}")
    conn.commit()
    conn.close()


if __name__ == "__main__":
    main()
