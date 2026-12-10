-- CA-4/CA-5/CA-6/CA-7a/CA-11 / BR-001,002,003,004,007,008,009: fct_vendas_diarias bate (qtd e centavos, exato) com recálculo independente a partir de raw_pedidos.
-- Caminho independente: centavos por texto (sem REAL), CPF só dígitos por varredura de caracteres, última versão, status UPPER(TRIM), dia = criado_em_utc - 3h.
-- Ao falhar retorna só dia e números (nunca CPF).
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
esperado AS (SELECT dia, COUNT(*) AS qtd, SUM(valor_centavos) AS centavos FROM pagos GROUP BY dia)
SELECT 'fct diverge do recalculo a partir do raw' AS problema,
       COALESCE(e.dia, f.dia) AS dia,
       e.qtd AS qtd_esperada, f.qtd_pedidos AS qtd_fct,
       e.centavos AS centavos_esperados, f.valor_total_centavos AS centavos_fct
FROM esperado e
FULL OUTER JOIN fct_vendas_diarias f ON f.dia = e.dia
WHERE COALESCE(e.qtd, 0) <> COALESCE(f.qtd_pedidos, 0)
   OR COALESCE(e.centavos, 0) <> COALESCE(f.valor_total_centavos, 0);
