#!/usr/bin/env python3
"""Validação estática das DAGs (Airflow não está instalado no ambiente de dev).

Compila cada arquivo de dags/ e aponta padrões proibidos pelo time de dados.
"""
import ast
import glob
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    erros = 0
    arquivos = sorted(glob.glob(os.path.join(BASE, "dags", "*.py")))
    for caminho in arquivos:
        rel = os.path.relpath(caminho, BASE)
        fonte = open(caminho, encoding="utf-8").read()
        try:
            arvore = ast.parse(fonte, rel)
        except SyntaxError as exc:
            print(f"ERRO {rel}: sintaxe: {exc}")
            erros += 1
            continue
        for no in ast.walk(arvore):
            if isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute) and no.func.attr in ("now", "utcnow", "today"):
                print(f"ERRO {rel}:{no.lineno}: datetime.{no.func.attr}() numa DAG (data não determinística)")
                erros += 1
    print(f"{len(arquivos)} DAG(s), {erros} erro(s)")
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    main()
