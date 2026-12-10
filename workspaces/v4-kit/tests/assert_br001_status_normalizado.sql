-- BR-001: status da staging já normalizado (TRIM + UPPER)
SELECT pedido_id, status FROM stg_pedidos WHERE status IS NOT UPPER(TRIM(status));
