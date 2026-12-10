-- CA-11,CA-12,CA-13 / BR-004: nenhuma coluna REAL/FLOAT/DOUBLE em stg/fct/dim; dinheiro gravado como integer; soma fct = soma stg PAGO
SELECT 'tipo', m.name, p.name FROM sqlite_master m JOIN pragma_table_info(m.name) p
 WHERE m.type IN ('table','view') AND (m.name LIKE 'stg%' OR m.name LIKE 'fct%' OR m.name LIKE 'dim%')
   AND (UPPER(p.type) LIKE '%REAL%' OR UPPER(p.type) LIKE '%FLOA%' OR UPPER(p.type) LIKE '%DOUB%')
UNION ALL
SELECT 'stg_valor', pedido_id, typeof(valor_centavos) FROM stg_pedidos WHERE typeof(valor_centavos) <> 'integer'
UNION ALL
SELECT 'dim_valor', cliente_id, typeof(valor_total_centavos) FROM dim_clientes WHERE typeof(valor_total_centavos) <> 'integer' OR typeof(qtd_pedidos) <> 'integer'
UNION ALL
SELECT 'soma', (SELECT SUM(valor_total_centavos) FROM fct_vendas_diarias), (SELECT SUM(valor_centavos) FROM stg_pedidos WHERE status = 'PAGO')
 WHERE (SELECT SUM(valor_total_centavos) FROM fct_vendas_diarias) IS NOT (SELECT SUM(valor_centavos) FROM stg_pedidos WHERE status = 'PAGO');
