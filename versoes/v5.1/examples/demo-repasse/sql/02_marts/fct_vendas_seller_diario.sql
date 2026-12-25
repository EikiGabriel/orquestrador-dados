-- Vendas por seller e dia. Consumido pelo painel (bi/painel_sellers.sql)
-- e pela exportação mensal do financeiro (scripts/exportar_financeiro.py).
DROP TABLE IF EXISTS fct_vendas_seller_diario;
CREATE TABLE fct_vendas_seller_diario AS
SELECT
    seller_id,
    date(criado_em_utc)  AS dia,
    COUNT(*)             AS qtd_vendas,
    SUM(valor_bruto)     AS valor_liquido
FROM stg_vendas
WHERE status = 'APROVADA'
GROUP BY seller_id, date(criado_em_utc);
