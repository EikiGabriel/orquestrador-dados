-- CA-6/CA-13 / BR-003,BR-010: grão único — 1 linha por dia na fct, por cliente_id na dim, por pedido_id na stg, nenhuma chave nula.
SELECT 'fct dia repetido ou nulo' AS problema, dia AS chave, COUNT(*) AS n FROM fct_vendas_diarias GROUP BY dia HAVING COUNT(*) > 1 OR dia IS NULL
UNION ALL
SELECT 'dim cliente_id repetido ou vazio', CASE WHEN length(cliente_id) = 64 AND cliente_id NOT GLOB '*[^0-9a-f]*' THEN cliente_id ELSE '<cliente_id fora do formato: ocultado>' END, COUNT(*) FROM dim_clientes GROUP BY cliente_id HAVING COUNT(*) > 1 OR cliente_id IS NULL OR cliente_id = ''
UNION ALL
SELECT 'stg pedido_id repetido ou nulo', pedido_id, COUNT(*) FROM stg_pedidos GROUP BY pedido_id HAVING COUNT(*) > 1 OR pedido_id IS NULL;
