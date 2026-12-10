-- BR-004 (a): dinheiro em centavos INTEGER, nunca ponto flutuante, em staging, intermediárias e marts. 0 linhas = OK.
SELECT 'fct_vendas_diarias.valor_total_centavos' AS coluna, typeof(valor_total_centavos) AS tipo
FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer'
UNION ALL
SELECT 'dim_clientes.valor_total_centavos', typeof(valor_total_centavos)
FROM dim_clientes WHERE typeof(valor_total_centavos) <> 'integer'
UNION ALL
SELECT 'stg_pedidos.valor_centavos', typeof(valor_centavos)
FROM stg_pedidos WHERE typeof(valor_centavos) <> 'integer'
UNION ALL
SELECT 'int_pedidos_vigentes.valor_centavos', typeof(valor_centavos)
FROM int_pedidos_vigentes WHERE typeof(valor_centavos) <> 'integer'
UNION ALL
SELECT 'int_vendas_validas.valor_centavos', typeof(valor_centavos)
FROM int_vendas_validas WHERE typeof(valor_centavos) <> 'integer'
UNION ALL
SELECT m.name || '.' || p.name, 'tipo declarado ' || p.type
FROM sqlite_master AS m, pragma_table_info(m.name) AS p
WHERE m.type IN ('table', 'view')
  AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\'
       OR m.name LIKE 'stg\_%' ESCAPE '\' OR m.name LIKE 'int\_%' ESCAPE '\')
  AND (upper(p.type) LIKE '%REAL%' OR upper(p.type) LIKE '%FLOA%' OR upper(p.type) LIKE '%DOUB%');
