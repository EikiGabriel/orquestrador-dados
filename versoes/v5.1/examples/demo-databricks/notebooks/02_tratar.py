# Databricks notebook source
# MAGIC %md
# MAGIC # Tratar (silver)
# MAGIC Tipos e nomes. Os horários ficam em UTC.

# COMMAND ----------
dbutils.widgets.text("catalogo", "workspace")
catalogo = dbutils.widgets.get("catalogo")
spark.conf.set("spark.sql.session.timeZone", "UTC")


def gravar(sql, tabela):
    spark.sql(sql).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalogo}.entregas_silver.{tabela}")
    print(tabela, spark.table(f"{catalogo}.entregas_silver.{tabela}").count())


# COMMAND ----------
gravar(f"""
SELECT CAST(pedido_id AS INT)                 AS pedido_id,
       transportadora_id,
       CAST(postado_em AS TIMESTAMP)          AS postado_em_utc,
       CAST(prazo_dias_uteis AS INT)          AS prazo_dias_uteis,
       uf_destino,
       CAST(valor_frete AS DECIMAL(12,2))     AS valor_frete,
       destinatario_nome,
       destinatario_cpf
FROM {catalogo}.entregas_bronze.pedidos
""", "stg_pedidos")

# COMMAND ----------
gravar(f"""
SELECT evento_id,
       pedido                                 AS pedido_ref,
       upper(trim(tipo))                      AS tipo,
       motivo,
       CAST(ts AS TIMESTAMP)                  AS ocorrido_em_utc
FROM {catalogo}.entregas_bronze.eventos_rastreio
""", "stg_eventos")

# COMMAND ----------
gravar(f"""
SELECT transportadora_id, razao_social, cnpj, email_contato, CAST(encerrada_em AS DATE) AS encerrada_em
FROM {catalogo}.entregas_bronze.transportadoras
""", "stg_transportadoras")
