-- BR-004 / CA-8: nenhuma coluna de stg_/int_/fct_/dim_ declarada REAL/FLOAT/DOUBLE/NUMERIC/DECIMAL (no SQLite NUMERIC/DECIMAL guardam '19.90' como ponto flutuante)
SELECT m.name AS tabela, p.name AS coluna, p.type AS tipo
FROM sqlite_master m JOIN pragma_table_info(m.name) p
WHERE m.type IN ('table', 'view')
  AND substr(m.name, 1, 4) IN ('stg_', 'int_', 'fct_', 'dim_')
  AND (upper(p.type) LIKE '%REAL%'
       OR upper(p.type) LIKE '%FLOA%'
       OR upper(p.type) LIKE '%DOUB%'
       OR upper(p.type) LIKE '%NUM%'
       OR upper(p.type) LIKE '%DEC%');
