-- BR-007 (a): cliente_id = HMAC-SHA256 em hex minúsculo, 64 caracteres. Valor conferido por scripts/verificar_cliente_id.py (BR-007 b). 0 linhas = OK.
SELECT cliente_id
FROM dim_clientes
WHERE cliente_id IS NULL
   OR typeof(cliente_id) <> 'text'
   OR length(cliente_id) <> 64
   OR cliente_id GLOB '*[^0-9a-f]*';
