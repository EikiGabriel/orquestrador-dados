-- A tabela de vendas diárias não pode estar vazia
SELECT 'fct_vendas_diarias vazia' AS problema
WHERE (SELECT COUNT(*) FROM fct_vendas_diarias) = 0;
