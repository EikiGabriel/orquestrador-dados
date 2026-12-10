-- CA-03,CA-06,CA-10,CA-15,CA-31 / BR-001..004,007,008: fct identica ao resultado esperado do CSV de dev (1005 01:30Z cai em 11-01; 1006 dup conta 1x; 1008 'pago' conta; 1003 vigente CANCELADO fora; 1007 sem CPF conta; 0.10+... exato)
WITH e(dia, q, s) AS (VALUES ('2026-11-01', 3, 6999), ('2026-11-02', 3, 16550))
SELECT 'sobra', dia, qtd_pedidos, valor_total_centavos FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias EXCEPT SELECT dia, q, s FROM e)
UNION ALL
SELECT 'falta', dia, q, s FROM (SELECT dia, q, s FROM e EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias)
UNION ALL
SELECT 'linhas', COUNT(*), NULL, NULL FROM fct_vendas_diarias HAVING COUNT(*) <> 2;
