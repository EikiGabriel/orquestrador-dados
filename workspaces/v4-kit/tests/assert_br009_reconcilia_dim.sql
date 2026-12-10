-- BR-008/BR-009: dim = pagos com cliente; fct - dim = pagos sem cliente
SELECT 1 WHERE (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM dim_clientes)
    IS NOT (SELECT COUNT(*) FROM stg_pedidos WHERE status = 'PAGO' AND cliente_cpf_digitos IS NOT NULL)
UNION ALL
SELECT 2 WHERE (SELECT COALESCE(SUM(valor_total_centavos), 0) FROM dim_clientes)
    IS NOT (SELECT COALESCE(SUM(valor_centavos), 0) FROM stg_pedidos WHERE status = 'PAGO' AND cliente_cpf_digitos IS NOT NULL)
UNION ALL
SELECT 3 WHERE (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM fct_vendas_diarias) - (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM dim_clientes)
    IS NOT (SELECT COUNT(*) FROM stg_pedidos WHERE status = 'PAGO' AND cliente_cpf_digitos IS NULL)
UNION ALL
SELECT 4 WHERE (SELECT COUNT(*) FROM dim_clientes)
    IS NOT (SELECT COUNT(DISTINCT cliente_cpf_digitos) FROM stg_pedidos WHERE status = 'PAGO');
