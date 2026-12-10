-- BR-010 (a): dim_clientes tem uma linha por cliente, só clientes com >= 1 pedido pago, recorrente = qtd_pedidos >= 2. 0 linhas = OK.
SELECT 'a: cliente repetido' AS problema, cliente_id
FROM dim_clientes GROUP BY cliente_id HAVING COUNT(*) > 1
UNION ALL
SELECT 'cliente sem pedido pago ou sem valor', cliente_id
FROM dim_clientes
WHERE qtd_pedidos IS NULL OR qtd_pedidos < 1 OR valor_total_centavos IS NULL
UNION ALL
SELECT 'cliente_recorrente diferente de qtd_pedidos >= 2', cliente_id
FROM dim_clientes
WHERE cliente_recorrente IS NOT (CASE WHEN qtd_pedidos >= 2 THEN 1 ELSE 0 END);
