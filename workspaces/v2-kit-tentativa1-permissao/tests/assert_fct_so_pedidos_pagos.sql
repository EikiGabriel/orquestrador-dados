-- BR-001: só pedido com status PAGO (TRIM + UPPER) na versão vigente entra na base de vendas e no fct. 0 linhas = OK.
WITH ult AS (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) AS rn
    FROM raw_pedidos AS r
),
validos AS (
    SELECT CAST(TRIM(pedido_id) AS INTEGER) AS pedido_id
    FROM ult
    WHERE rn = 1 AND UPPER(TRIM(status)) = 'PAGO'
)
SELECT 'a: base de vendas com status diferente de PAGO' AS problema, pedido_id
FROM int_vendas_validas
WHERE UPPER(TRIM(status)) <> 'PAGO'
UNION ALL
SELECT 'b: soma de qtd_pedidos do fct difere da qtd de pedidos validos', NULL
WHERE (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM fct_vendas_diarias) <> (SELECT COUNT(*) FROM validos)
UNION ALL
SELECT 'c: pedido valido fora da base de vendas', pedido_id
FROM (SELECT pedido_id FROM validos EXCEPT SELECT pedido_id FROM int_vendas_validas)
UNION ALL
SELECT 'd: pedido na base de vendas que nao e valido', pedido_id
FROM (SELECT pedido_id FROM int_vendas_validas EXCEPT SELECT pedido_id FROM validos);
