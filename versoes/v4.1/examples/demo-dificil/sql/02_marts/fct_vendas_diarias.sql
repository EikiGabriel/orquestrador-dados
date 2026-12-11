-- Vendas por dia para o painel do diretor (bi/painel_vendas.sql)
DROP TABLE IF EXISTS fct_vendas_diarias;
CREATE TABLE fct_vendas_diarias AS
SELECT
    date(criado_em_utc)       AS dia,
    COUNT(*)                  AS qtd_pedidos,
    SUM(valor_total)          AS valor_total
FROM stg_pedidos
WHERE status = 'PAGO'
GROUP BY date(criado_em_utc);
