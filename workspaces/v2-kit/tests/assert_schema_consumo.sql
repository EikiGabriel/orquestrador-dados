-- CA-23 (contrato): colunas e tipos declarados de fct_vendas_diarias e dim_clientes, nos dois
-- sentidos (nada faltando, nada a mais). Mudança de schema consumido por BI/CRM quebra aqui.
WITH esperado (tabela, coluna, tipo) AS (
    VALUES ('fct_vendas_diarias', 'dia', 'TEXT'),
           ('fct_vendas_diarias', 'qtd_pedidos', 'INTEGER'),
           ('fct_vendas_diarias', 'valor_total_centavos', 'INTEGER'),
           ('fct_vendas_diarias', 'valor_total', 'TEXT'),
           ('dim_clientes', 'cliente_id', 'TEXT'),
           ('dim_clientes', 'qtd_pedidos', 'INTEGER'),
           ('dim_clientes', 'valor_total_centavos', 'INTEGER'),
           ('dim_clientes', 'cliente_recorrente', 'INTEGER')
),
real AS (
    SELECT 'fct_vendas_diarias' AS tabela, name AS coluna, upper(type) AS tipo
    FROM pragma_table_info('fct_vendas_diarias')
    UNION ALL
    SELECT 'dim_clientes', name, upper(type) FROM pragma_table_info('dim_clientes')
)
SELECT 'faltando ou com outro tipo' AS problema, * FROM (SELECT * FROM esperado EXCEPT SELECT * FROM real)
UNION ALL
SELECT 'coluna inesperada', * FROM (SELECT * FROM real EXCEPT SELECT * FROM esperado);
