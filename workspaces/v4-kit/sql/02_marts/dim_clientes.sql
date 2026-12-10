-- Clientes para o CRM: uma linha por cliente identificado, só pedidos PAGO vigentes (BR-009).
-- Sem CPF: cliente_id = HMAC-SHA256(SALT_CLIENTE_ID, CPF só dígitos) (BR-005, BR-006).
DROP TABLE IF EXISTS dim_clientes;
CREATE TABLE dim_clientes (
    cliente_id           TEXT    NOT NULL PRIMARY KEY,
    qtd_pedidos          INTEGER NOT NULL,
    valor_total_centavos INTEGER NOT NULL,
    recorrente           INTEGER NOT NULL CHECK (recorrente IN (0, 1))  -- BR-010 (PREMISSA): 2+ pedidos pagos
);

INSERT INTO dim_clientes
SELECT
    hmac_cliente(cliente_cpf_digitos),
    COUNT(*),
    SUM(valor_centavos),
    CASE WHEN COUNT(*) >= 2 THEN 1 ELSE 0 END
FROM stg_pedidos
WHERE status = 'PAGO' AND cliente_cpf_digitos IS NOT NULL
GROUP BY cliente_cpf_digitos;
