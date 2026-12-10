-- Staging de pedidos (camada restrita: contém CPF; BR-005).
-- Lê a view temporária de sql/00_normalizacao, já validada pelo pipeline.

DROP TABLE IF EXISTS stg_pedidos;
CREATE TABLE stg_pedidos (
    pedido_id           INTEGER NOT NULL PRIMARY KEY,
    cliente_cpf_digitos TEXT,
    status              TEXT    NOT NULL,
    valor_centavos      INTEGER NOT NULL,
    criado_em_utc       TEXT    NOT NULL,
    atualizado_em_utc   TEXT    NOT NULL,
    dia_venda           TEXT    NOT NULL
);

-- BR-003: versão vigente = maior atualizado_em_utc (comparado como instante).
-- Empate com conteúdo diferente já foi rejeitado pelo pipeline (BR-011); a PRIMARY KEY é a última barreira.
INSERT INTO stg_pedidos
SELECT
    n.pedido_id,
    n.cliente_cpf_digitos,
    n.status,
    n.valor_centavos,
    n.criado_em_utc,
    n.atualizado_em_utc,
    DATE(n.criado_em_utc, '-3 hours')  -- BR-002: Brasília UTC-3 fixo, sem horário de verão
FROM pedidos_normalizados n
WHERE julianday(n.atualizado_em_utc) = (
    SELECT MAX(julianday(v.atualizado_em_utc))
    FROM pedidos_normalizados v
    WHERE v.pedido_id = n.pedido_id
);
