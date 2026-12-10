-- CA-05,CA-12 / BR-002,004: fct com 1 linha por dia, dia no formato YYYY-MM-DD, qtd >= 1, valores inteiros e nao nulos
SELECT 'dia_dup', dia, COUNT(*) FROM fct_vendas_diarias GROUP BY dia HAVING COUNT(*) > 1
UNION ALL
SELECT 'dia_formato', dia, NULL FROM fct_vendas_diarias WHERE dia IS NULL OR dia NOT GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]-[0-3][0-9]' OR DATE(dia) IS NOT dia
UNION ALL
SELECT 'qtd', dia, qtd_pedidos FROM fct_vendas_diarias WHERE typeof(qtd_pedidos) <> 'integer' OR qtd_pedidos < 1
UNION ALL
SELECT 'valor', dia, valor_total_centavos FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer'
UNION ALL
SELECT 'vazia', NULL, NULL WHERE NOT EXISTS (SELECT 1 FROM fct_vendas_diarias);
