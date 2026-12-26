#!/usr/bin/env python3
"""Roda os testes/*.sql direto no SQL warehouse, sem subir job. Um teste passa quando retorna 0 linhas.

  python3 scripts/testar.py               todos, inclusive subpastas
  python3 scripts/testar.py adversarial   só testes/adversarial/
"""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from consulta import consultar  # noqa: E402

base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "testes")
arquivos = sorted(glob.glob(os.path.join(base, *sys.argv[1:2], "**", "*.sql"), recursive=True))
falhas = 0
for caminho in arquivos:
    with open(caminho, encoding="utf-8") as fh:
        sql = fh.read().strip().rstrip(";").replace("${catalogo}", os.environ.get("CATALOGO", "workspace"))
    nome = os.path.relpath(caminho, base)
    try:
        linhas = consultar(sql)[1]
        print("FALHA" if linhas else "ok", nome, linhas[:5] or "")
        falhas += bool(linhas)
    except RuntimeError as e:
        print("ERRO", nome, str(e)[:300])
        falhas += 1
print(f"{len(arquivos) - falhas} de {len(arquivos)} testes passaram")
sys.exit(1 if falhas or not (arquivos or sys.argv[1:]) else 0)
