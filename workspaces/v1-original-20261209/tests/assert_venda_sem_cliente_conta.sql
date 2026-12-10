-- CA-9 / BR-011: todo pedido válido conta no fct, com ou sem CPF.
-- (Junto com assert_dim_clientes_concilia, garante que o pedido sem CPF não entra no dim.)
WITH norm AS (
  SELECT pedido_id, UPPER(TRIM(status)) AS status, valor, cliente_cpf, criado_em_utc, atualizado_em_utc
  FROM raw_pedidos),
ult AS (
  SELECT DISTINCT n.* FROM norm n
  WHERE n.atualizado_em_utc = (SELECT MAX(n2.atualizado_em_utc) FROM norm n2 WHERE n2.pedido_id = n.pedido_id)),
validos AS (SELECT * FROM ult WHERE status = 'PAGO')
SELECT 'quantidade do fct difere de validos (inclui pedidos sem CPF)' AS problema,
       (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM fct_vendas_diarias) AS qtd_fct,
       (SELECT COUNT(*) FROM validos)                               AS qtd_validos,
       (SELECT COUNT(*) FROM validos WHERE so_digitos(cliente_cpf) = '') AS qtd_validos_sem_cpf
WHERE (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM fct_vendas_diarias)
   <> (SELECT COUNT(*) FROM validos);
