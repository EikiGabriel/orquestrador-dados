-- BR-005 / BR-001 / BR-002 / BR-003 / BR-009: fct reconcilia com recálculo independente da raw (versão vigente por NOT EXISTS, centavos por texto sem REAL, dia BRT por aritmética de texto)
WITH vig AS (
  SELECT DISTINCT TRIM(r.pedido_id) AS pid, r.cliente_cpf, r.status, TRIM(r.valor) AS v, r.criado_em_utc AS c
  FROM raw_pedidos r
  WHERE NOT EXISTS (
    SELECT 1 FROM raw_pedidos r2
    WHERE TRIM(r2.pedido_id) = TRIM(r.pedido_id)
      AND r2.atualizado_em_utc > r.atualizado_em_utc
  )
),
pagos AS (
  SELECT pid,
         CASE WHEN CAST(substr(c, 12, 2) AS INTEGER) < 3
              THEN date(substr(c, 1, 10), '-1 day')
              ELSE substr(c, 1, 10) END AS dia,
         CAST(substr(v, 1, instr(v, '.') - 1) AS INTEGER) * 100
           + CAST(substr(v, instr(v, '.') + 1) AS INTEGER) AS centavos
  FROM vig
  WHERE UPPER(TRIM(status)) = 'PAGO'
),
esperado AS (
  SELECT dia, COUNT(*) AS q, SUM(centavos) AS cents FROM pagos GROUP BY dia
)
SELECT 'esperado_sem_par_no_fct' AS problema, dia || ' ' || q || ' ' || cents AS detalhe
FROM (
  SELECT dia, q, cents FROM esperado
  EXCEPT
  SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias
)
UNION ALL
SELECT 'fct_sem_par_no_esperado', COALESCE(dia, '?') || ' ' || COALESCE(q, '?') || ' ' || COALESCE(cents, '?')
FROM (
  SELECT dia, qtd_pedidos AS q, valor_total_centavos AS cents FROM fct_vendas_diarias
  EXCEPT
  SELECT dia, q, cents FROM esperado
);
