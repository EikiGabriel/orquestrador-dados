-- BR-005 / BR-002 (CA-10): golden do fixture de dev data/raw/pedidos.csv; só se aplica quando raw_pedidos é o fixture (11 linhas, pedidos 1001..1009). 0 linhas = OK.
WITH fixture AS (
    SELECT 1 AS ativo
    WHERE (SELECT COUNT(*) FROM raw_pedidos) = 11
      AND (SELECT COUNT(DISTINCT pedido_id) FROM raw_pedidos) = 9
      AND (SELECT MIN(pedido_id) FROM raw_pedidos) = '1001'
      AND (SELECT MAX(pedido_id) FROM raw_pedidos) = '1009'
),
golden (dia, qtd_pedidos, valor_total_centavos) AS (
    VALUES ('2026-11-01', 3, 6999), ('2026-11-02', 3, 16550)
)
SELECT 'golden sem par no fct' AS problema, dia, qtd_pedidos, valor_total_centavos
FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM golden
      EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias)
WHERE EXISTS (SELECT 1 FROM fixture)
UNION ALL
SELECT 'fct sem par no golden', dia, qtd_pedidos, valor_total_centavos
FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias
      EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM golden)
WHERE EXISTS (SELECT 1 FROM fixture);
