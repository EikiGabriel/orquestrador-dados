-- BR-008 (CA-11): pedido sem cliente identificado (CPF vazio após manter só dígitos) não gera
-- linha na dim_clientes, nem como NULL/'' nem como HMAC da string vazia.
-- (A presença desses pedidos no total da fct é coberta por assert_total_dia_bate_centavo.)
SELECT 'cliente vazio na dim' AS problema, cliente_id
FROM dim_clientes
WHERE cliente_id IS NULL
   OR cliente_id = ''
   OR cliente_id = hmac_cliente('');
