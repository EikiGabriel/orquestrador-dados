-- Unicidade da chave de negócio de fct_vendas_diarias (checklist: toda tabela com
-- chave de negócio tem teste de unicidade). dia também não pode ser nulo.
SELECT 'dia duplicado' AS problema, dia
FROM fct_vendas_diarias
GROUP BY dia
HAVING COUNT(*) > 1

UNION ALL

SELECT 'dia nulo', dia
FROM fct_vendas_diarias
WHERE dia IS NULL;
