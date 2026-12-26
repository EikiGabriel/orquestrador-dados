-- uma linha por transportadora e dia
SELECT transportadora_id, dia, COUNT(*) AS n
FROM ${catalogo}.entregas_gold.fct_entregas_diarias
GROUP BY transportadora_id, dia
HAVING COUNT(*) > 1
