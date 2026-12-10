-- CA-33 / BR-009 (3), RT-1 (origem BR-AUD-002): toda coluna com afinidade de texto
-- dos marts (tabelas e views fct_* / dim_*) precisa estar coberta pelo teste de valor
-- de CPF tests/assert_marts_sem_valor_cpf.sql (CA-13).
-- Afinidade de texto (regra do SQLite): o tipo declarado contém CHAR, CLOB ou TEXT,
-- ou é vazio (comum em colunas de view).
-- REFERÊNCIA CRUZADA: a lista abaixo é a MESMA de valores_mart em
-- assert_marts_sem_valor_cpf.sql. Quem adicionar uma coluna num arquivo adiciona no outro.
-- A saída devolve só tabela.coluna (nunca valores).
WITH colunas_cobertas(coluna) AS (
  VALUES ('dim_clientes.cliente_id'),
         ('dim_clientes.valor_total'),
         ('fct_vendas_diarias.dia'),
         ('fct_vendas_diarias.valor_total')),
colunas_texto_marts AS (
  SELECT m.name || '.' || p.name AS coluna
  FROM sqlite_master m, pragma_table_info(m.name) p
  WHERE m.type IN ('table', 'view')
    AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
    AND (UPPER(p.type) LIKE '%CHAR%'
         OR UPPER(p.type) LIKE '%CLOB%'
         OR UPPER(p.type) LIKE '%TEXT%'
         OR TRIM(COALESCE(p.type, '')) = ''))

SELECT coluna, 'coluna texto de mart fora de assert_marts_sem_valor_cpf.sql' AS problema
FROM colunas_texto_marts
WHERE coluna NOT IN (SELECT coluna FROM colunas_cobertas);
