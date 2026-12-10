-- BR-010 (CA-13): uma linha por cliente_id na dim_clientes.
SELECT cliente_id, COUNT(*) AS linhas
FROM dim_clientes
GROUP BY cliente_id
HAVING COUNT(*) > 1;
