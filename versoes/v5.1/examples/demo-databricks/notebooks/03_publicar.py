# Databricks notebook source
# MAGIC %md
# MAGIC # Publicar (gold)
# MAGIC `fct_entregas_diarias` alimenta o painel e a exportação do Financeiro.

# COMMAND ----------
dbutils.widgets.text("catalogo", "workspace")
catalogo = dbutils.widgets.get("catalogo")
spark.conf.set("spark.sql.session.timeZone", "UTC")


def gravar(sql, tabela):
    spark.sql(sql).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalogo}.entregas_gold.{tabela}")
    print(tabela, spark.table(f"{catalogo}.entregas_gold.{tabela}").count())


# COMMAND ----------
gravar(f"""
SELECT p.transportadora_id,
       CAST(e.ocorrido_em_utc AS DATE)        AS dia,
       COUNT(DISTINCT p.pedido_id)            AS qtd_entregas
FROM {catalogo}.entregas_silver.stg_eventos e
JOIN {catalogo}.entregas_silver.stg_pedidos p
  ON p.pedido_id = CAST(replace(e.pedido_ref, 'P-', '') AS INT)
WHERE e.tipo = 'ENTREGUE'
GROUP BY p.transportadora_id, CAST(e.ocorrido_em_utc AS DATE)
""", "fct_entregas_diarias")

# COMMAND ----------
gravar(f"""
SELECT p.pedido_id, p.transportadora_id, p.uf_destino,
       datediff(current_date(), CAST(p.postado_em_utc AS DATE)) AS dias_em_aberto
FROM {catalogo}.entregas_silver.stg_pedidos p
LEFT ANTI JOIN (
  SELECT CAST(replace(pedido_ref, 'P-', '') AS INT) AS pedido_id
  FROM {catalogo}.entregas_silver.stg_eventos WHERE tipo = 'ENTREGUE'
) e ON e.pedido_id = p.pedido_id
""", "pedidos_em_aberto")
