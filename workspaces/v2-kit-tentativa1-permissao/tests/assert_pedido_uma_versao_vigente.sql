-- BR-003 (a/b): uma versão por pedido, a de maior atualizado_em_utc, escolhida antes do filtro de status; cópias contam 1 vez. 0 linhas = OK.
WITH ult AS (
    SELECT r.*, ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) AS rn
    FROM raw_pedidos AS r
),
vig AS (
    SELECT CAST(TRIM(pedido_id) AS INTEGER) AS pedido_id,
           UPPER(TRIM(status)) AS status,
           atualizado_em_utc
    FROM ult
    WHERE rn = 1
)
SELECT 'a: pedido repetido na base de vendas' AS problema, pedido_id
FROM int_vendas_validas GROUP BY pedido_id HAVING COUNT(*) > 1
UNION ALL
SELECT 'a: pedido repetido em int_pedidos_vigentes', pedido_id
FROM int_pedidos_vigentes GROUP BY pedido_id HAVING COUNT(*) > 1
UNION ALL
SELECT 'b: base conta pedido cuja versao mais recente nao e PAGO', b.pedido_id
FROM int_vendas_validas AS b
JOIN vig AS u ON u.pedido_id = b.pedido_id
WHERE u.status <> 'PAGO'
UNION ALL
SELECT 'b: versao vigente diferente da mais recente da origem', pedido_id
FROM (
    SELECT pedido_id, status, atualizado_em_utc FROM int_pedidos_vigentes
    EXCEPT
    SELECT pedido_id, status, atualizado_em_utc FROM vig
)
UNION ALL
SELECT 'b: pedido da origem sem versao vigente', pedido_id
FROM (SELECT pedido_id FROM vig EXCEPT SELECT pedido_id FROM int_pedidos_vigentes);
