-- BR-001/BR-002/BR-004: fct = agregação exata dos pedidos PAGO vigentes da staging, por dia de Brasília
WITH s AS (
    SELECT DATE(criado_em_utc, '-3 hours') AS dia, COUNT(*) AS n, SUM(valor_centavos) AS v
    FROM stg_pedidos WHERE status = 'PAGO' GROUP BY 1)
SELECT * FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias EXCEPT SELECT dia, n, v FROM s)
UNION ALL
SELECT * FROM (SELECT dia, n, v FROM s EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias);
