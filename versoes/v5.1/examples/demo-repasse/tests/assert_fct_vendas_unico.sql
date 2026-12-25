-- Uma linha por seller e dia
SELECT seller_id, dia FROM fct_vendas_seller_diario GROUP BY seller_id, dia HAVING COUNT(*) > 1;
