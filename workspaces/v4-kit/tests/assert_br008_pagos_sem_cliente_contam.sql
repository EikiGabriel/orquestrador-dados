-- BR-008: todo pedido PAGO (com ou sem cliente) conta em fct_vendas_diarias
SELECT 1 WHERE (SELECT SUM(qtd_pedidos) FROM fct_vendas_diarias)
    IS NOT (SELECT COUNT(*) FROM stg_pedidos WHERE status = 'PAGO');
