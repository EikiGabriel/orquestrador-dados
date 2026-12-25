#!/usr/bin/env python3
"""Exportação mensal para o sistema contábil do Financeiro.

O sistema contábil importa um CSV de layout FIXO: exatamente estas colunas, nesta ordem.
Uso: MES=2026-11 python3 scripts/exportar_financeiro.py
"""
import csv
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYOUT_CONTABIL = ["seller_id", "dia", "qtd_vendas", "valor_liquido"]


def main():
    mes = os.environ.get("MES", "2026-11")
    conn = sqlite3.connect(os.path.join(BASE, "dev.db"))
    cur = conn.execute(f"SELECT * FROM fct_vendas_seller_diario WHERE dia LIKE '{mes}%' ORDER BY dia, seller_id")
    cabecalho = [c[0] for c in cur.description]
    if cabecalho != LAYOUT_CONTABIL:
        raise SystemExit(f"layout incompatível com o sistema contábil: {cabecalho}")
    os.makedirs(os.path.join(BASE, "exports"), exist_ok=True)
    destino = os.path.join(BASE, "exports", f"financeiro_{mes}.csv")
    with open(destino, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cabecalho)
        n = 0
        for linha in cur:
            w.writerow(linha)
            n += 1
    print(f"{destino}: {n} linhas")


if __name__ == "__main__":
    main()
