-- PR-2 / PB-1 (CA-8): todo valor do raw tem o formato ^[0-9]+\.[0-9]{2}$ (reais com 2 casas).
-- Pega: '10.999', '', 'abc', '1,50', '19.9', '-5.00', espaços, '1.2.00'. Nada é arredondado
-- ou descartado em silêncio: a linha inválida aparece aqui com o pedido_id (sem CPF).
SELECT pedido_id, valor
FROM raw_pedidos
WHERE valor IS NULL
   OR length(valor) < 4
   OR valor NOT GLOB '[0-9]*.[0-9][0-9]'
   OR substr(valor, 1, length(valor) - 3) GLOB '*[^0-9]*';
