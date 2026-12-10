-- Versão vigente de cada pedido: uma linha por pedido_id.
-- BR-003: vale a versão de maior atualizado_em_utc, escolhida ANTES do filtro de status.
-- Cópias idênticas já foram colapsadas pelo DISTINCT de stg_pedidos. Empate ambíguo
-- (mesmo atualizado_em_utc, conteúdo diferente) é barrado pelo pipeline antes desta etapa
-- (tests/assert_sem_empate_ambiguo_de_versao.sql).
DROP TABLE IF EXISTS int_pedidos_vigentes;

CREATE TABLE int_pedidos_vigentes (
    pedido_id         INTEGER NOT NULL PRIMARY KEY,
    cliente_cpf       TEXT,
    status            TEXT    NOT NULL,
    valor_centavos    INTEGER NOT NULL,
    criado_em_utc     TEXT    NOT NULL,
    atualizado_em_utc TEXT    NOT NULL,
    dia               TEXT    NOT NULL
);

INSERT INTO int_pedidos_vigentes (
    pedido_id, cliente_cpf, status, valor_centavos, criado_em_utc, atualizado_em_utc, dia
)
SELECT pedido_id, cliente_cpf, status, valor_centavos, criado_em_utc, atualizado_em_utc, dia
FROM (
    SELECT
        s.*,
        ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) AS rn
    FROM stg_pedidos AS s
)
WHERE rn = 1;
