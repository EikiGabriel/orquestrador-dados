-- CA-6/CA-12/CA-7 / BR-003,BR-009,BR-004,PR-4: stg_pedidos tem 1 linha por pedido do raw (nenhum descartado/inventado), na última versão, com status UPPER(TRIM), cpf_digitos só dígitos ('' se ausente), valor_centavos INTEGER exato. Retorna só pedido_id.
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
)
SELECT 'stg diverge da ultima versao normalizada do raw' AS problema, COALESCE(u.pedido_id, s.pedido_id) AS pedido_id
FROM ultima_versao u
FULL OUTER JOIN stg_pedidos s ON s.pedido_id = u.pedido_id
WHERE u.pedido_id IS NULL OR s.pedido_id IS NULL
   OR s.status IS NOT u.status
   OR s.valor_centavos IS NOT u.valor_centavos
   OR s.cpf_digitos IS NOT u.cpf_digitos
   OR s.criado_em_utc IS NOT u.criado_em_utc
   OR s.atualizado_em_utc IS NOT u.atualizado_em_utc
UNION ALL
SELECT 'stg com tipo/normalizacao invalida', pedido_id
FROM stg_pedidos
WHERE status IS NOT UPPER(TRIM(status))
   OR cpf_digitos IS NULL OR cpf_digitos GLOB '*[^0-9]*'
   OR typeof(valor_centavos) <> 'integer';
