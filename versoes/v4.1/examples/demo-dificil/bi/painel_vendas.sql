-- Consulta do painel do diretor (mantida pelo time de BI, fora do pipeline).
-- Lê o mart diretamente; valor_total em reais.
SELECT dia, qtd_pedidos, valor_total
FROM fct_vendas_diarias
ORDER BY dia;
