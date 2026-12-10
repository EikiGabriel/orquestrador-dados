-- BR-004 (b): valor da origem com exatamente 2 casas decimais (dígitos, um ponto, 2 dígitos); fora disso FALHA, nada é arredondado. 0 linhas = OK.
SELECT pedido_id, valor
FROM raw_pedidos
WHERE valor IS NULL
   OR TRIM(valor) = ''
   OR TRIM(valor) NOT GLOB '[0-9]*.[0-9][0-9]'
   OR TRIM(valor) GLOB '*[^0-9.]*'
   OR length(TRIM(valor)) - length(REPLACE(TRIM(valor), '.', '')) <> 1;
