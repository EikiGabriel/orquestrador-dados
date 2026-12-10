-- CA-23,CA-32 / BR-006,009: cliente_id nao nulo, 64 hex minusculo, unico (granularidade = 1 linha por cliente)
SELECT 'formato', cliente_id, NULL FROM dim_clientes
 WHERE cliente_id IS NULL OR typeof(cliente_id) <> 'text' OR LENGTH(cliente_id) <> 64 OR cliente_id GLOB '*[^0-9a-f]*'
UNION ALL
SELECT 'dup', cliente_id, COUNT(*) FROM dim_clientes GROUP BY cliente_id HAVING COUNT(*) > 1
UNION ALL
SELECT 'vazia', NULL, NULL WHERE NOT EXISTS (SELECT 1 FROM dim_clientes);
