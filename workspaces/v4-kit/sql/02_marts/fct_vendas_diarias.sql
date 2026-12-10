-- Vendas diárias para o BI: só pedidos PAGO vigentes, com ou sem cliente (BR-001, BR-008).
DROP TABLE IF EXISTS fct_vendas_diarias;
CREATE TABLE fct_vendas_diarias (
    dia                  TEXT    NOT NULL PRIMARY KEY,
    qtd_pedidos          INTEGER NOT NULL,
    valor_total_centavos INTEGER NOT NULL
);

INSERT INTO fct_vendas_diarias
SELECT dia_venda, COUNT(*), SUM(valor_centavos)
FROM stg_pedidos
WHERE status = 'PAGO'
GROUP BY dia_venda;
