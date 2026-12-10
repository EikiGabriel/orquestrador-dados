-- BR-001 (CA-4): só pedido com status normalizado = PAGO na ÚLTIMA versão conta como venda.
-- Reconciliação raw x fct da QUANTIDADE por dia, recalculada direto do raw (independe da stg).
-- Casos de dev: 1003 (PAGO -> CANCELADO), 1004 (ESTORNADO), 1009 (PENDENTE) fora; 1008 ('pago') dentro.
WITH norm AS (
    SELECT pedido_id,
           UPPER(TRIM(status)) AS status,
           criado_em_utc,
           atualizado_em_utc,
           MAX(atualizado_em_utc) OVER (PARTITION BY pedido_id) AS max_atualizado
    FROM raw_pedidos
),
ultima_versao AS (
    SELECT DISTINCT pedido_id, status, criado_em_utc
    FROM norm
    WHERE atualizado_em_utc = max_atualizado
),
pagos AS (
    SELECT pedido_id, DATE(datetime(criado_em_utc, '-3 hours')) AS dia
    FROM ultima_versao
    WHERE status = 'PAGO'
),
esperado AS (SELECT dia, COUNT(*) AS qtd FROM pagos GROUP BY dia)
SELECT COALESCE(e.dia, f.dia) AS dia, e.qtd AS qtd_esperada, f.qtd_pedidos AS qtd_na_fct
FROM esperado e
FULL OUTER JOIN fct_vendas_diarias f ON f.dia = e.dia
WHERE COALESCE(e.qtd, 0) <> COALESCE(f.qtd_pedidos, 0);
