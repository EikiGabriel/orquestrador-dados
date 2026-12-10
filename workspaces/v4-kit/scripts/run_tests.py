#!/usr/bin/env python3
"""Executa os testes de dados: cada .sql em tests/ (inclusive subpastas) deve retornar 0 linhas.

Uso: python3 scripts/run_tests.py [pasta]   (padrão: tests)
Antes dos testes, cria na conexão (só TEMP, o banco não muda) a view pedidos_normalizados
com as mesmas funções e o mesmo SQL do pipeline (sql/00_normalizacao).
"""
import glob
import importlib.util
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def carregar_pipeline():
    # por caminho: funciona também com python -I, que não põe scripts/ no sys.path
    spec = importlib.util.spec_from_file_location("run_pipeline", os.path.join(BASE, "scripts", "run_pipeline.py"))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def main():
    pipeline = carregar_pipeline()
    try:
        cfg = pipeline.ler_config()
    except pipeline.ErroDados as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(2)
    conn = sqlite3.connect(os.path.join(BASE, cfg["banco"]))
    pipeline.registrar_funcoes(conn)
    try:
        for caminho in pipeline.arquivos_sql(cfg["pasta_sql"], "00_normalizacao"):
            pipeline.executar_arquivo(conn, caminho)
    except (sqlite3.Error, pipeline.ErroDados) as exc:
        print(f"ERRO: normalização indisponível (rode o pipeline antes): {exc}", file=sys.stderr)
        sys.exit(1)
    falhas = 0
    pasta = sys.argv[1] if len(sys.argv) > 1 else "tests"
    testes = sorted(glob.glob(os.path.join(BASE, pasta, "**", "*.sql"), recursive=True))
    for caminho in testes:
        with open(caminho, encoding="utf-8") as fh:
            sql = fh.read()
        nome = os.path.relpath(caminho, os.path.join(BASE, "tests"))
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
