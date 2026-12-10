-- BR-001 / BR-002 / BR-004 / BR-007 / CA-8: stg_pedidos = uma linha por linha distinta da raw; status TRIM+UPPER; centavos INTEGER exatos; dia BRT (UTC-3); CPF só dígitos em TEXT (preserva zero à esquerda) ou NULL
WITH r AS (
  SELECT DISTINCT
         CAST(pedido_id AS INTEGER) AS pid,
         UPPER(TRIM(status)) AS status,
         CAST(substr(TRIM(valor), 1, instr(TRIM(valor), '.') - 1) AS INTEGER) * 100
           + CAST(substr(TRIM(valor), instr(TRIM(valor), '.') + 1) AS INTEGER) AS centavos,
         criado_em_utc AS c,
         atualizado_em_utc AS a,
         CASE WHEN CAST(substr(criado_em_utc, 12, 2) AS INTEGER) < 3
              THEN date(substr(criado_em_utc, 1, 10), '-1 day')
              ELSE substr(criado_em_utc, 1, 10) END AS dia
  FROM raw_pedidos
),
s AS (
  SELECT CAST(pedido_id AS INTEGER) AS pid, status, valor_centavos AS centavos,
         criado_em_utc AS c, atualizado_em_utc AS a, dia
  FROM stg_pedidos
)
SELECT 'stg_faltando_ou_diferente' AS problema, pid || ' ' || status || ' ' || a AS detalhe
FROM (SELECT * FROM r EXCEPT SELECT * FROM s)
UNION ALL
SELECT 'stg_sobrando', COALESCE(pid, '?') || ' ' || COALESCE(status, '?') || ' ' || COALESCE(a, '?')
FROM (SELECT * FROM s EXCEPT SELECT * FROM r)
UNION ALL
SELECT 'stg_qtd_linhas', CAST((SELECT COUNT(*) FROM stg_pedidos) AS TEXT)
WHERE (SELECT COUNT(*) FROM stg_pedidos) <> (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM raw_pedidos))
UNION ALL
SELECT 'stg_valor_nao_inteiro', CAST(pedido_id AS TEXT)
FROM stg_pedidos WHERE typeof(valor_centavos) <> 'integer'
UNION ALL
SELECT 'stg_cpf_fora_do_contrato', CAST(pedido_id AS TEXT)
FROM stg_pedidos
WHERE cliente_cpf IS NOT NULL
  AND (typeof(cliente_cpf) <> 'text' OR cliente_cpf = '' OR cliente_cpf GLOB '*[^0-9]*')
UNION ALL
SELECT 'stg_cpf_diverge_da_raw', CAST(s2.pedido_id AS TEXT)
FROM stg_pedidos s2
JOIN raw_pedidos r2
  ON CAST(r2.pedido_id AS INTEGER) = CAST(s2.pedido_id AS INTEGER)
 AND r2.atualizado_em_utc = s2.atualizado_em_utc
WHERE COALESCE(CAST(s2.cliente_cpf AS TEXT), '')
   <> COALESCE(REPLACE(REPLACE(REPLACE(TRIM(r2.cliente_cpf), '.', ''), '-', ''), ' ', ''), '');
