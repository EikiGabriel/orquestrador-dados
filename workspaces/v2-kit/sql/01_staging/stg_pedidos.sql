-- Staging de pedidos: normalização + última versão de cada pedido.
-- Grão: 1 linha por pedido_id (quando não há empate conflitante; ver BR-012 abaixo).
-- CPF pode existir aqui (camada do time de dados, PR-6); nunca sai para fct_/dim_ (BR-005).
DROP TABLE IF EXISTS stg_pedidos;

CREATE TABLE stg_pedidos (
    pedido_id         TEXT    NOT NULL,
    cpf_digitos       TEXT    NOT NULL,  -- '' quando o pedido não tem cliente identificado (BR-008)
    status            TEXT    NOT NULL,
    valor_centavos    INTEGER,           -- NULL só se o valor do raw for inválido; o pipeline aborta antes (PR-2)
    criado_em_utc     TEXT    NOT NULL,
    atualizado_em_utc TEXT    NOT NULL
);

INSERT INTO stg_pedidos (pedido_id, cpf_digitos, status, valor_centavos, criado_em_utc, atualizado_em_utc)
WITH RECURSIVE
-- BR-006/PR-4: "CPF só com dígitos" = remover todo caractere fora de 0-9, sem completar nem validar.
cpf_chars (rid, pos, origem, digitos) AS (
    SELECT rowid, 1, COALESCE(cliente_cpf, ''), ''
    FROM raw_pedidos
    UNION ALL
    SELECT rid, pos + 1, origem,
           digitos || CASE WHEN substr(origem, pos, 1) GLOB '[0-9]' THEN substr(origem, pos, 1) ELSE '' END
    FROM cpf_chars
    WHERE pos <= length(origem)
),
cpf AS (
    SELECT rid, digitos FROM cpf_chars WHERE pos = length(origem) + 1
),
norm AS (
    SELECT
        r.pedido_id,
        c.digitos                AS cpf_digitos,
        UPPER(TRIM(r.status))    AS status,  -- BR-009
        -- BR-004: conversão exata por texto (formato garantido por PR-2: dígitos '.' 2 dígitos);
        -- nunca passa por ponto flutuante.
        CASE
            WHEN r.valor GLOB '[0-9]*.[0-9][0-9]'
             AND substr(r.valor, 1, length(r.valor) - 3) NOT GLOB '*[^0-9]*'
             AND length(r.valor) >= 4
            THEN CAST(substr(r.valor, 1, length(r.valor) - 3) AS INTEGER) * 100
               + CAST(substr(r.valor, -2) AS INTEGER)
        END                      AS valor_centavos,
        r.criado_em_utc,
        r.atualizado_em_utc,
        MAX(r.atualizado_em_utc) OVER (PARTITION BY r.pedido_id) AS max_atualizado_em_utc
    FROM raw_pedidos r
    JOIN cpf c ON c.rid = r.rowid
)
-- BR-003: vale a versão de maior atualizado_em_utc; cópias idênticas (após normalização, PR-1)
-- colapsam no DISTINCT. Empate com conteúdo diferente sobra como 2+ linhas do mesmo pedido_id
-- e o run_pipeline.py aborta antes de publicar (BR-012).
SELECT DISTINCT pedido_id, cpf_digitos, status, valor_centavos, criado_em_utc, atualizado_em_utc
FROM norm
WHERE atualizado_em_utc = max_atualizado_em_utc;
