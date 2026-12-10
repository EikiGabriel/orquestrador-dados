-- BR-005: cliente_id não coincide com nenhum CPF (com ou sem máscara) da staging nem do raw
SELECT d.cliente_id FROM dim_clientes d
WHERE d.cliente_id IN (SELECT cliente_cpf_digitos FROM stg_pedidos WHERE cliente_cpf_digitos IS NOT NULL)
   OR d.cliente_id IN (SELECT TRIM(cliente_cpf) FROM raw_pedidos WHERE cliente_cpf IS NOT NULL);
