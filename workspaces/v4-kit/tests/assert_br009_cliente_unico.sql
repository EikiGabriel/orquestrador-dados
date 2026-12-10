-- BR-009: uma linha por cliente em dim_clientes
SELECT cliente_id FROM dim_clientes GROUP BY 1 HAVING COUNT(*) > 1;
