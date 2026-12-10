-- BR-006 / CA-11: nenhuma fct_/dim_ tem coluna *cpf*; cliente_id e dia não são CPF nem contêm CPF da origem (formatado ou só dígitos); não imprime CPF
WITH docs AS (
  SELECT d, f FROM (
    SELECT DISTINCT REPLACE(REPLACE(REPLACE(TRIM(cliente_cpf), '.', ''), '-', ''), ' ', '') AS d,
                    TRIM(cliente_cpf) AS f
    FROM raw_pedidos
    WHERE COALESCE(TRIM(cliente_cpf), '') <> ''
  ) WHERE d <> ''
)
SELECT 'coluna_com_nome_cpf' AS problema, m.name || '.' || p.name AS detalhe
FROM sqlite_master m JOIN pragma_table_info(m.name) p
WHERE m.type IN ('table', 'view')
  AND substr(m.name, 1, 4) IN ('fct_', 'dim_')
  AND lower(p.name) LIKE '%cpf%'
UNION ALL
SELECT 'dim_cliente_id_formato_cpf', COALESCE(qtd_pedidos, '?') || '/' || COALESCE(valor_total_centavos, '?')
FROM dim_clientes
WHERE CAST(cliente_id AS TEXT) GLOB '[0-9][0-9][0-9].[0-9][0-9][0-9].[0-9][0-9][0-9]-[0-9][0-9]'
   OR CAST(cliente_id AS TEXT) GLOB '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'
UNION ALL
SELECT 'dim_cliente_id_contem_cpf_da_origem', COALESCE(k.qtd_pedidos, '?') || '/' || COALESCE(k.valor_total_centavos, '?')
FROM dim_clientes k JOIN docs
  ON instr(CAST(k.cliente_id AS TEXT), docs.d) > 0
  OR instr(CAST(k.cliente_id AS TEXT), docs.f) > 0
UNION ALL
SELECT 'fct_dia_contem_cpf_da_origem', 'fct_vendas_diarias.dia'
FROM fct_vendas_diarias x JOIN docs
  ON instr(CAST(x.dia AS TEXT), docs.d) > 0;
