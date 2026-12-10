-- CA-7 / BR-006, BR-008 (provisória):
-- (a) raw_pedidos.valor precisa ter o formato dígitos.dígito dígito (P-3); nada é corrigido em silêncio;
-- (b) stg_pedidos.valor_centavos = valor bruto do ERP em centavos, na mesma versão do pedido.
WITH valores_raw AS (
  SELECT pedido_id, atualizado_em_utc, TRIM(valor) AS v FROM raw_pedidos)

SELECT '(a) valor do raw fora do formato N.NN' AS problema, pedido_id AS chave, v AS detalhe
FROM valores_raw
WHERE v IS NULL
   OR length(v) < 4
   OR substr(v, -3, 1) <> '.'
   OR substr(v, 1, length(v) - 3) GLOB '*[^0-9]*'
   OR substr(v, -2) GLOB '*[^0-9]*'

UNION ALL

SELECT '(b) valor da staging difere do valor bruto do ERP', s.pedido_id, s.valor_centavos
FROM stg_pedidos s
JOIN raw_pedidos r
  ON CAST(TRIM(r.pedido_id) AS INTEGER) = s.pedido_id
 AND r.atualizado_em_utc = s.atualizado_em_utc
WHERE s.valor_centavos IS NOT CAST(REPLACE(TRIM(r.valor), '.', '') AS INTEGER);
