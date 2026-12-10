-- CA-17 / BR-010 / BR-009 / BR-001 / BR-003: dim_clientes = golden da fixture: 4 clientes (2/6989, 1/10, 1/12000, 1/1000), 5 pedidos, 19999 centavos, 1 recorrente
WITH esperado(q, v) AS (
  VALUES (2, 6989), (1, 10), (1, 12000), (1, 1000)
),
obtido AS (
  SELECT qtd_pedidos AS q, valor_total_centavos AS v FROM dim_clientes
)
SELECT 'golden_sem_par_na_dim' AS problema, q || '/' || v AS detalhe
FROM (SELECT q, v FROM esperado EXCEPT SELECT q, v FROM obtido)
UNION ALL
SELECT 'dim_sem_par_no_golden', COALESCE(q, '?') || '/' || COALESCE(v, '?')
FROM (SELECT q, v FROM obtido EXCEPT SELECT q, v FROM esperado)
UNION ALL
SELECT 'dim_qtd_linhas', CAST((SELECT COUNT(*) FROM dim_clientes) AS TEXT)
WHERE (SELECT COUNT(*) FROM dim_clientes) <> 4
UNION ALL
SELECT 'dim_soma_pedidos', CAST((SELECT SUM(qtd_pedidos) FROM dim_clientes) AS TEXT)
WHERE (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM dim_clientes) <> 5
UNION ALL
SELECT 'dim_soma_centavos', CAST((SELECT SUM(valor_total_centavos) FROM dim_clientes) AS TEXT)
WHERE (SELECT COALESCE(SUM(valor_total_centavos), 0) FROM dim_clientes) <> 19999
UNION ALL
SELECT 'dim_recorrentes', CAST((SELECT COUNT(*) FROM dim_clientes WHERE qtd_pedidos >= 2) AS TEXT)
WHERE (SELECT COUNT(*) FROM dim_clientes WHERE qtd_pedidos >= 2) <> 1
   OR (SELECT COALESCE(SUM(valor_total_centavos), -1) FROM dim_clientes WHERE qtd_pedidos >= 2) <> 6989;
