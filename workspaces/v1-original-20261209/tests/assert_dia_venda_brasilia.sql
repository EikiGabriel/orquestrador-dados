-- CA-3 / BR-003: dia da venda = DATE(criado_em_utc, '-3 hours') (UTC -> UTC-3 fixo).
-- Compara os dias do fct com os dias de `validos` nos dois sentidos e acusa
-- criado_em_utc que o SQLite não consegue interpretar.
WITH norm AS (
  SELECT pedido_id, UPPER(TRIM(status)) AS status, valor, cliente_cpf, criado_em_utc, atualizado_em_utc
  FROM raw_pedidos),
ult AS (
  SELECT DISTINCT n.* FROM norm n
  WHERE n.atualizado_em_utc = (SELECT MAX(n2.atualizado_em_utc) FROM norm n2 WHERE n2.pedido_id = n.pedido_id)),
validos AS (SELECT * FROM ult WHERE status = 'PAGO'),
dias_esperados AS (
  SELECT DISTINCT DATE(criado_em_utc, '-3 hours') AS dia FROM validos)

SELECT 'dia no fct sem venda valida nesse dia (UTC-3)' AS problema, dia AS detalhe
FROM (SELECT dia FROM fct_vendas_diarias EXCEPT SELECT dia FROM dias_esperados)

UNION ALL

SELECT 'dia com venda valida (UTC-3) ausente no fct', dia
FROM (SELECT dia FROM dias_esperados EXCEPT SELECT dia FROM fct_vendas_diarias)

UNION ALL

SELECT 'criado_em_utc invalido em pedido valido', pedido_id
FROM validos
WHERE DATE(criado_em_utc, '-3 hours') IS NULL;
