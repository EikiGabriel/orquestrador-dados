-- CA-54 / BR-003, idempotencia: raw_pedidos recriado (11 linhas do CSV de dev, nao acumula entre execucoes) e todo valor do raw com exatamente 2 casas (P-4)
SELECT 'raw_linhas', COUNT(*), NULL FROM raw_pedidos HAVING COUNT(*) <> 11
UNION ALL
SELECT 'raw_1001_dup', pedido_id, COUNT(*) FROM raw_pedidos WHERE TRIM(pedido_id) = '1001' GROUP BY 1 HAVING COUNT(*) > 1
UNION ALL
SELECT 'valor_formato', pedido_id, valor FROM raw_pedidos WHERE TRIM(valor) NOT GLOB '[0-9]*.[0-9][0-9]' OR TRIM(valor) GLOB '*[^0-9.]*' OR TRIM(valor) GLOB '*.*.*';
