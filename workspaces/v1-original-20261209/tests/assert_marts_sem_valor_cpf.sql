-- CA-13 / BR-009: nenhum valor texto dos marts é CPF (em claro, só dígitos, formatado
-- ou com 11 dígitos). Cobre todas as colunas texto atuais de fct_vendas_diarias e
-- dim_clientes; uma coluna texto nova em mart precisa ser incluída aqui.
-- REFERÊNCIA CRUZADA (CA-33): a lista de valores_mart é a MESMA de colunas_cobertas em
-- assert_marts_colunas_texto_cobertas.sql, que falha se houver coluna texto de mart
-- fora desta lista. Quem adicionar uma coluna num arquivo adiciona no outro.
-- A saída mostra só tabela/coluna, nunca o valor (para não vazar CPF no log).
WITH valores_mart AS (
  SELECT 'dim_clientes.cliente_id' AS coluna, cliente_id AS valor FROM dim_clientes
  UNION ALL SELECT 'dim_clientes.valor_total', valor_total FROM dim_clientes
  UNION ALL SELECT 'fct_vendas_diarias.dia', dia FROM fct_vendas_diarias
  UNION ALL SELECT 'fct_vendas_diarias.valor_total', valor_total FROM fct_vendas_diarias),
cpfs_raw AS (
  SELECT cliente_cpf AS cpf FROM raw_pedidos WHERE TRIM(COALESCE(cliente_cpf, '')) <> ''
  UNION
  SELECT so_digitos(cliente_cpf) FROM raw_pedidos WHERE so_digitos(cliente_cpf) <> '')

SELECT coluna, 'igual a um CPF do raw (em claro ou so digitos)' AS problema
FROM valores_mart
WHERE valor IN (SELECT cpf FROM cpfs_raw)

UNION ALL

SELECT coluna, 'formato de CPF (000.000.000-00 ou 11 digitos)'
FROM valores_mart
WHERE valor GLOB '[0-9][0-9][0-9].[0-9][0-9][0-9].[0-9][0-9][0-9]-[0-9][0-9]'
   OR (length(valor) = 11 AND valor NOT GLOB '*[^0-9]*');
