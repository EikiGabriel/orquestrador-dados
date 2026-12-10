-- CA-8 / PR-2,PB-1,BR-004: todo valor no raw segue ^[0-9]+\.[0-9]{2}$ (nada de '', 'abc', '1,50', '19.9', '10.999', '-5.00', espaço, sinal). Retorna só pedido_id.
SELECT 'valor fora do formato ^[0-9]+\.[0-9]{2}$' AS problema, pedido_id, atualizado_em_utc
FROM raw_pedidos
WHERE valor IS NULL
   OR length(valor) < 4
   OR substr(valor, -3, 1) <> '.'
   OR substr(valor, 1, length(valor) - 3) GLOB '*[^0-9]*'
   OR substr(valor, -2) GLOB '*[^0-9]*';
