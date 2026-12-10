-- BR-004: nenhuma coluna REAL/FLOAT/DOUBLE em stg/fct/dim
SELECT m.name, p.name FROM sqlite_master m JOIN pragma_table_info(m.name) p
WHERE m.type = 'table' AND (m.name LIKE 'stg%' OR m.name LIKE 'fct%' OR m.name LIKE 'dim%')
  AND (UPPER(p.type) LIKE '%REAL%' OR UPPER(p.type) LIKE '%FLOA%' OR UPPER(p.type) LIKE '%DOUB%');
