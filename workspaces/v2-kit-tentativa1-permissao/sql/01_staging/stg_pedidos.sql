-- Staging de pedidos: limpeza e tipagem, uma linha por linha distinta de raw_pedidos.
-- Executado pelo scripts/run_pipeline.py dentro de uma transação única com os demais .sql.
DROP TABLE IF EXISTS stg_pedidos;

CREATE TABLE stg_pedidos (
    pedido_id         INTEGER NOT NULL,
    cliente_cpf       TEXT,             -- só dígitos; NULL se vazio (BR-009). Não sai da camada interna (BR-006).
    status            TEXT    NOT NULL, -- TRIM + UPPER (BR-001)
    valor_centavos    INTEGER NOT NULL, -- dinheiro exato em centavos, sem ponto flutuante (BR-004)
    criado_em_utc     TEXT    NOT NULL,
    atualizado_em_utc TEXT    NOT NULL,
    dia               TEXT    NOT NULL  -- 'YYYY-MM-DD' em America/Sao_Paulo (BR-002)
);

INSERT INTO stg_pedidos (
    pedido_id, cliente_cpf, status, valor_centavos, criado_em_utc, atualizado_em_utc, dia
)
SELECT DISTINCT
    CAST(TRIM(pedido_id) AS INTEGER),
    NULLIF(REPLACE(REPLACE(REPLACE(TRIM(COALESCE(cliente_cpf, '')), '.', ''), '-', ''), ' ', ''), ''),
    UPPER(TRIM(status)),
    -- BR-004: converte o texto 'R.CC' para centavos por aritmética inteira, sem REAL.
    -- Fora do formato (2 casas exatas) vira NULL e a restrição NOT NULL derruba a carga:
    -- nada é arredondado em silêncio. O pipeline já barra isso antes (tests/assert_raw_valor_duas_casas.sql).
    CASE
        WHEN TRIM(valor) GLOB '[0-9]*.[0-9][0-9]'
         AND TRIM(valor) NOT GLOB '*[^0-9.]*'
         AND length(TRIM(valor)) - length(REPLACE(TRIM(valor), '.', '')) = 1
        THEN CAST(substr(TRIM(valor), 1, instr(TRIM(valor), '.') - 1) AS INTEGER) * 100
           + CAST(substr(TRIM(valor), instr(TRIM(valor), '.') + 1) AS INTEGER)
    END,
    criado_em_utc,
    atualizado_em_utc,
    -- BR-002: dia civil em America/Sao_Paulo, tratado como UTC-3 fixo (sem horário de verão).
    DATE(criado_em_utc, '-3 hours')
FROM raw_pedidos;
