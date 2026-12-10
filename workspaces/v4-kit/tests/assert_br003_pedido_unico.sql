-- BR-003: uma linha por pedido_id na staging
SELECT pedido_id FROM stg_pedidos GROUP BY pedido_id HAVING COUNT(*) > 1;
