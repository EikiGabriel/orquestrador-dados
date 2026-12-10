-- BR-002: dia = data civil de criado_em_utc em America/Sao_Paulo (UTC-3 fixo), formato YYYY-MM-DD. 0 linhas = OK.
WITH ult AS (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) AS rn
    FROM raw_pedidos AS r
),
validos AS (
    SELECT * FROM ult WHERE rn = 1 AND UPPER(TRIM(status)) = 'PAGO'
),
esperado AS (
    SELECT DATE(criado_em_utc, '-3 hours') AS dia, COUNT(*) AS q FROM validos GROUP BY 1
)
SELECT 'esperado sem par no fct' AS problema, dia, q
FROM (SELECT dia, q FROM esperado EXCEPT SELECT dia, qtd_pedidos FROM fct_vendas_diarias)
UNION ALL
SELECT 'fct sem par no esperado', dia, qtd_pedidos
FROM (SELECT dia, qtd_pedidos FROM fct_vendas_diarias EXCEPT SELECT dia, q FROM esperado)
UNION ALL
SELECT 'dia do fct fora do formato YYYY-MM-DD', dia, NULL
FROM fct_vendas_diarias
WHERE dia IS NULL
   OR dia NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
   OR DATE(dia) IS NOT dia
UNION ALL
SELECT 'base de vendas com dia diferente do dia BRT', pedido_id, dia
FROM int_vendas_validas
WHERE dia IS NOT DATE(criado_em_utc, '-3 hours');
