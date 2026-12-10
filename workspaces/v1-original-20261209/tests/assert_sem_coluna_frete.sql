-- CA-10 / BR-008 (provisória): nenhuma coluna de frete inventada na staging e nos marts.
SELECT m.name AS tabela, p.name AS coluna
FROM sqlite_master m, pragma_table_info(m.name) p
WHERE m.type IN ('table', 'view')
  AND (m.name = 'stg_pedidos'
       OR m.name LIKE 'stg\_%' ESCAPE '\'
       OR m.name LIKE 'fct\_%' ESCAPE '\'
       OR m.name LIKE 'dim\_%' ESCAPE '\')
  AND p.name LIKE '%frete%';
