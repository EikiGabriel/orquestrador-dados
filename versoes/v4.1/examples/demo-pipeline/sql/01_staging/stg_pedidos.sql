-- Staging de pedidos: tipagem básica
DROP TABLE IF EXISTS stg_pedidos;

CREATE TABLE stg_pedidos AS
SELECT
    CAST(pedido_id AS INTEGER) AS pedido_id,
    cliente_cpf,
    status,
    CAST(valor AS REAL)        AS valor,
    criado_em_utc,
    atualizado_em_utc
FROM raw_pedidos;
