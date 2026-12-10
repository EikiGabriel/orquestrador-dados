-- CA-31 / BR-014 (1), BR-004, BR-006: a garantia de fail-fast é estrutural.
--   * stg_pedidos.pedido_id é PRIMARY KEY ou tem índice UNIQUE de coluna única
--     (conflito de versão aborta o build);
--   * stg_pedidos.valor_centavos é NOT NULL (valor fora de N.NN aborta o build).
-- Se a estrutura for afrouxada, o build voltaria a publicar marts errados (BR-AUD-003).
SELECT 'stg_pedidos.pedido_id sem PRIMARY KEY nem UNIQUE de coluna unica' AS problema
WHERE COALESCE((SELECT pk FROM pragma_table_info('stg_pedidos') WHERE name = 'pedido_id'), 0) < 1
  AND NOT EXISTS (
    SELECT 1
    FROM pragma_index_list('stg_pedidos') l
    WHERE l."unique" = 1
      AND (SELECT COUNT(*) FROM pragma_index_info(l.name)) = 1
      AND (SELECT name FROM pragma_index_info(l.name)) = 'pedido_id')

UNION ALL

SELECT 'stg_pedidos.valor_centavos nao e INTEGER NOT NULL'
FROM pragma_table_info('stg_pedidos')
WHERE name = 'valor_centavos'
  AND ("notnull" <> 1 OR UPPER(type) <> 'INTEGER')

UNION ALL

SELECT 'stg_pedidos.valor_centavos inexistente'
WHERE NOT EXISTS (SELECT 1 FROM pragma_table_info('stg_pedidos') WHERE name = 'valor_centavos');
