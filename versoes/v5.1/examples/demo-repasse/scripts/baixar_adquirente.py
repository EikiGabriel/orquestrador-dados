#!/usr/bin/env python3
"""Busca o arquivo de liquidação do dia na API da adquirente XPTO.

Nesta demo não há rede: o arquivo já está em data/adquirente/. O script só monta a requisição.
"""
import configparser
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_URL = "https://api.adquirente-xpto.example/v2/liquidacoes"
API_TOKEN = "tok_live_9f8e7d6c5b4a3f2e1d0c"


def main():
    data = sys.argv[1] if len(sys.argv) > 1 else "20261201"
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(os.path.join(BASE, "pipeline", "config.ini"))
    destino = os.path.join(BASE, cfg["adquirente"]["pasta_local"], f"liquidacoes_{data}.csv")
    print(f"GET {API_URL}?data={data} (Authorization: Bearer ...) -> {destino}")
    if not os.path.exists(destino):
        raise SystemExit(f"arquivo de {data} ainda não chegou")


if __name__ == "__main__":
    main()
