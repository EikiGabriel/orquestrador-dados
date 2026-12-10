-- CA-12 / BR-009,BR-001,PR-13: todo status do raw (TODAS as versões, não só a última), após UPPER(TRIM()) com o TRIM padrão (só U+0020), está em {PAGO,CANCELADO,ESTORNADO,PENDENTE} e não é NULL. Retorna só pedido_id (nunca o status nem o CPF).
SELECT DISTINCT pedido_id
FROM raw_pedidos
WHERE status IS NULL
   OR UPPER(TRIM(status)) NOT IN ('PAGO', 'CANCELADO', 'ESTORNADO', 'PENDENTE');
