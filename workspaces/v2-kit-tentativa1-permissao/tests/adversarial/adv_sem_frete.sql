-- BR-008 / CA-15: nenhuma tabela ou visão cria coluna de frete (valor usado como vem do ERP enquanto P8 está aberta)
SELECT m.name AS tabela, p.name AS coluna
FROM sqlite_master m JOIN pragma_table_info(m.name) p
WHERE m.type IN ('table', 'view')
  AND (lower(p.name) LIKE '%frete%'
       OR lower(p.name) LIKE '%freight%'
       OR lower(p.name) LIKE '%shipping%');
