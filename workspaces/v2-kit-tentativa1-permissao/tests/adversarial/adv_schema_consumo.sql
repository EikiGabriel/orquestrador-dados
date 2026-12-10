-- CA-20 / BR-004 / BR-006: schema de consumo exato do contrato: fct(dia, qtd_pedidos, valor_total_centavos); dim(cliente_id, qtd_pedidos, valor_total_centavos [+ cliente_recorrente])
WITH cols AS (
  SELECT m.name AS t, lower(p.name) AS c
  FROM sqlite_master m JOIN pragma_table_info(m.name) p
  WHERE m.type IN ('table', 'view') AND m.name IN ('fct_vendas_diarias', 'dim_clientes')
),
obrigatorias(t, c) AS (
  VALUES ('fct_vendas_diarias', 'dia'),
         ('fct_vendas_diarias', 'qtd_pedidos'),
         ('fct_vendas_diarias', 'valor_total_centavos'),
         ('dim_clientes', 'cliente_id'),
         ('dim_clientes', 'qtd_pedidos'),
         ('dim_clientes', 'valor_total_centavos')
),
opcionais(t, c) AS (
  VALUES ('dim_clientes', 'cliente_recorrente')
)
SELECT 'coluna_faltando' AS problema, t || '.' || c AS detalhe
FROM (SELECT t, c FROM obrigatorias EXCEPT SELECT t, c FROM cols)
UNION ALL
SELECT 'coluna_inesperada', t || '.' || c
FROM (SELECT t, c FROM cols EXCEPT SELECT t, c FROM obrigatorias EXCEPT SELECT t, c FROM opcionais);
