-- CA-9a / BR-005,BR-006: nenhuma tabela/view fct_/dim_ tem coluna com 'cpf' no nome, e nenhum cliente_id é CPF (cru, trim, só dígitos). Retorna só nome de objeto/coluna, nunca o CPF.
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
)
SELECT 'coluna com cpf em camada de consumo' AS problema, m.name || '.' || p.name AS onde
FROM sqlite_master m, pragma_table_info(m.name) p
WHERE m.type IN ('table', 'view')
  AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
  AND (lower(p.name) LIKE '%cpf%' OR lower(p.name) LIKE '%documento%')
UNION ALL
SELECT DISTINCT 'cliente_id igual a CPF (cru, trim ou digitos)', 'dim_clientes.cliente_id'
FROM dim_clientes d
JOIN raw_pedidos r ON TRIM(COALESCE(r.cliente_cpf, '')) <> ''
JOIN norm n ON n.pedido_id = r.pedido_id AND n.atualizado_em_utc = r.atualizado_em_utc
WHERE d.cliente_id IN (r.cliente_cpf, TRIM(r.cliente_cpf), n.cpf_digitos)
UNION ALL
SELECT DISTINCT 'cliente_id contem os digitos de um CPF', 'dim_clientes.cliente_id'
FROM dim_clientes d JOIN norm n ON n.cpf_digitos <> '' AND length(n.cpf_digitos) >= 6
  AND instr(d.cliente_id, n.cpf_digitos) > 0
  AND d.cliente_id <> hmac_cliente(n.cpf_digitos);
