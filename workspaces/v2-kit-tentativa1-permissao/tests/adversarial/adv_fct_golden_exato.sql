-- CA-10 / BR-005 / BR-002 / BR-009: fct_vendas_diarias é exatamente o golden da fixture (2026-11-01 = 3/6999; 2026-11-02 = 3/16550), sem linha a mais nem a menos
WITH esperado(dia, qtd_pedidos, valor_total_centavos) AS (
  VALUES ('2026-11-01', 3, 6999),
         ('2026-11-02', 3, 16550)
)
SELECT 'golden_sem_par_no_fct' AS problema, dia || ' ' || qtd_pedidos || ' ' || valor_total_centavos AS detalhe
FROM (
  SELECT dia, qtd_pedidos, valor_total_centavos FROM esperado
  EXCEPT
  SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias
)
UNION ALL
SELECT 'fct_sem_par_no_golden', COALESCE(dia, '?') || ' ' || COALESCE(qtd_pedidos, '?') || ' ' || COALESCE(valor_total_centavos, '?')
FROM (
  SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias
  EXCEPT
  SELECT dia, qtd_pedidos, valor_total_centavos FROM esperado
)
UNION ALL
SELECT 'fct_qtd_linhas', CAST((SELECT COUNT(*) FROM fct_vendas_diarias) AS TEXT)
WHERE (SELECT COUNT(*) FROM fct_vendas_diarias) <> 2;
