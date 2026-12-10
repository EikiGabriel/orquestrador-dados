-- Vendas diárias para o BI: uma linha por dia (America/Sao_Paulo, BR-002).
-- Base: int_vendas_validas (PAGO, versão vigente, deduplicado; inclui pedidos sem CPF, BR-009).
-- Valor em centavos inteiros, soma exata (BR-004/BR-005). Sem CPF (BR-006).
DROP TABLE IF EXISTS fct_vendas_diarias;

CREATE TABLE fct_vendas_diarias (
    dia                  TEXT    NOT NULL PRIMARY KEY,
    qtd_pedidos          INTEGER NOT NULL,
    valor_total_centavos INTEGER NOT NULL
);

INSERT INTO fct_vendas_diarias (dia, qtd_pedidos, valor_total_centavos)
SELECT
    dia,
    COUNT(*),
    SUM(valor_centavos)
FROM int_vendas_validas
GROUP BY dia;
