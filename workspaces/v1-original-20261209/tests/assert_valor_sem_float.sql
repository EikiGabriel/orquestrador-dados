-- CA-6 / BR-006: dinheiro em centavos INTEGER; valor_total é texto 'N.NN' derivado
-- dos centavos; nenhuma coluna declarada como ponto flutuante em stg_/fct_/dim_.
SELECT 'stg_pedidos.valor_centavos nao e integer' AS problema,
       CAST(pedido_id AS TEXT) AS chave, typeof(valor_centavos) AS detalhe
FROM stg_pedidos WHERE typeof(valor_centavos) <> 'integer'

UNION ALL
SELECT 'fct_vendas_diarias.valor_total_centavos nao e integer', dia, typeof(valor_total_centavos)
FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer'

UNION ALL
SELECT 'dim_clientes.valor_total_centavos nao e integer', cliente_id, typeof(valor_total_centavos)
FROM dim_clientes WHERE typeof(valor_total_centavos) <> 'integer'

UNION ALL
SELECT 'fct_vendas_diarias.valor_total fora do formato ou diferente dos centavos', dia, valor_total
FROM fct_vendas_diarias
WHERE typeof(valor_total) <> 'text'
   OR valor_total NOT GLOB '*[0-9].[0-9][0-9]'
   OR valor_total <> printf('%d.%02d', valor_total_centavos / 100, valor_total_centavos % 100)

UNION ALL
SELECT 'dim_clientes.valor_total fora do formato ou diferente dos centavos', cliente_id, valor_total
FROM dim_clientes
WHERE typeof(valor_total) <> 'text'
   OR valor_total NOT GLOB '*[0-9].[0-9][0-9]'
   OR valor_total <> printf('%d.%02d', valor_total_centavos / 100, valor_total_centavos % 100)

UNION ALL
SELECT 'coluna declarada com tipo de ponto flutuante', m.name, p.name || ' ' || p.type
FROM sqlite_master m, pragma_table_info(m.name) p
WHERE m.type IN ('table', 'view')
  AND (m.name LIKE 'stg\_%' ESCAPE '\' OR m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
  AND (UPPER(p.type) LIKE '%REAL%' OR UPPER(p.type) LIKE '%FLOA%' OR UPPER(p.type) LIKE '%DOUB%');
