#!/usr/bin/env python3
"""Conferência de BR-007 (b): o cliente_id de dim_clientes é o HMAC-SHA256 do CPF.

Uso: SALT_CLIENTE_ID=<a mesma chave usada no pipeline> python3 scripts/verificar_cliente_id.py

Recalcula, a partir de raw_pedidos e sem usar staging/intermediárias, o conjunto esperado:
para cada pedido, a versão de maior atualizado_em_utc (BR-003); se o status (TRIM+UPPER) for PAGO
(BR-001) e o CPF só com dígitos não for vazio (BR-009), esperado = HMAC-SHA256(chave, cpf).hexdigest().
Compara com dim_clientes.cliente_id nos dois sentidos. Exit 0 = 0 divergências; exit 1 = divergência.
Nunca imprime CPF nem cliente_id: só contagens.
"""
import configparser
import hashlib
import hmac
import os
import pathlib
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    salt = os.environ.get("SALT_CLIENTE_ID")
    if salt is None or salt.strip() == "":
        print("ERRO: SALT_CLIENTE_ID ausente ou vazia.", file=sys.stderr)
        sys.exit(2)

    cfg = configparser.ConfigParser()
    cfg.read(os.path.join(BASE, "pipeline", "config.ini"), encoding="utf-8")
    banco = os.path.join(BASE, cfg["pipeline"]["banco"])
    if not os.path.isfile(banco):
        print("ERRO: banco não existe; rode o pipeline antes.", file=sys.stderr)
        sys.exit(2)
    conn = sqlite3.connect(pathlib.Path(banco).as_uri() + "?mode=ro", uri=True)

    vigente = {}
    for pedido_id, cpf, status, atualizado in conn.execute(
        "SELECT pedido_id, cliente_cpf, status, atualizado_em_utc FROM raw_pedidos"
    ):
        if pedido_id not in vigente or atualizado > vigente[pedido_id][2]:
            vigente[pedido_id] = (cpf, status, atualizado)

    esperado = set()
    for cpf, status, _ in vigente.values():
        if (status or "").strip().upper() != "PAGO":
            continue
        digitos = (cpf or "").strip().replace(".", "").replace("-", "").replace(" ", "")
        if digitos:
            esperado.add(hmac.new(salt.encode("utf-8"), digitos.encode("utf-8"), hashlib.sha256).hexdigest())

    na_dim = {r[0] for r in conn.execute("SELECT cliente_id FROM dim_clientes")}
    conn.close()

    faltando = esperado - na_dim
    sobrando = na_dim - esperado
    print(f"clientes esperados: {len(esperado)} | em dim_clientes: {len(na_dim)} | "
          f"faltando na dim: {len(faltando)} | sobrando na dim: {len(sobrando)}")
    divergencias = len(faltando) + len(sobrando)
    print(f"divergencias: {divergencias}")
    sys.exit(1 if divergencias else 0)


if __name__ == "__main__":
    main()
