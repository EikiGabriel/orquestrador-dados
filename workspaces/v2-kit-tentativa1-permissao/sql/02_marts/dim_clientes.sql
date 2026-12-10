-- Clientes para o CRM: uma linha por cliente identificado com >= 1 pedido pago (BR-010).
-- cliente_id = HMAC-SHA256(SALT_CLIENTE_ID, CPF só dígitos) em hex minúsculo (BR-007).
-- cliente_id_hmac() é registrada pelo scripts/run_pipeline.py (SQLite não tem HMAC);
-- este arquivo só roda pelo pipeline. Sem CPF na saída (BR-006).
-- Pedidos sem CPF ficam fora (BR-009). Recorrente = 2+ pedidos pagos, sem janela (BR-010, PREMISSA).
DROP TABLE IF EXISTS dim_clientes;

CREATE TABLE dim_clientes (
    cliente_id           TEXT    NOT NULL PRIMARY KEY,
    qtd_pedidos          INTEGER NOT NULL,
    valor_total_centavos INTEGER NOT NULL,
    cliente_recorrente   INTEGER NOT NULL CHECK (cliente_recorrente IN (0, 1))
);

INSERT INTO dim_clientes (cliente_id, qtd_pedidos, valor_total_centavos, cliente_recorrente)
SELECT
    cliente_id_hmac(cliente_cpf),
    COUNT(*),
    SUM(valor_centavos),
    CASE WHEN COUNT(*) >= 2 THEN 1 ELSE 0 END
FROM int_vendas_validas
WHERE cliente_cpf IS NOT NULL
GROUP BY cliente_cpf;
