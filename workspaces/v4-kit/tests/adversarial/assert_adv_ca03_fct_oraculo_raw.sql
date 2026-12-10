-- CA-03 / BR-001,002,003,004,007,008: fct_vendas_diarias reconcilia (dia, qtd, valor) com oraculo independente recalculado do raw
WITH r AS (
  SELECT DISTINCT CAST(TRIM(pedido_id) AS INTEGER) AS pid, UPPER(TRIM(status)) AS st,
         CAST(REPLACE(TRIM(valor),'.','') AS INTEGER) AS cent, TRIM(criado_em_utc) AS cri, TRIM(atualizado_em_utc) AS atu
  FROM raw_pedidos),
v AS (SELECT r.* FROM r WHERE julianday(r.atu) = (SELECT MAX(julianday(r2.atu)) FROM r r2 WHERE r2.pid = r.pid)),
o AS (SELECT DATE(cri,'-3 hours') AS dia, COUNT(*) AS q, SUM(cent) AS s FROM v WHERE st = 'PAGO' GROUP BY 1)
SELECT 'fct_sobra', dia, qtd_pedidos, valor_total_centavos FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias EXCEPT SELECT dia, q, s FROM o)
UNION ALL
SELECT 'fct_falta', dia, q, s FROM (SELECT dia, q, s FROM o EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias)
UNION ALL
SELECT 'fct_linhas', COUNT(*), NULL, NULL FROM fct_vendas_diarias HAVING COUNT(*) <> (SELECT COUNT(*) FROM o);
