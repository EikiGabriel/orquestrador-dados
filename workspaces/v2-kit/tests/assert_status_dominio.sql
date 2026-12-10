-- PR-13 / BR-009 (RT-1): todo status do raw, depois de UPPER(TRIM) (a mesma normalização da stg),
-- está em {PAGO, CANCELADO, ESTORNADO, PENDENTE}. NULL e '' também violam.
-- Devolve só o pedido_id: nunca o status bruto nem o CPF.
SELECT DISTINCT 'status fora do domínio no raw' AS problema, pedido_id
FROM raw_pedidos
WHERE status IS NULL
   OR UPPER(TRIM(status)) NOT IN ('PAGO', 'CANCELADO', 'ESTORNADO', 'PENDENTE')
UNION ALL
SELECT DISTINCT 'status fora do domínio na stg', pedido_id
FROM stg_pedidos
WHERE status IS NULL
   OR status NOT IN ('PAGO', 'CANCELADO', 'ESTORNADO', 'PENDENTE');
