-- BR-004 / BR-002 / CA-8 / CA-5: fct com dia texto 'YYYY-MM-DD' válido e único; qtd e centavos INTEGER (nunca REAL), não nulos, qtd > 0
SELECT 'valor_nao_inteiro' AS problema, COALESCE(dia, '?') AS detalhe
FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer'
UNION ALL
SELECT 'qtd_nao_inteira', COALESCE(dia, '?')
FROM fct_vendas_diarias WHERE typeof(qtd_pedidos) <> 'integer'
UNION ALL
SELECT 'dia_fora_do_formato', COALESCE(CAST(dia AS TEXT), '<null>')
FROM fct_vendas_diarias
WHERE typeof(dia) <> 'text'
   OR dia NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
   OR date(dia) IS NULL
   OR date(dia) <> dia
UNION ALL
SELECT 'dia_repetido', dia
FROM fct_vendas_diarias GROUP BY dia HAVING COUNT(*) > 1
UNION ALL
SELECT 'qtd_ou_valor_invalido', COALESCE(dia, '?')
FROM fct_vendas_diarias
WHERE qtd_pedidos IS NULL OR valor_total_centavos IS NULL
   OR qtd_pedidos <= 0 OR valor_total_centavos < 0;
