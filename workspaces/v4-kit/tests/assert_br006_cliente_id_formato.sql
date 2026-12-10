-- BR-006: cliente_id = HMAC-SHA256 em hex minúsculo (64 caracteres)
SELECT cliente_id FROM dim_clientes
WHERE cliente_id IS NULL OR LENGTH(cliente_id) <> 64 OR cliente_id GLOB '*[^0-9a-f]*';
