-- BR-005: nenhuma tabela/view de consumo (fct_*, dim_*) tem coluna de CPF; nenhuma view cita CPF
SELECT m.name, p.name FROM sqlite_master m JOIN pragma_table_info(m.name) p
WHERE m.type IN ('table', 'view') AND (m.name LIKE 'fct%' OR m.name LIKE 'dim%') AND LOWER(p.name) LIKE '%cpf%'
UNION ALL
SELECT name, 'view' FROM sqlite_master WHERE type = 'view' AND LOWER(sql) LIKE '%cpf%';
