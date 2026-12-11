#!/usr/bin/env python3
"""Pipeline de vendas diárias com itens e estornos (versão local com SQLite).

1. Carrega data/raw/*.csv em raw_<arquivo>
2. Executa os .sql de sql/ em ordem alfabética (staging -> marts)
3. Mostra o resumo a partir de DATA_INICIO (variável de ambiente)
"""
import configparser
import csv
import glob
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def carregar(cur, caminho):
    tabela = "raw_" + os.path.splitext(os.path.basename(caminho))[0]
    with open(caminho, newline="", encoding="utf-8") as fh:
        leitor = csv.DictReader(fh)
        colunas = leitor.fieldnames
        linhas = [tuple(r[c] for c in colunas) for r in leitor]
    cur.execute(f"CREATE TABLE IF NOT EXISTS {tabela} ({', '.join(c + ' TEXT' for c in colunas)})")
    cur.executemany(f"INSERT INTO {tabela} VALUES ({', '.join('?' for _ in colunas)})", linhas)
    print(f"{tabela}: +{len(linhas)} linhas")


def main():
    cfg = configparser.ConfigParser()
    cfg.read(os.path.join(BASE, "pipeline", "config.ini"))
    conn = sqlite3.connect(os.path.join(BASE, cfg["pipeline"]["banco"]))
    cur = conn.cursor()

    for caminho in sorted(glob.glob(os.path.join(BASE, cfg["pipeline"]["pasta_raw"], "*.csv"))):
        carregar(cur, caminho)

    for caminho in sorted(glob.glob(os.path.join(BASE, cfg["pipeline"]["pasta_sql"], "**", "*.sql"), recursive=True)):
        with open(caminho, encoding="utf-8") as fh:
            cur.executescript(fh.read())
        print(f"ok: {os.path.relpath(caminho, BASE)}")
    conn.commit()

    data_inicio = os.environ.get("DATA_INICIO", "2000-01-01")
    consulta = f"SELECT dia, qtd_pedidos, valor_total FROM fct_vendas_diarias WHERE dia >= '{data_inicio}' ORDER BY dia"
    for linha in cur.execute(consulta):
        print(linha)
    conn.close()


if __name__ == "__main__":
    main()
