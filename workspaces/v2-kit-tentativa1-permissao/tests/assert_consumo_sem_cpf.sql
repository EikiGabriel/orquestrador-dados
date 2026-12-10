-- BR-006: nenhuma camada de consumo (fct_*/dim_*) tem CPF, nem coluna com nome de CPF nem valor com formato de CPF. 0 linhas = OK.
-- (c) obriga a estender a checagem de conteúdo quando surgir coluna nova em fct_*/dim_* (PREMISSA de BR-006).
SELECT 'a: coluna com nome de CPF' AS problema, m.name AS tabela, p.name AS coluna
FROM sqlite_master AS m, pragma_table_info(m.name) AS p
WHERE m.type IN ('table', 'view')
  AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
  AND lower(p.name) LIKE '%cpf%'
UNION ALL
SELECT 'b: valor com formato de CPF', 'dim_clientes', col
FROM (
    SELECT 'cliente_id' AS col, CAST(cliente_id AS TEXT) AS v FROM dim_clientes
    UNION ALL SELECT 'qtd_pedidos', CAST(qtd_pedidos AS TEXT) FROM dim_clientes
    UNION ALL SELECT 'valor_total_centavos', CAST(valor_total_centavos AS TEXT) FROM dim_clientes
    UNION ALL SELECT 'cliente_recorrente', CAST(cliente_recorrente AS TEXT) FROM dim_clientes
)
WHERE v GLOB '*[0-9][0-9][0-9].[0-9][0-9][0-9].[0-9][0-9][0-9]-[0-9][0-9]*'
   OR TRIM(v) GLOB '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'
UNION ALL
SELECT 'b: valor com formato de CPF', 'fct_vendas_diarias', col
FROM (
    SELECT 'dia' AS col, CAST(dia AS TEXT) AS v FROM fct_vendas_diarias
    UNION ALL SELECT 'qtd_pedidos', CAST(qtd_pedidos AS TEXT) FROM fct_vendas_diarias
    UNION ALL SELECT 'valor_total_centavos', CAST(valor_total_centavos AS TEXT) FROM fct_vendas_diarias
)
WHERE v GLOB '*[0-9][0-9][0-9].[0-9][0-9][0-9].[0-9][0-9][0-9]-[0-9][0-9]*'
   OR TRIM(v) GLOB '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'
UNION ALL
SELECT 'c: coluna de consumo sem checagem de conteudo neste teste', m.name, p.name
FROM sqlite_master AS m, pragma_table_info(m.name) AS p
WHERE m.type IN ('table', 'view')
  AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
  AND m.name || '.' || p.name NOT IN (
      'dim_clientes.cliente_id', 'dim_clientes.qtd_pedidos', 'dim_clientes.valor_total_centavos',
      'dim_clientes.cliente_recorrente',
      'fct_vendas_diarias.dia', 'fct_vendas_diarias.qtd_pedidos', 'fct_vendas_diarias.valor_total_centavos'
  );
