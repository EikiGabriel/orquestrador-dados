-- BR-008 (PENDENTE, teste provisório): nenhum modelo cria coluna de frete; valor é usado como vem do ERP. 0 linhas = OK.
SELECT m.name AS tabela, p.name AS coluna
FROM sqlite_master AS m, pragma_table_info(m.name) AS p
WHERE m.type IN ('table', 'view')
  AND lower(p.name) LIKE '%frete%';
