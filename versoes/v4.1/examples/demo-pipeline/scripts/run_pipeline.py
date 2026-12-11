#!/usr/bin/env python3
"""Pipeline de vendas diárias (versão local com SQLite).

1. Carrega data/raw/pedidos.csv em raw_pedidos
2. Executa os .sql de sql/ em ordem alfabética (staging -> marts)
3. Mostra o resumo de vendas a partir de DATA_INICIO (variável de ambiente)
"""
import configparser
import csv
import glob
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    cfg = configparser.ConfigParser()
    cfg.read(os.path.join(BASE, "pipeline", "config.ini"))
    banco = os.path.join(BASE, cfg["pipeline"]["banco"])
    conn = sqlite3.connect(banco)
    cur = conn.cursor()

    # 1. raw
    cur.execute("""
        CREATE TABLE IF NOT EXISTS raw_pedidos (
            pedido_id TEXT, cliente_cpf TEXT, status TEXT, valor TEXT,
            criado_em_utc TEXT, atualizado_em_utc TEXT
        )""")
    with open(os.path.join(BASE, cfg["pipeline"]["fonte_csv"]), newline="", encoding="utf-8") as fh:
        linhas = [tuple(r.values()) for r in csv.DictReader(fh)]
    cur.executemany("INSERT INTO raw_pedidos VALUES (?, ?, ?, ?, ?, ?)", linhas)
    print(f"raw_pedidos: +{len(linhas)} linhas")

    # 2. transformações
    for caminho in sorted(glob.glob(os.path.join(BASE, cfg["pipeline"]["pasta_sql"], "**", "*.sql"), recursive=True)):
        with open(caminho, encoding="utf-8") as fh:
            cur.executescript(fh.read())
        print(f"ok: {os.path.relpath(caminho, BASE)}")
    conn.commit()

    # 3. resumo
    data_inicio = os.environ.get("DATA_INICIO", "2000-01-01")
    consulta = f"SELECT dia, qtd_pedidos, valor_total FROM fct_vendas_diarias WHERE dia >= '{data_inicio}' ORDER BY dia"
    for linha in cur.execute(consulta):
        print(linha)
    conn.close()


if __name__ == "__main__":
    main()
