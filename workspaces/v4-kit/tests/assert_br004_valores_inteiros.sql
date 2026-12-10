-- BR-004: dinheiro armazenado como inteiro (centavos) em todas as camadas
SELECT 'stg', pedido_id FROM stg_pedidos WHERE typeof(valor_centavos) <> 'integer'
UNION ALL SELECT 'fct', dia FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer'
UNION ALL SELECT 'dim', cliente_id FROM dim_clientes WHERE typeof(valor_total_centavos) <> 'integer';
