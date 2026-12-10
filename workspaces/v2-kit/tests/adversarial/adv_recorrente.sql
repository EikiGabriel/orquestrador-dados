-- CA-14 / BR-011,PR-7: cliente_recorrente = 1 exatamente quando qtd_pedidos >= 2. Retorna só cliente_id (hash).
SELECT 'cliente_recorrente incoerente' AS problema, CASE WHEN length(cliente_id) = 64 AND cliente_id NOT GLOB '*[^0-9a-f]*' THEN cliente_id ELSE '<cliente_id fora do formato: ocultado>' END AS cliente_id, qtd_pedidos, cliente_recorrente
FROM dim_clientes
WHERE cliente_recorrente IS NOT (qtd_pedidos >= 2);
