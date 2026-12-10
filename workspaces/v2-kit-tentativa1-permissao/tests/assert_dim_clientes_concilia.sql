-- BR-010 (b): totais e perfil por cliente de dim_clientes batem com os pedidos válidos identificados da origem. 0 linhas = OK.
WITH ult AS (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) AS rn
    FROM raw_pedidos AS r
),
validos AS (
    SELECT * FROM ult WHERE rn = 1 AND UPPER(TRIM(status)) = 'PAGO'
),
ident AS (
    SELECT REPLACE(REPLACE(REPLACE(TRIM(cliente_cpf), '.', ''), '-', ''), ' ', '') AS cpf,
           CAST(ROUND(CAST(valor AS REAL) * 100) AS INTEGER) AS centavos
    FROM validos
    WHERE COALESCE(REPLACE(REPLACE(REPLACE(TRIM(cliente_cpf), '.', ''), '-', ''), ' ', ''), '') <> ''
),
-- perfil (qtd, valor) por cliente: compara cliente a cliente sem precisar do HMAC
esp AS (
    SELECT q, v, COUNT(*) AS n
    FROM (SELECT cpf, COUNT(*) AS q, SUM(centavos) AS v FROM ident GROUP BY cpf)
    GROUP BY q, v
),
dim AS (
    SELECT qtd_pedidos AS q, valor_total_centavos AS v, COUNT(*) AS n
    FROM dim_clientes GROUP BY qtd_pedidos, valor_total_centavos
)
SELECT 'b: totais divergem' AS problema, NULL AS q, NULL AS v, NULL AS n
WHERE (SELECT COUNT(DISTINCT cpf) FROM ident) <> (SELECT COUNT(*) FROM dim_clientes)
   OR (SELECT COUNT(*) FROM ident) <> (SELECT COALESCE(SUM(qtd_pedidos), 0) FROM dim_clientes)
   OR (SELECT COALESCE(SUM(centavos), 0) FROM ident) <> (SELECT COALESCE(SUM(valor_total_centavos), 0) FROM dim_clientes)
UNION ALL
SELECT 'perfil esperado sem par em dim_clientes', q, v, n FROM (SELECT q, v, n FROM esp EXCEPT SELECT q, v, n FROM dim)
UNION ALL
SELECT 'perfil de dim_clientes sem par no esperado', q, v, n FROM (SELECT q, v, n FROM dim EXCEPT SELECT q, v, n FROM esp);
