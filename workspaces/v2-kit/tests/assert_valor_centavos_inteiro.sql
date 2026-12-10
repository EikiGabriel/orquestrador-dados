-- BR-004 (CA-7b): dinheiro sempre em centavos INTEGER (nunca REAL) na stg, na fct e na dim.
SELECT 'stg_pedidos.valor_centavos' AS coluna, pedido_id AS chave, typeof(valor_centavos) AS tipo
FROM stg_pedidos WHERE typeof(valor_centavos) <> 'integer'
UNION ALL
SELECT 'fct_vendas_diarias.valor_total_centavos', dia, typeof(valor_total_centavos)
FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer'
UNION ALL
SELECT 'dim_clientes.valor_total_centavos', cliente_id, typeof(valor_total_centavos)
FROM dim_clientes WHERE typeof(valor_total_centavos) <> 'integer'
UNION ALL
SELECT 'fct_vendas_diarias.qtd_pedidos', dia, typeof(qtd_pedidos)
FROM fct_vendas_diarias WHERE typeof(qtd_pedidos) <> 'integer'
UNION ALL
SELECT 'dim_clientes.qtd_pedidos', cliente_id, typeof(qtd_pedidos)
FROM dim_clientes WHERE typeof(qtd_pedidos) <> 'integer';
