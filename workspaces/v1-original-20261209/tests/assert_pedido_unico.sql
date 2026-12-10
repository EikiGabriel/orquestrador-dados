-- CA-4 / BR-004: stg_pedidos tem 1 linha por pedido_id, e é a versão com o maior
-- atualizado_em_utc do raw. Também acusa pedido do raw ausente na staging e
-- pedido_id que não é número inteiro (o CAST da staging esconderia o erro).
WITH ultima_versao_raw AS (
  SELECT CAST(TRIM(pedido_id) AS INTEGER) AS pedido_id,
         MAX(atualizado_em_utc)           AS atualizado_em_utc
  FROM raw_pedidos
  GROUP BY CAST(TRIM(pedido_id) AS INTEGER))

SELECT 'pedido_id duplicado na staging' AS problema, pedido_id AS detalhe
FROM stg_pedidos
GROUP BY pedido_id
HAVING COUNT(*) > 1

UNION ALL

SELECT 'staging nao esta na ultima versao do raw', s.pedido_id
FROM stg_pedidos s
LEFT JOIN ultima_versao_raw r ON r.pedido_id = s.pedido_id
WHERE r.pedido_id IS NULL
   OR s.atualizado_em_utc IS NOT r.atualizado_em_utc

UNION ALL

SELECT 'pedido do raw ausente na staging', r.pedido_id
FROM ultima_versao_raw r
LEFT JOIN stg_pedidos s ON s.pedido_id = r.pedido_id
WHERE s.pedido_id IS NULL

UNION ALL

SELECT 'pedido_id do raw nao e inteiro', pedido_id
FROM raw_pedidos
WHERE TRIM(COALESCE(pedido_id, '')) = ''
   OR TRIM(pedido_id) GLOB '*[^0-9]*';
