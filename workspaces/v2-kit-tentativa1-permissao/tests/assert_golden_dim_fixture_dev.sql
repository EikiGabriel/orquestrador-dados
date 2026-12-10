-- BR-010 / BR-009 (CA-17): golden de dim_clientes no fixture de dev: 4 clientes, 5 pedidos, 19999 centavos, 1 recorrente com 6989. 0 linhas = OK.
WITH fixture AS (
    SELECT 1 AS ativo
    WHERE (SELECT COUNT(*) FROM raw_pedidos) = 11
      AND (SELECT COUNT(DISTINCT pedido_id) FROM raw_pedidos) = 9
      AND (SELECT MIN(pedido_id) FROM raw_pedidos) = '1001'
      AND (SELECT MAX(pedido_id) FROM raw_pedidos) = '1009'
),
atual AS (
    SELECT COUNT(*) AS clientes,
           SUM(qtd_pedidos) AS pedidos,
           SUM(valor_total_centavos) AS centavos,
           SUM(CASE WHEN qtd_pedidos >= 2 THEN 1 ELSE 0 END) AS recorrentes,
           SUM(CASE WHEN qtd_pedidos >= 2 THEN valor_total_centavos END) AS centavos_recorrentes,
           SUM(cliente_recorrente) AS flag_recorrente
    FROM dim_clientes
)
SELECT *
FROM atual
WHERE EXISTS (SELECT 1 FROM fixture)
  AND NOT (clientes IS 4 AND pedidos IS 5 AND centavos IS 19999
           AND recorrentes IS 1 AND centavos_recorrentes IS 6989 AND flag_recorrente IS 1);
