-- CA-8 / BR-007 (com BR-001 e BR-003): por dia (UTC-3), quantidade e total em centavos
-- do fct batem exatamente com `validos`, nos dois sentidos.
-- Centavos: CAST(REPLACE(TRIM(valor),'.','') AS INTEGER), válido porque o CA-7 garante 'N.NN'.
WITH norm AS (
  SELECT pedido_id, UPPER(TRIM(status)) AS status, valor, cliente_cpf, criado_em_utc, atualizado_em_utc
  FROM raw_pedidos),
ult AS (
  SELECT DISTINCT n.* FROM norm n
  WHERE n.atualizado_em_utc = (SELECT MAX(n2.atualizado_em_utc) FROM norm n2 WHERE n2.pedido_id = n.pedido_id)),
validos AS (SELECT * FROM ult WHERE status = 'PAGO'),
esperado AS (
  SELECT DATE(criado_em_utc, '-3 hours')                     AS dia,
         COUNT(*)                                            AS qtd,
         SUM(CAST(REPLACE(TRIM(valor), '.', '') AS INTEGER)) AS centavos
  FROM validos
  GROUP BY DATE(criado_em_utc, '-3 hours')),
publicado AS (
  SELECT dia, qtd_pedidos AS qtd, valor_total_centavos AS centavos
  FROM fct_vendas_diarias)

SELECT 'esperado (validos) sem par identico no fct' AS problema, dia, qtd, centavos
FROM (SELECT dia, qtd, centavos FROM esperado EXCEPT SELECT dia, qtd, centavos FROM publicado)

UNION ALL

SELECT 'fct sem par identico no esperado (validos)', dia, qtd, centavos
FROM (SELECT dia, qtd, centavos FROM publicado EXCEPT SELECT dia, qtd, centavos FROM esperado);
