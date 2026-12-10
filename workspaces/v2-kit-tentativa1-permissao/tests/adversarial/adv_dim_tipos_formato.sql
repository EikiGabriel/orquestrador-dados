-- BR-007 / BR-004 / BR-009 / BR-010: dim_clientes com cliente_id texto hex minúsculo de 64, não vazio e único; qtd >= 1 e centavos INTEGER (não imprime cliente_id)
SELECT 'cliente_id_invalido' AS problema, COALESCE(qtd_pedidos, '?') || '/' || COALESCE(valor_total_centavos, '?') AS detalhe
FROM dim_clientes
WHERE cliente_id IS NULL
   OR typeof(cliente_id) <> 'text'
   OR length(cliente_id) <> 64
   OR cliente_id GLOB '*[^0-9a-f]*'
UNION ALL
SELECT 'cliente_id_repetido', CAST(COUNT(*) AS TEXT)
FROM dim_clientes GROUP BY cliente_id HAVING COUNT(*) > 1
UNION ALL
SELECT 'qtd_ou_valor_nao_inteiro', COALESCE(qtd_pedidos, '?') || '/' || COALESCE(valor_total_centavos, '?')
FROM dim_clientes
WHERE typeof(qtd_pedidos) <> 'integer' OR typeof(valor_total_centavos) <> 'integer'
UNION ALL
SELECT 'cliente_sem_pedido_pago', COALESCE(qtd_pedidos, '?') || '/' || COALESCE(valor_total_centavos, '?')
FROM dim_clientes
WHERE qtd_pedidos IS NULL OR qtd_pedidos < 1 OR valor_total_centavos IS NULL OR valor_total_centavos < 0;
