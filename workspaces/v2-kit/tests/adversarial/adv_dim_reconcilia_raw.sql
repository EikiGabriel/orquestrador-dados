-- CA-10/CA-13 / BR-006,BR-010,BR-008,PR-3,PR-4: dim_clientes = recálculo independente (só pagos, última versão, CPF identificado) agrupado por hmac_cliente(dígitos), diferença zero nos dois sentidos.
-- Linha na dim sem pedido pago correspondente (inclusive com qtd 0) também falha. Retorna só o cliente_id (hash), nunca CPF.
WITH RECURSIVE
cpfs AS (SELECT DISTINCT COALESCE(cliente_cpf, '') AS cpf FROM raw_pedidos),
chars(cpf, i, ch) AS (
  SELECT cpf, 1, substr(cpf, 1, 1) FROM cpfs WHERE length(cpf) > 0
  UNION ALL
  SELECT cpf, i + 1, substr(cpf, i + 1, 1) FROM chars WHERE i < length(cpf)
),
dig AS (SELECT cpf, group_concat(ch, '' ORDER BY i) AS d FROM chars WHERE ch GLOB '[0-9]' GROUP BY cpf),
norm AS (
  SELECT r.pedido_id,
         UPPER(TRIM(r.status))                          AS status,
         CAST(REPLACE(r.valor, '.', '') AS INTEGER)     AS valor_centavos, -- exato p/ formato ^[0-9]+\.[0-9]{2}$ (adv_raw_valor_formato garante)
         COALESCE(d.d, '')                               AS cpf_digitos,
         r.criado_em_utc, r.atualizado_em_utc
  FROM raw_pedidos r LEFT JOIN dig d ON d.cpf = COALESCE(r.cliente_cpf, '')
),
ultima_versao AS (
  SELECT DISTINCT pedido_id, status, valor_centavos, cpf_digitos, criado_em_utc, atualizado_em_utc
  FROM norm n
  WHERE atualizado_em_utc = (SELECT MAX(atualizado_em_utc) FROM norm m WHERE m.pedido_id = n.pedido_id)
),
pagos AS (SELECT *, date(criado_em_utc, '-3 hours') AS dia FROM ultima_versao WHERE status = 'PAGO'),
esperado AS (
  SELECT hmac_cliente(cpf_digitos) AS cliente_id, COUNT(*) AS qtd, SUM(valor_centavos) AS centavos
  FROM pagos WHERE cpf_digitos <> '' GROUP BY 1
)
SELECT 'dim_clientes diverge do recalculo' AS problema,
       CASE WHEN length(COALESCE(e.cliente_id, d.cliente_id)) = 64 AND COALESCE(e.cliente_id, d.cliente_id) NOT GLOB '*[^0-9a-f]*' THEN COALESCE(e.cliente_id, d.cliente_id) ELSE '<cliente_id fora do formato: ocultado>' END AS cliente_id,
       e.qtd AS qtd_esperada, d.qtd_pedidos AS qtd_dim,
       e.centavos AS centavos_esperados, d.valor_total_centavos AS centavos_dim
FROM esperado e
FULL OUTER JOIN dim_clientes d ON d.cliente_id = e.cliente_id
WHERE e.cliente_id IS NULL OR d.cliente_id IS NULL
   OR e.qtd <> d.qtd_pedidos OR e.centavos <> d.valor_total_centavos;
