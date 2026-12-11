-- Vendas diárias para o BI
DROP TABLE IF EXISTS fct_vendas_diarias;

CREATE TABLE fct_vendas_diarias AS
SELECT
    DATE(criado_em_utc) AS dia,
    COUNT(*)            AS qtd_pedidos,
    SUM(valor)          AS valor_total
FROM stg_pedidos
WHERE status <> 'CANCELADO'
GROUP BY DATE(criado_em_utc);
