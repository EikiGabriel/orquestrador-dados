-- Vendas diárias para o BI.
-- Grão: 1 linha por dia da venda.
-- Fuso (BR-003): criado_em_utc está em UTC (origem); o dia da venda é a data civil em
-- America/Sao_Paulo tratada como UTC-3 fixo, sem horário de verão (destino):
-- DATE(criado_em_utc, '-3 hours').
-- Dinheiro (BR-006 / P-2): valor_total_centavos INTEGER é a fonte da verdade;
-- valor_total é TEXT 'N.NN' derivado dos centavos (nunca ponto flutuante).
-- Frete (BR-008, provisória): valor usado como vem do ERP, sem coluna de frete.
DROP TABLE IF EXISTS fct_vendas_diarias;

CREATE TABLE fct_vendas_diarias (
    dia                   TEXT    NOT NULL PRIMARY KEY,  -- AAAA-MM-DD em UTC-3
    qtd_pedidos           INTEGER NOT NULL,
    valor_total_centavos  INTEGER NOT NULL,
    valor_total           TEXT    NOT NULL               -- reais, 'N.NN'
);

INSERT INTO fct_vendas_diarias (dia, qtd_pedidos, valor_total_centavos, valor_total)
WITH pedidos_validos AS (
    -- BR-001: só a última versão (stg_pedidos já tem 1 linha por pedido) com status PAGO.
    -- BR-011: pedido sem CPF entra normalmente.
    SELECT
        pedido_id,
        valor_centavos,
        DATE(criado_em_utc, '-3 hours') AS dia
    FROM stg_pedidos
    WHERE status = 'PAGO'
),

vendas_por_dia AS (
    SELECT
        dia,
        COUNT(*)            AS qtd_pedidos,
        SUM(valor_centavos) AS valor_total_centavos
    FROM pedidos_validos
    GROUP BY dia
)

SELECT
    dia,
    qtd_pedidos,
    valor_total_centavos,
    printf('%d.%02d', valor_total_centavos / 100, valor_total_centavos % 100) AS valor_total
FROM vendas_por_dia;
