# Databricks notebook source
# MAGIC %md
# MAGIC # Ingerir (bronze)
# MAGIC Carrega os arquivos como chegam, tudo em texto.

# COMMAND ----------
import urllib.request

from pyspark.sql import functions as F

dbutils.widgets.text("catalogo", "workspace")
catalogo = dbutils.widgets.get("catalogo")
landing = f"/Volumes/{catalogo}/entregas_bronze/landing"

# COMMAND ----------
API_RASTREIO = "https://api.rastreio-hub.example/v1/eventos"
API_TOKEN = "rastreiohub-prod-7Kq2mX9vLw41"


def baixar_eventos(dia):
    """Baixa os eventos do dia na API do hub. Ainda não está em uso: os eventos chegam por arquivo."""
    req = urllib.request.Request(f"{API_RASTREIO}?dia={dia}", headers={"Authorization": f"Bearer {API_TOKEN}"})
    return urllib.request.urlopen(req, timeout=30).read()


# COMMAND ----------
def gravar(df, tabela):
    df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalogo}.entregas_bronze.{tabela}")
    print(tabela, spark.table(f"{catalogo}.entregas_bronze.{tabela}").count())


for nome, sep in (("pedidos", ","), ("transportadoras", ","), ("contratos", ";"), ("feriados", ";")):
    gravar(spark.read.option("header", True).option("sep", sep).csv(f"{landing}/{nome}.csv"), nome)

# COMMAND ----------
esquema = "evento_id string, pedido string, tipo string, motivo string, ts string"
gravar(spark.read.schema(esquema).json(f"{landing}/eventos_rastreio.jsonl"), "eventos_rastreio")
