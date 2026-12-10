-- BR-004: soma geral da fct bate ao centavo com os pagos da staging
SELECT 1 WHERE (SELECT SUM(valor_total_centavos) FROM fct_vendas_diarias)
    IS NOT (SELECT SUM(valor_centavos) FROM stg_pedidos WHERE status = 'PAGO');
