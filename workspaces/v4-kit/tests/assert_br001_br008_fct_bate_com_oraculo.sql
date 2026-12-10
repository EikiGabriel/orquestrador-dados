-- BR-001/002/003/004/007/008: fct recalculada direto do raw, sem passar pela staging (oráculo do brief)
WITH r AS (
  SELECT DISTINCT
    CAST(TRIM(pedido_id) AS INTEGER) AS pedido_id,
    UPPER(TRIM(status)) AS status,
    CAST(REPLACE(TRIM(valor), '.', '') AS INTEGER) AS centavos,
    criado_em_utc, atualizado_em_utc
  FROM raw_pedidos),
v AS (
  SELECT r.* FROM r
  JOIN (SELECT pedido_id, MAX(julianday(atualizado_em_utc)) AS m FROM r GROUP BY 1) x
    ON x.pedido_id = r.pedido_id AND julianday(r.atualizado_em_utc) = x.m),
o AS (
  SELECT DATE(criado_em_utc, '-3 hours') AS dia, COUNT(*) AS qtd_pedidos, SUM(centavos) AS valor_total_centavos
  FROM v WHERE status = 'PAGO' GROUP BY 1)
SELECT * FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias EXCEPT SELECT * FROM o)
UNION ALL
SELECT * FROM (SELECT * FROM o EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias);
