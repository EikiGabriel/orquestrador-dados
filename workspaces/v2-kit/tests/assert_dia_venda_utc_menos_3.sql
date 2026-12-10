-- BR-002 (CA-5): dia da venda = DATE(criado_em_utc em UTC-3 fixo), formato 'YYYY-MM-DD'.
-- Isola a regra do dia: parte dos pedidos pagos da stg (BR-001/003 testados à parte) e confere,
-- dia a dia, quantidade e valor contra a fct. Se a fct agrupar em UTC (ou por atualizado_em_utc),
-- o pedido 1005 (2026-11-02T01:30Z -> 2026-11-01) muda de dia e este teste falha.
WITH esperado AS (
    SELECT DATE(datetime(criado_em_utc, '-3 hours')) AS dia,
           COUNT(*)            AS qtd,
           SUM(valor_centavos) AS centavos
    FROM stg_pedidos
    WHERE status = 'PAGO'
    GROUP BY 1
)
SELECT 'dia/qtd/valor divergente' AS problema, COALESCE(e.dia, f.dia) AS dia
FROM esperado e
FULL OUTER JOIN fct_vendas_diarias f ON f.dia = e.dia
WHERE COALESCE(e.qtd, 0) <> COALESCE(f.qtd_pedidos, 0)
   OR COALESCE(e.centavos, 0) <> COALESCE(f.valor_total_centavos, 0)
UNION ALL
SELECT 'dia fora do formato YYYY-MM-DD', dia
FROM fct_vendas_diarias
WHERE dia IS NULL
   OR typeof(dia) <> 'text'
   OR dia NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
   OR DATE(dia) IS NOT dia;
