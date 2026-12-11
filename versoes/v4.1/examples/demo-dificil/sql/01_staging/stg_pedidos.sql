DROP TABLE IF EXISTS stg_pedidos;
CREATE TABLE stg_pedidos AS
SELECT
    pedido_id,
    cliente_cpf,
    status,
    CAST(valor_total AS REAL) AS valor_total,
    criado_em_utc
FROM raw_pedidos;
