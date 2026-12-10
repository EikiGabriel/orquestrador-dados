-- BR-006 / PR-4 (ADV-002): stg_pedidos.cpf_digitos tem só dígitos ('' quando não há cliente, BR-008).
-- Devolve só o pedido_id, nunca o CPF.
SELECT 'cpf_digitos com caractere fora de 0-9 ou NULL' AS problema, pedido_id
FROM stg_pedidos
WHERE cpf_digitos IS NULL
   OR cpf_digitos GLOB '*[^0-9]*';
