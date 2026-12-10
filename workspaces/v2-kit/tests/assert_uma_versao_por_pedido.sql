-- BR-003 (CA-6): stg_pedidos tem 1 linha por pedido_id, na versão de maior atualizado_em_utc,
-- e nenhum pedido do raw some. Caso de dev: 1006 (2 cópias idênticas) vira 1 linha.
SELECT 'pedido_id repetido na stg' AS problema, pedido_id
FROM stg_pedidos
GROUP BY pedido_id
HAVING COUNT(*) > 1
UNION ALL
SELECT DISTINCT 'stg não está na última versão', s.pedido_id
FROM stg_pedidos s
JOIN raw_pedidos r ON r.pedido_id = s.pedido_id AND r.atualizado_em_utc > s.atualizado_em_utc
UNION ALL
SELECT DISTINCT 'pedido do raw ausente na stg', r.pedido_id
FROM raw_pedidos r
WHERE NOT EXISTS (SELECT 1 FROM stg_pedidos s WHERE s.pedido_id = r.pedido_id);
