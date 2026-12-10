-- CA-12 / BR-009: nenhum mart (fct_*, dim_*) tem coluna de CPF.
SELECT m.name AS tabela, p.name AS coluna
FROM sqlite_master m, pragma_table_info(m.name) p
WHERE m.type IN ('table', 'view')
  AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
  AND p.name LIKE '%cpf%';
