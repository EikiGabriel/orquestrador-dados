-- BR-003: todo pedido do raw existe na staging (e nenhum é inventado)
SELECT * FROM (SELECT CAST(TRIM(pedido_id) AS INTEGER) FROM raw_pedidos EXCEPT SELECT pedido_id FROM stg_pedidos)
UNION ALL
SELECT * FROM (SELECT pedido_id FROM stg_pedidos EXCEPT SELECT CAST(TRIM(pedido_id) AS INTEGER) FROM raw_pedidos);
