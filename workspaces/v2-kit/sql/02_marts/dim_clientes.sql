-- Clientes para o CRM. Grão: 1 linha por cliente identificado com pedido pago (BR-010, PR-3).
-- Sem CPF em nenhuma forma (BR-005): cliente_id = HMAC-SHA256 com SALT_CLIENTE_ID (BR-006).
-- hmac_cliente() é registrada pelo run_pipeline.py; o salt nunca é gravado no banco.
DROP TABLE IF EXISTS dim_clientes;

CREATE TABLE dim_clientes (
    cliente_id           TEXT    NOT NULL PRIMARY KEY,  -- 64 hex minúsculo
    qtd_pedidos          INTEGER NOT NULL,
    valor_total_centavos INTEGER NOT NULL,
    cliente_recorrente   INTEGER NOT NULL CHECK (cliente_recorrente IN (0, 1))
);

INSERT INTO dim_clientes (cliente_id, qtd_pedidos, valor_total_centavos, cliente_recorrente)
SELECT
    hmac_cliente(cpf_digitos),
    COUNT(*),
    SUM(valor_centavos),
    CASE WHEN COUNT(*) >= 2 THEN 1 ELSE 0 END  -- BR-011 (PREMISSA): 2+ pedidos pagos, sem janela
FROM stg_pedidos
WHERE status = 'PAGO'        -- BR-010: só métricas de pedidos pagos
  AND cpf_digitos <> ''      -- BR-008: pedido sem cliente identificado não gera linha
GROUP BY cpf_digitos;
