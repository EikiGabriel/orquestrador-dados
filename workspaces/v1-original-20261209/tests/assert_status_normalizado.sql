-- CA-1 / BR-002: status da staging normalizado com TRIM + UPPER.
SELECT pedido_id, status
FROM stg_pedidos
WHERE status IS NULL
   OR status <> UPPER(TRIM(status));
