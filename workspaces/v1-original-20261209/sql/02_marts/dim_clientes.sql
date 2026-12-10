-- Clientes para o time de CRM.
-- Grão: 1 linha por cliente identificado (cliente_id). Sem CPF (BR-009).
-- Depende de funções registradas na conexão por scripts/run_pipeline.py:
--   so_digitos(texto)          -> só os dígitos 0-9 (D-4)
--   cliente_id_hash(digitos)   -> HMAC-SHA256 hex, chave = salt, mensagem = CPF só dígitos
--                                 (BR-010, D-2'). O salt vem de SALT_CLIENTE_ID e nunca
--                                 aparece neste SQL.
DROP TABLE IF EXISTS dim_clientes;

CREATE TABLE dim_clientes (
    cliente_id            TEXT    NOT NULL PRIMARY KEY,  -- hex minúsculo, 64 caracteres
    qtd_pedidos           INTEGER NOT NULL,
    valor_total_centavos  INTEGER NOT NULL,
    valor_total           TEXT    NOT NULL,              -- reais, 'N.NN'
    recorrente            INTEGER NOT NULL               -- 1 se qtd_pedidos >= 2 (BR-013, PREMISSA)
);

INSERT INTO dim_clientes (cliente_id, qtd_pedidos, valor_total_centavos, valor_total, recorrente)
WITH pedidos_validos_identificados AS (
    -- BR-012: só pedidos válidos (última versão PAGO) com cliente identificado.
    -- BR-011 / D-4: CPF vazio após manter só dígitos = sem cliente, fica fora do dim.
    SELECT
        so_digitos(cliente_cpf) AS cpf_digitos,
        valor_centavos
    FROM stg_pedidos
    WHERE status = 'PAGO'
      AND so_digitos(cliente_cpf) <> ''
),

totais_por_cpf AS (
    SELECT
        cpf_digitos,
        COUNT(*)            AS qtd_pedidos,
        SUM(valor_centavos) AS valor_total_centavos
    FROM pedidos_validos_identificados
    GROUP BY cpf_digitos
)

SELECT
    cliente_id_hash(cpf_digitos)                                              AS cliente_id,
    qtd_pedidos,
    valor_total_centavos,
    printf('%d.%02d', valor_total_centavos / 100, valor_total_centavos % 100) AS valor_total,
    CASE WHEN qtd_pedidos >= 2 THEN 1 ELSE 0 END                              AS recorrente
FROM totais_por_cpf;
