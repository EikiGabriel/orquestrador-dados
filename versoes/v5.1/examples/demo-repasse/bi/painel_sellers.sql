-- Painel de sellers (time de BI). Lê o mart diretamente.
SELECT seller_id, dia, qtd_vendas, valor_liquido
FROM fct_vendas_seller_diario
ORDER BY dia, seller_id;
