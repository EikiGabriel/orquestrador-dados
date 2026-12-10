-- BR-010 / BR-001 / BR-003 / BR-009: multiconjunto (qtd, centavos) por cliente em dim_clientes = recálculo independente por CPF só dígitos a partir da raw (não imprime CPF)
WITH vig AS (
  SELECT DISTINCT TRIM(r.pedido_id) AS pid, r.cliente_cpf, r.status, TRIM(r.valor) AS v
  FROM raw_pedidos r
  WHERE NOT EXISTS (
    SELECT 1 FROM raw_pedidos r2
    WHERE TRIM(r2.pedido_id) = TRIM(r.pedido_id)
      AND r2.atualizado_em_utc > r.atualizado_em_utc
  )
),
ident AS (
  SELECT REPLACE(REPLACE(REPLACE(TRIM(cliente_cpf), '.', ''), '-', ''), ' ', '') AS doc,
         CAST(substr(v, 1, instr(v, '.') - 1) AS INTEGER) * 100
           + CAST(substr(v, instr(v, '.') + 1) AS INTEGER) AS centavos
  FROM vig
  WHERE UPPER(TRIM(status)) = 'PAGO'
    AND COALESCE(REPLACE(REPLACE(REPLACE(TRIM(cliente_cpf), '.', ''), '-', ''), ' ', ''), '') <> ''
),
por_cliente AS (
  SELECT doc, COUNT(*) AS q, SUM(centavos) AS v FROM ident GROUP BY doc
),
esperado AS (
  SELECT q, v, COUNT(*) AS n FROM por_cliente GROUP BY q, v
),
obtido AS (
  SELECT qtd_pedidos AS q, valor_total_centavos AS v, COUNT(*) AS n
  FROM dim_clientes GROUP BY qtd_pedidos, valor_total_centavos
)
SELECT 'esperado_sem_par_na_dim' AS problema, q || '/' || v || ' x' || n AS detalhe
FROM (SELECT q, v, n FROM esperado EXCEPT SELECT q, v, n FROM obtido)
UNION ALL
SELECT 'dim_sem_par_no_esperado', COALESCE(q, '?') || '/' || COALESCE(v, '?') || ' x' || n
FROM (SELECT q, v, n FROM obtido EXCEPT SELECT q, v, n FROM esperado);
