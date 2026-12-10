-- CA-16,CA-17,CA-19 / BR-005,006: consumo (fct/dim) so com as colunas do Contrato, nenhuma coluna/view com cpf, e nenhum valor igual/contendo CPF do raw (com ou sem mascara)
WITH cpf AS (
  SELECT DISTINCT TRIM(cliente_cpf) AS m, REPLACE(REPLACE(REPLACE(REPLACE(TRIM(cliente_cpf),'.',''),'-',''),' ',''),'/','') AS d
  FROM raw_pedidos WHERE TRIM(COALESCE(cliente_cpf,'')) <> '')
SELECT 'coluna_extra', m.name, p.name FROM sqlite_master m JOIN pragma_table_info(m.name) p
 WHERE (m.name = 'dim_clientes' AND p.name NOT IN ('cliente_id','qtd_pedidos','valor_total_centavos','recorrente'))
    OR (m.name = 'fct_vendas_diarias' AND p.name NOT IN ('dia','qtd_pedidos','valor_total_centavos'))
UNION ALL
SELECT 'coluna_cpf', m.name, p.name FROM sqlite_master m JOIN pragma_table_info(m.name) p
 WHERE m.type IN ('table','view') AND (m.name LIKE 'fct%' OR m.name LIKE 'dim%') AND LOWER(p.name) LIKE '%cpf%'
UNION ALL
SELECT 'view_cpf', name, NULL FROM sqlite_master WHERE type = 'view' AND LOWER(sql) LIKE '%cpf%'
UNION ALL
SELECT 'valor_cpf', 'dim_clientes', d.cliente_id FROM dim_clientes d JOIN cpf ON INSTR(d.cliente_id, cpf.d) > 0 OR INSTR(d.cliente_id, cpf.m) > 0
UNION ALL
SELECT 'valor_cpf_stg', 'dim_clientes', d.cliente_id FROM dim_clientes d JOIN stg_pedidos s ON s.cliente_cpf_digitos IS NOT NULL AND INSTR(d.cliente_id, s.cliente_cpf_digitos) > 0
UNION ALL
SELECT 'valor_11dig', 'fct_vendas_diarias', dia FROM fct_vendas_diarias WHERE REPLACE(REPLACE(dia,'.',''),'-','') GLOB '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]';
