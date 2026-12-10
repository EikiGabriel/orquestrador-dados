-- BR-009: CPF na staging só com dígitos; vazio vira NULL
SELECT pedido_id FROM stg_pedidos
WHERE cliente_cpf_digitos IS NOT NULL AND (cliente_cpf_digitos = '' OR cliente_cpf_digitos GLOB '*[^0-9]*');
