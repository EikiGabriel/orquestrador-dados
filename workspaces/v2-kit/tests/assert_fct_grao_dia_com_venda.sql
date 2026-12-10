-- PR-5 / BR-001 / BR-002 (ADV-001): fct_vendas_diarias tem 1 linha por dia COM venda.
-- Nenhuma linha com qtd_pedidos <= 0 ou total negativo, nenhum dia sem pedido PAGO na stg
-- (dia = DATE(criado_em_utc, '-3 hours')) e nenhum dia com PAGO faltando na fct.
SELECT 'fct com qtd_pedidos <= 0 ou valor negativo' AS problema, dia
FROM fct_vendas_diarias
WHERE qtd_pedidos IS NULL OR qtd_pedidos <= 0
   OR valor_total_centavos IS NULL OR valor_total_centavos < 0
UNION ALL
SELECT 'dia da fct sem pedido PAGO na stg', f.dia
FROM fct_vendas_diarias f
WHERE NOT EXISTS (
    SELECT 1 FROM stg_pedidos s
    WHERE s.status = 'PAGO' AND DATE(s.criado_em_utc, '-3 hours') = f.dia
)
UNION ALL
SELECT DISTINCT 'dia com pedido PAGO ausente da fct', DATE(s.criado_em_utc, '-3 hours')
FROM stg_pedidos s
WHERE s.status = 'PAGO'
  AND NOT EXISTS (
    SELECT 1 FROM fct_vendas_diarias f WHERE f.dia = DATE(s.criado_em_utc, '-3 hours')
);
