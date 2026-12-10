-- CA-4 / CA-5 / CA-6 / CA-16 / BR-001 / BR-002 / BR-003 / BR-009: int_vendas_validas = exatamente 6 pedidos (1008 'pago' entra; 1003/1004/1009 fora; 1006 uma vez; 1005 em 11-01; 1007 sem CPF dentro) e o fct agrega a base
WITH esperado(pid, dia, centavos) AS (
  VALUES (1001, '2026-11-01', 1990),
         (1002, '2026-11-01', 10),
         (1005, '2026-11-01', 4999),
         (1006, '2026-11-02', 12000),
         (1007, '2026-11-02', 3550),
         (1008, '2026-11-02', 1000)
),
o AS (
  SELECT CAST(pedido_id AS INTEGER) AS pid, dia, valor_centavos AS centavos FROM int_vendas_validas
)
SELECT 'base_faltando_ou_diferente' AS problema, pid || ' ' || dia || ' ' || centavos AS detalhe
FROM (SELECT pid, dia, centavos FROM esperado EXCEPT SELECT pid, dia, centavos FROM o)
UNION ALL
SELECT 'base_sobrando', COALESCE(pid, '?') || ' ' || COALESCE(dia, '?') || ' ' || COALESCE(centavos, '?')
FROM (SELECT pid, dia, centavos FROM o EXCEPT SELECT pid, dia, centavos FROM esperado)
UNION ALL
SELECT 'base_pedido_repetido', CAST(pid AS TEXT)
FROM o GROUP BY pid HAVING COUNT(*) > 1
UNION ALL
SELECT 'base_status_nao_pago', CAST(pedido_id AS TEXT)
FROM int_vendas_validas WHERE status IS NULL OR status <> 'PAGO'
UNION ALL
SELECT 'base_valor_nao_inteiro', CAST(pedido_id AS TEXT)
FROM int_vendas_validas WHERE typeof(valor_centavos) <> 'integer'
UNION ALL
SELECT 'base_1007_deveria_ter_cpf_null', CAST(pedido_id AS TEXT)
FROM int_vendas_validas WHERE CAST(pedido_id AS INTEGER) = 1007 AND cliente_cpf IS NOT NULL
UNION ALL
SELECT 'base_agregada_sem_par_no_fct', dia
FROM (
  SELECT dia, COUNT(*) AS q, SUM(valor_centavos) AS v FROM int_vendas_validas GROUP BY dia
  EXCEPT
  SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias
)
UNION ALL
SELECT 'fct_sem_par_na_base', dia
FROM (
  SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias
  EXCEPT
  SELECT dia, COUNT(*), SUM(valor_centavos) FROM int_vendas_validas GROUP BY dia
);
