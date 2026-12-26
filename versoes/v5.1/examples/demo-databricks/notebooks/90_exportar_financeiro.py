# Databricks notebook source
# MAGIC %md
# MAGIC # Exportar para o Financeiro
# MAGIC CSV mensal de layout fixo, lido pelo sistema contábil: transportadora;dia;quantidade.

# COMMAND ----------
import csv

dbutils.widgets.text("catalogo", "workspace")
dbutils.widgets.text("mes", "2026-11")
catalogo = dbutils.widgets.get("catalogo")
mes = dbutils.widgets.get("mes")

# COMMAND ----------
linhas = spark.sql(f"""
SELECT * FROM {catalogo}.entregas_gold.fct_entregas_diarias
WHERE date_format(dia, 'yyyy-MM') = '{mes}'
ORDER BY 1, 2
""").collect()

# COMMAND ----------
COLUNAS = 3  # layout fixo do sistema contábil
destino = f"/Volumes/{catalogo}/entregas_bronze/landing/exportacao_{mes}.csv"
with open(destino, "w", newline="", encoding="utf-8") as fh:
    saida = csv.writer(fh, delimiter=";")
    for linha in linhas:
        if len(linha) != COLUNAS:
            raise Exception(f"layout esperado: {COLUNAS} colunas; veio {len(linha)}")
        saida.writerow(linha)
print(destino, len(linhas), "linhas")
