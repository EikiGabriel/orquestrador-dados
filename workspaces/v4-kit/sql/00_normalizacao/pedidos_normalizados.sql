-- Normalização do raw (camada restrita: contém CPF; BR-005).
-- so_digitos é registrada por scripts/run_pipeline.py.

-- Linhas normalizadas e sem cópias idênticas (BR-001, BR-003, BR-004, BR-009).
-- TEMP: existe só durante a execução; o pipeline valida esta view (BR-011) antes da staging.
DROP VIEW IF EXISTS temp.pedidos_normalizados;
CREATE TEMP VIEW pedidos_normalizados AS
SELECT DISTINCT
    CAST(TRIM(pedido_id) AS INTEGER)                    AS pedido_id,
    NULLIF(so_digitos(cliente_cpf), '')                 AS cliente_cpf_digitos,
    UPPER(TRIM(status))                                 AS status,
    -- formato ^\d+\.\d{2}$ validado na carga: tirar o ponto dá centavos exatos
    CAST(REPLACE(TRIM(valor), '.', '') AS INTEGER)      AS valor_centavos,
    TRIM(criado_em_utc)                                 AS criado_em_utc,
    TRIM(atualizado_em_utc)                             AS atualizado_em_utc
FROM main.raw_pedidos;
