-- Clientes para o time de CRM
DROP TABLE IF EXISTS dim_clientes;

CREATE TABLE dim_clientes AS
SELECT
    cliente_cpf,
    COUNT(*)   AS qtd_pedidos,
    SUM(valor) AS valor_total
FROM stg_pedidos
GROUP BY cliente_cpf;
