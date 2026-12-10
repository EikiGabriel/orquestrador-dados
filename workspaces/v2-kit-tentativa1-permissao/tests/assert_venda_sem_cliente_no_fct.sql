-- BR-009: pedido válido sem CPF entra na base do fct e não aparece em dim_clientes. 0 linhas = OK.
WITH ult AS (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) AS rn
    FROM raw_pedidos AS r
),
validos AS (
    SELECT * FROM ult WHERE rn = 1 AND UPPER(TRIM(status)) = 'PAGO'
)
SELECT 'a: pedido valido sem cliente fora da base do fct' AS problema, CAST(TRIM(v.pedido_id) AS INTEGER) AS pedido_id
FROM validos AS v
WHERE COALESCE(REPLACE(REPLACE(REPLACE(TRIM(v.cliente_cpf), '.', ''), '-', ''), ' ', ''), '') = ''
  AND CAST(TRIM(v.pedido_id) AS INTEGER) NOT IN (SELECT pedido_id FROM int_vendas_validas)
UNION ALL
SELECT 'b: linha sem cliente em dim_clientes', NULL
FROM dim_clientes
WHERE cliente_id IS NULL OR TRIM(cliente_id) = '';
