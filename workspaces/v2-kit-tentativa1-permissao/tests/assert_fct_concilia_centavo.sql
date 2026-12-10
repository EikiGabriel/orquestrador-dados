-- BR-005: por dia, qtd e valor_total_centavos do fct batem centavo a centavo com os pedidos válidos da origem (inclui sem CPF, BR-009). 0 linhas = OK.
WITH ult AS (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) AS rn
    FROM raw_pedidos AS r
),
validos AS (
    SELECT * FROM ult WHERE rn = 1 AND UPPER(TRIM(status)) = 'PAGO'
),
esperado AS (
    -- oráculo independente da staging; exato para entradas com 2 casas (garantidas por BR-004 b)
    SELECT DATE(criado_em_utc, '-3 hours') AS dia, COUNT(*) AS q,
           SUM(CAST(ROUND(CAST(valor AS REAL) * 100) AS INTEGER)) AS c
    FROM validos GROUP BY 1
)
SELECT 'esperado sem par no fct' AS problema, dia, q, c
FROM (SELECT dia, q, c FROM esperado EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias)
UNION ALL
SELECT 'fct sem par no esperado', dia, qtd_pedidos, valor_total_centavos
FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias EXCEPT SELECT dia, q, c FROM esperado);
