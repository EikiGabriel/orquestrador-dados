-- BR-004 (CA-7a), com BR-007 provisório (valor como veio) e BR-008 (sem CPF também conta):
-- total do dia na fct = soma exata, em centavos, dos pedidos pagos (última versão) do dia,
-- recalculada do raw por conversão de texto (independe da stg). Também confere que a coluna
-- de compatibilidade valor_total (TEXT) é exatamente os centavos formatados 'R.CC'.
WITH norm AS (
    SELECT pedido_id,
           UPPER(TRIM(status)) AS status,
           CAST(substr(valor, 1, instr(valor, '.') - 1) AS INTEGER) * 100
             + CAST(substr(valor, instr(valor, '.') + 1) AS INTEGER) AS valor_centavos,
           criado_em_utc,
           atualizado_em_utc,
           MAX(atualizado_em_utc) OVER (PARTITION BY pedido_id) AS max_atualizado
    FROM raw_pedidos
),
ultima_versao AS (
    SELECT DISTINCT pedido_id, status, valor_centavos, criado_em_utc
    FROM norm
    WHERE atualizado_em_utc = max_atualizado
),
pagos AS (
    SELECT valor_centavos, DATE(datetime(criado_em_utc, '-3 hours')) AS dia
    FROM ultima_versao
    WHERE status = 'PAGO'
),
esperado AS (SELECT dia, SUM(valor_centavos) AS centavos FROM pagos GROUP BY dia)
SELECT 'total do dia diverge do raw' AS problema, COALESCE(e.dia, f.dia) AS dia,
       e.centavos AS esperado, f.valor_total_centavos AS na_fct
FROM esperado e
FULL OUTER JOIN fct_vendas_diarias f ON f.dia = e.dia
WHERE COALESCE(e.centavos, 0) <> COALESCE(f.valor_total_centavos, 0)
UNION ALL
SELECT 'valor_total (texto) diverge dos centavos', dia, valor_total_centavos, valor_total
FROM fct_vendas_diarias
WHERE valor_total IS NULL
   OR typeof(valor_total) <> 'text'
   OR valor_total <> printf('%d.%02d', valor_total_centavos / 100, valor_total_centavos % 100);
