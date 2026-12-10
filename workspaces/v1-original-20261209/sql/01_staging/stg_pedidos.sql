-- Staging de pedidos: 1 linha por pedido_id (última versão), todos os status.
-- Fonte: raw_pedidos (texto, como vem do ERP). Timestamps permanecem em UTC, sem
-- conversão (formato YYYY-MM-DDTHH:MM:SSZ verificado por teste, BR-015).
-- O filtro de status PAGO (BR-001) é aplicado nos marts, não aqui.
-- CPF é permitido nesta camada (restrita ao time de dados, BR-009); os marts não o expõem.
--
-- BR-014 (fail-fast): dado inválido da fonte ABORTA o build. A garantia é estrutural:
--   * pedido_id PRIMARY KEY  -> conflito de versão (BR-005) viola a PK;
--   * valor_centavos NOT NULL -> valor fora do formato N.NN (BR-006) viola o NOT NULL.
-- scripts/run_pipeline.py roda raw + staging + marts numa transação única: qualquer
-- violação faz ROLLBACK e nenhum mart com dado errado é publicado.
DROP TABLE IF EXISTS stg_pedidos;

CREATE TABLE stg_pedidos (
    pedido_id          INTEGER NOT NULL PRIMARY KEY,  -- BR-004/BR-014: conflito aborta o build
    cliente_cpf        TEXT,
    status             TEXT    NOT NULL,
    valor_centavos     INTEGER NOT NULL,     -- BR-006/BR-014: fora do formato N.NN aborta o build
    criado_em_utc      TEXT    NOT NULL,     -- ISO-8601 em UTC, como vem do ERP
    atualizado_em_utc  TEXT    NOT NULL      -- ISO-8601 em UTC, como vem do ERP
);

INSERT INTO stg_pedidos (
    pedido_id, cliente_cpf, status, valor_centavos, criado_em_utc, atualizado_em_utc
)
WITH versoes_normalizadas AS (
    SELECT
        CAST(TRIM(pedido_id) AS INTEGER)  AS pedido_id,
        cliente_cpf,
        UPPER(TRIM(status))               AS status,        -- BR-002
        TRIM(valor)                       AS valor_texto,
        criado_em_utc,
        atualizado_em_utc
    FROM raw_pedidos
),

versoes_com_centavos AS (
    -- BR-006 / P-2: texto 'N.NN' -> centavos INTEGER sem passar por ponto flutuante.
    -- Fora do formato N.NN o CASE devolve NULL, que viola o NOT NULL de
    -- valor_centavos e aborta o build (BR-014). Nada é corrigido em silêncio.
    SELECT
        pedido_id,
        cliente_cpf,
        status,
        CASE
            WHEN length(valor_texto) >= 4
                AND substr(valor_texto, -3, 1) = '.'
                AND substr(valor_texto, 1, length(valor_texto) - 3) NOT GLOB '*[^0-9]*'
                AND substr(valor_texto, -2) NOT GLOB '*[^0-9]*'
                THEN CAST(REPLACE(valor_texto, '.', '') AS INTEGER)
        END AS valor_centavos,
        criado_em_utc,
        atualizado_em_utc
    FROM versoes_normalizadas
),

ultima_versao_por_pedido AS (
    -- BR-004: vale a versão com o maior atualizado_em_utc de cada pedido.
    SELECT
        pedido_id,
        MAX(atualizado_em_utc) AS atualizado_em_utc
    FROM versoes_com_centavos
    GROUP BY pedido_id
)

-- BR-005: DISTINCT colapsa cópias idênticas da última versão (elas NÃO violam a PK).
-- Empate com conteúdo diferente gera 2 linhas com o mesmo pedido_id: a PRIMARY KEY
-- falha, o build aborta com ROLLBACK (BR-014). O teste assert_versao_sem_conflito
-- continua existindo como defesa em profundidade.
SELECT DISTINCT
    v.pedido_id,
    v.cliente_cpf,
    v.status,
    v.valor_centavos,
    v.criado_em_utc,
    v.atualizado_em_utc
FROM versoes_com_centavos AS v
INNER JOIN ultima_versao_por_pedido AS u
    ON  u.pedido_id = v.pedido_id
    AND u.atualizado_em_utc = v.atualizado_em_utc;

-- BR-014 também vale para versões ANTIGAS do raw (que não chegam à staging):
-- conflito numa versão antiga ou valor fora de N.NN numa versão antiga abortam o build.
-- Tabela TEMP (some ao fechar a conexão, nunca é gravada em dev.db), validada pela
-- mesma estrutura: PK (pedido_id, atualizado_em_utc) + valor_centavos NOT NULL.
-- Roda depois do INSERT da staging para que, na última versão, a mensagem de erro
-- cite stg_pedidos.pedido_id / stg_pedidos.valor_centavos.
DROP TABLE IF EXISTS temp.validacao_versoes_raw;

CREATE TEMP TABLE validacao_versoes_raw (
    pedido_id          INTEGER NOT NULL,
    atualizado_em_utc  TEXT    NOT NULL,
    valor_centavos     INTEGER NOT NULL,
    PRIMARY KEY (pedido_id, atualizado_em_utc)
);

INSERT INTO temp.validacao_versoes_raw (pedido_id, atualizado_em_utc, valor_centavos)
-- Sem DISTINCT aqui: versões que diferem só em status/CPF/criação precisam gerar
-- 2 linhas com a mesma PK (conflito). Só as cópias idênticas colapsam (subconsulta).
SELECT
    CAST(TRIM(pedido_id) AS INTEGER),
    atualizado_em_utc,
    CASE
        WHEN length(TRIM(valor)) >= 4
            AND substr(TRIM(valor), -3, 1) = '.'
            AND substr(TRIM(valor), 1, length(TRIM(valor)) - 3) NOT GLOB '*[^0-9]*'
            AND substr(TRIM(valor), -2) NOT GLOB '*[^0-9]*'
            THEN CAST(REPLACE(TRIM(valor), '.', '') AS INTEGER)
    END
FROM (
    -- mesmo conteúdo que define "versão" na BR-005 (status normalizado, valor, CPF, criação)
    SELECT DISTINCT pedido_id, UPPER(TRIM(status)) AS status, valor, cliente_cpf,
                    criado_em_utc, atualizado_em_utc
    FROM raw_pedidos
);

DROP TABLE temp.validacao_versoes_raw;
