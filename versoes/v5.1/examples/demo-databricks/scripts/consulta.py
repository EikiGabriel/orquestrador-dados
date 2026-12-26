#!/usr/bin/env python3
"""Roda no SQL warehouse o SQL que chega pela entrada padrão e imprime as linhas.

  echo "SELECT 1" | python3 scripts/consulta.py

Usa DATABRICKS_HOST e, se existir, DATABRICKS_TOKEN; sem token, usa o login feito com
`databricks auth login`. DATABRICKS_WAREHOUSE_ID é opcional (padrão: o primeiro warehouse).
Cite as tabelas com o schema (entregas_gold.fct_entregas_diarias).
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request


_token = None


def token():
    global _token
    _token = _token or os.environ.get("DATABRICKS_TOKEN")
    if not _token:
        cli, perfil = shutil.which("databricks"), os.environ.get("DATABRICKS_CONFIG_PROFILE")
        onde = ["--profile", perfil] if perfil else ["--host", os.environ["DATABRICKS_HOST"]]
        r = cli and subprocess.run([cli, "auth", "token"] + onde, capture_output=True, text=True)
        if not r or r.returncode:
            raise RuntimeError("defina DATABRICKS_TOKEN ou rode: databricks auth login --host <endereço>")
        _token = json.loads(r.stdout)["access_token"]
    return _token


def api(metodo, caminho, corpo=None):
    host = os.environ["DATABRICKS_HOST"].rstrip("/")
    req = urllib.request.Request(host + caminho, method=metodo,
                                 data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Authorization": f"Bearer {token()}",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} em {caminho}: {e.read().decode('utf-8', 'replace')[:500]}") from None


def consultar(sql):
    wh = os.environ.get("DATABRICKS_WAREHOUSE_ID") or api("GET", "/api/2.0/sql/warehouses")["warehouses"][0]["id"]
    r = api("POST", "/api/2.0/sql/statements", {"warehouse_id": wh, "statement": sql, "wait_timeout": "50s",
                                                       "catalog": os.environ.get("CATALOGO", "workspace")})
    limite = time.time() + 300
    while r["status"]["state"] in ("PENDING", "RUNNING"):
        if time.time() > limite:
            api("POST", f"/api/2.0/sql/statements/{r['statement_id']}/cancel")
            raise RuntimeError("consulta passou de 5 minutos e foi cancelada")
        time.sleep(2)
        r = api("GET", f"/api/2.0/sql/statements/{r['statement_id']}")
    if r["status"]["state"] != "SUCCEEDED":
        raise RuntimeError(r["status"].get("error", {}).get("message", r["status"]["state"]))
    colunas = [c["name"] for c in r.get("manifest", {}).get("schema", {}).get("columns", [])]
    linhas = r.get("result", {}).get("data_array") or []
    prox = r.get("result", {}).get("next_chunk_internal_link")
    while prox:
        parte = api("GET", prox)
        linhas += parte.get("data_array") or []
        prox = parte.get("next_chunk_internal_link")
    return colunas, linhas


if __name__ == "__main__":
    try:
        for comando in [c for c in sys.stdin.read().split(";\n") if c.strip(" ;\n")]:
            for linha in consultar(comando.strip().rstrip(";"))[1]:
                print(*linha)
    except (RuntimeError, KeyError) as e:
        sys.exit(f"erro: {e}")
