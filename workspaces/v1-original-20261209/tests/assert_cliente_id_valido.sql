-- CA-15 / BR-010 (1)(5), BR-012: cliente_id é hex minúsculo de 64 caracteres e único.
SELECT 'cliente_id nulo, tamanho != 64 ou fora de [0-9a-f]' AS problema, cliente_id
FROM dim_clientes
WHERE cliente_id IS NULL
   OR length(cliente_id) <> 64
   OR cliente_id GLOB '*[^0-9a-f]*'

UNION ALL

SELECT 'cliente_id duplicado', cliente_id
FROM dim_clientes
GROUP BY cliente_id
HAVING COUNT(*) > 1;
