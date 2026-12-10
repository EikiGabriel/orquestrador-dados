-- CA-2 / BR-001: só entra pedido cuja última versão (consulta de referência) é PAGO.
WITH norm AS (
  SELECT pedido_id, UPPER(TRIM(status)) AS status, valor, cliente_cpf, criado_em_utc, atualizado_em_utc
  FROM raw_pedidos),
ult AS (
  SELECT DISTINCT n.* FROM norm n
  WHERE n.atualizado_em_utc = (SELECT MAX(n2.atualizado_em_utc) FROM norm n2 WHERE n2.pedido_id = n.pedido_id)),
validos AS (SELECT * FROM ult WHERE status = 'PAGO')

SELECT 'stg PAGO, mas a ultima versao nao e PAGO' AS problema, s.pedido_id AS detalhe
FROM stg_pedidos s
WHERE s.status = 'PAGO'
  AND NOT EXISTS (SELECT 1 FROM validos v WHERE CAST(v.pedido_id AS INTEGER) = s.pedido_id)

UNION ALL

SELECT 'ultima versao PAGO, mas stg nao e PAGO', CAST(v.pedido_id AS INTEGER)
FROM validos v
WHERE NOT EXISTS (
  SELECT 1 FROM stg_pedidos s
  WHERE s.pedido_id = CAST(v.pedido_id AS INTEGER) AND s.status = 'PAGO')

UNION ALL

SELECT 'soma de qtd_pedidos do fct difere dos PAGO da staging',
       printf('fct=%d stg=%d',
              (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM fct_vendas_diarias),
              (SELECT COUNT(*) FROM stg_pedidos WHERE status = 'PAGO'))
WHERE (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM fct_vendas_diarias)
   <> (SELECT COUNT(*) FROM stg_pedidos WHERE status = 'PAGO');
