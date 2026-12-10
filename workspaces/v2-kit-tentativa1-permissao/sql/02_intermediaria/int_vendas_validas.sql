-- Base de vendas: uma linha por pedido válido (D2 do plano).
-- BR-001: só status normalizado PAGO da versão vigente (BR-003) é venda.
-- BR-009: pedidos sem CPF continuam aqui e entram no fct.
-- Contém CPF (só dígitos): camada interna, NÃO é consumo (sem prefixo fct_/dim_, BR-006).
DROP TABLE IF EXISTS int_vendas_validas;

CREATE TABLE int_vendas_validas (
    pedido_id         INTEGER NOT NULL PRIMARY KEY,
    cliente_cpf       TEXT,
    status            TEXT    NOT NULL,
    valor_centavos    INTEGER NOT NULL,
    criado_em_utc     TEXT    NOT NULL,
    atualizado_em_utc TEXT    NOT NULL,
    dia               TEXT    NOT NULL
);

INSERT INTO int_vendas_validas (
    pedido_id, cliente_cpf, status, valor_centavos, criado_em_utc, atualizado_em_utc, dia
)
SELECT pedido_id, cliente_cpf, status, valor_centavos, criado_em_utc, atualizado_em_utc, dia
FROM int_pedidos_vigentes
WHERE status = 'PAGO';
