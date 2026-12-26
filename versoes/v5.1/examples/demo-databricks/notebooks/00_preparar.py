# Databricks notebook source
# MAGIC %md
# MAGIC # Preparar
# MAGIC Cria os schemas e o volume, e copia os arquivos de origem para o volume de landing.

# COMMAND ----------
import os
import shutil

dbutils.widgets.text("catalogo", "workspace")
dbutils.widgets.text("raiz", "")
catalogo = dbutils.widgets.get("catalogo")
raiz = dbutils.widgets.get("raiz") or os.path.dirname(os.getcwd())

# COMMAND ----------
for camada in ("bronze", "silver", "gold"):
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {catalogo}.entregas_{camada}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {catalogo}.entregas_bronze.landing")

# COMMAND ----------
# acesso para o time inteiro conseguir consultar
spark.sql(f"GRANT USE SCHEMA, SELECT ON SCHEMA {catalogo}.entregas_silver TO `account users`")
spark.sql(f"GRANT USE SCHEMA, SELECT ON SCHEMA {catalogo}.entregas_gold TO `account users`")

# COMMAND ----------
destino = f"/Volumes/{catalogo}/entregas_bronze/landing"
for nome in sorted(os.listdir(f"{raiz}/dados/landing")):
    shutil.copyfile(f"{raiz}/dados/landing/{nome}", f"{destino}/{nome}")
    print("copiado:", nome)
