DROP TABLE IF EXISTS stg_vendas;
CREATE TABLE stg_vendas AS
SELECT
    venda_id,
    seller_id,
    cliente_cpf,
    CAST(valor_bruto AS REAL) AS valor_bruto,
    moeda,
    status,
    criado_em_utc
FROM raw_vendas;
