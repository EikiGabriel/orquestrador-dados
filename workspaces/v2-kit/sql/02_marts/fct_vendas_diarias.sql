-- Vendas diárias para o BI. Grão: 1 linha por dia com ao menos uma venda (PR-5).
-- Fonte: stg_pedidos (já na última versão do pedido, BR-003, e com status normalizado, BR-009).
DROP TABLE IF EXISTS fct_vendas_diarias;

CREATE TABLE fct_vendas_diarias (
    dia                  TEXT    NOT NULL PRIMARY KEY,  -- 'YYYY-MM-DD' no horário de Brasília
    qtd_pedidos          INTEGER NOT NULL,
    valor_total_centavos INTEGER NOT NULL,              -- fonte da verdade (BR-004)
    valor_total          TEXT    NOT NULL               -- compat BI: decimal exato 'R.CC' derivado dos centavos
);

INSERT INTO fct_vendas_diarias (dia, qtd_pedidos, valor_total_centavos, valor_total)
SELECT
    dia,
    qtd_pedidos,
    valor_total_centavos,
    printf('%d.%02d', valor_total_centavos / 100, valor_total_centavos % 100)
FROM (
    SELECT
        -- BR-002: dia = data de CRIAÇÃO convertida de UTC para UTC-3 fixo (sem horário de verão).
        DATE(criado_em_utc, '-3 hours') AS dia,
        COUNT(*)                         AS qtd_pedidos,
        SUM(valor_centavos)              AS valor_total_centavos  -- BR-007 (provisório): valor como veio do ERP
    FROM stg_pedidos
    WHERE status = 'PAGO'  -- BR-001: só pago é venda; BR-008: inclui pedidos sem CPF
    GROUP BY DATE(criado_em_utc, '-3 hours')
);
