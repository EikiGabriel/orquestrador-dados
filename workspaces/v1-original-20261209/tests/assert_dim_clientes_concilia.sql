-- CA-14 / BR-012, BR-011 (e CA-17a / BR-010): dim_clientes concilia com `validos`
-- que têm CPF, no total e por cliente, nos dois sentidos. Por cliente usa
-- cliente_id_esperado(), o HMAC-SHA256 da D-2' (chave = salt, mensagem = CPF só
-- dígitos) implementado de forma independente em scripts/run_tests.py (P-10):
-- prova que cada cliente_id é função só de salt + CPF.
WITH norm AS (
  SELECT pedido_id, UPPER(TRIM(status)) AS status, valor, cliente_cpf, criado_em_utc, atualizado_em_utc
  FROM raw_pedidos),
ult AS (
  SELECT DISTINCT n.* FROM norm n
  WHERE n.atualizado_em_utc = (SELECT MAX(n2.atualizado_em_utc) FROM norm n2 WHERE n2.pedido_id = n.pedido_id)),
validos AS (SELECT * FROM ult WHERE status = 'PAGO'),
validos_identificados AS (
  SELECT so_digitos(cliente_cpf)                             AS cpf_digitos,
         CAST(REPLACE(TRIM(valor), '.', '') AS INTEGER)       AS centavos
  FROM validos
  WHERE so_digitos(cliente_cpf) <> ''),
totais_esperados AS (
  SELECT COUNT(DISTINCT cpf_digitos) AS clientes,
         COUNT(*)                    AS pedidos,
         COALESCE(SUM(centavos), 0)  AS centavos
  FROM validos_identificados),
totais_dim AS (
  SELECT COUNT(*)                               AS clientes,
         COALESCE(SUM(qtd_pedidos), 0)          AS pedidos,
         COALESCE(SUM(valor_total_centavos), 0) AS centavos
  FROM dim_clientes),
por_cliente_esperado AS (
  SELECT cliente_id_esperado(cpf_digitos) AS cliente_id,
         COUNT(*)                         AS qtd_pedidos,
         SUM(centavos)                    AS valor_total_centavos
  FROM validos_identificados
  GROUP BY cpf_digitos),
por_cliente_dim AS (
  SELECT cliente_id, qtd_pedidos, valor_total_centavos FROM dim_clientes)

SELECT 'totais divergem (clientes/pedidos/centavos)' AS problema,
       printf('esperado=%d/%d/%d dim=%d/%d/%d',
              e.clientes, e.pedidos, e.centavos, d.clientes, d.pedidos, d.centavos) AS detalhe
FROM totais_esperados e, totais_dim d
WHERE e.clientes <> d.clientes OR e.pedidos <> d.pedidos OR e.centavos <> d.centavos

UNION ALL

SELECT 'cliente esperado sem par identico no dim',
       printf('%s %d %d', cliente_id, qtd_pedidos, valor_total_centavos)
FROM (SELECT * FROM por_cliente_esperado EXCEPT SELECT * FROM por_cliente_dim)

UNION ALL

SELECT 'cliente do dim sem par identico no esperado',
       printf('%s %d %d', cliente_id, qtd_pedidos, valor_total_centavos)
FROM (SELECT * FROM por_cliente_dim EXCEPT SELECT * FROM por_cliente_esperado);
