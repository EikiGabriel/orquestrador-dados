# Databricks notebook source
# MAGIC %md
# MAGIC # Testar
# MAGIC Roda cada `testes/*.sql` (inclusive subpastas). Um teste passa quando retorna 0 linhas.

# COMMAND ----------
import glob
import os

dbutils.widgets.text("catalogo", "workspace")
dbutils.widgets.text("raiz", "")
catalogo = dbutils.widgets.get("catalogo")
raiz = dbutils.widgets.get("raiz") or os.path.dirname(os.getcwd())
spark.conf.set("spark.sql.session.timeZone", "UTC")

# COMMAND ----------
falhas = []
arquivos = sorted(glob.glob(f"{raiz}/testes/**/*.sql", recursive=True))
for caminho in arquivos:
    with open(caminho, encoding="utf-8") as fh:
        linhas = spark.sql(fh.read().replace("${catalogo}", catalogo)).limit(5).collect()
    nome = os.path.relpath(caminho, f"{raiz}/testes")
    print("FALHOU" if linhas else "ok", nome, linhas or "")
    if linhas:
        falhas.append(nome)

if not arquivos or falhas:
    raise Exception(f"{len(falhas)} teste(s) falharam: {falhas}" if arquivos else "nenhum teste encontrado")
