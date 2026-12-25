-- O mart precisa ter pelo menos um dia
SELECT 'vazia' AS problema WHERE (SELECT COUNT(*) FROM fct_vendas_diarias) = 0;
