-- CA-01,CA-34 / BR-001,009: status sem espaco/minuscula na staging; CPF so digitos (nunca '' nem mascara); pedido_id inteiro
SELECT 'status', pedido_id, status FROM stg_pedidos WHERE status IS NULL OR status IS NOT UPPER(TRIM(status))
UNION ALL
SELECT 'cpf', pedido_id, cliente_cpf_digitos FROM stg_pedidos WHERE cliente_cpf_digitos IS NOT NULL AND (cliente_cpf_digitos = '' OR cliente_cpf_digitos GLOB '*[^0-9]*')
UNION ALL
SELECT 'pedido_id', pedido_id, typeof(pedido_id) FROM stg_pedidos WHERE typeof(pedido_id) <> 'integer';
