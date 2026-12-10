-- CA-23 / CA-9a / BR-005: fct_vendas_diarias e dim_clientes têm exatamente as colunas do contrato (nem a menos, nem coluna extra que possa carregar CPF).
WITH esperado(tabela, coluna) AS (VALUES
  ('fct_vendas_diarias', 'dia'), ('fct_vendas_diarias', 'qtd_pedidos'),
  ('fct_vendas_diarias', 'valor_total_centavos'), ('fct_vendas_diarias', 'valor_total'),
  ('dim_clientes', 'cliente_id'), ('dim_clientes', 'qtd_pedidos'),
  ('dim_clientes', 'valor_total_centavos'), ('dim_clientes', 'cliente_recorrente')
),
real AS (
  SELECT 'fct_vendas_diarias' AS tabela, name AS coluna FROM pragma_table_info('fct_vendas_diarias')
  UNION ALL
  SELECT 'dim_clientes', name FROM pragma_table_info('dim_clientes')
)
SELECT 'coluna do contrato ausente' AS problema, tabela, coluna FROM esperado
WHERE (tabela, coluna) NOT IN (SELECT tabela, coluna FROM real)
UNION ALL
SELECT 'coluna fora do contrato', tabela, coluna FROM real
WHERE (tabela, coluna) NOT IN (SELECT tabela, coluna FROM esperado);
