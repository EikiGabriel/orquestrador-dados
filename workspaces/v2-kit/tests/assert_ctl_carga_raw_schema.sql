-- CA-3 / Contrato iter2 (RT-3c, RT-16 / ADV-005): schema de ctl_carga_raw exatamente
-- (linhas_csv INTEGER NOT NULL), nos dois sentidos. Sem o NOT NULL, um NULL em linhas_csv
-- poderia mascarar a reconciliação raw x carga. Retorna só rótulos (nada de dado da fonte).
WITH esperado (coluna, tipo, nao_nulo) AS (
    VALUES ('linhas_csv', 'INTEGER', 1)
),
real AS (
    SELECT name AS coluna, upper(type) AS tipo, "notnull" AS nao_nulo
    FROM pragma_table_info('ctl_carga_raw')
)
SELECT 'ctl_carga_raw: coluna faltando, com outro tipo ou sem NOT NULL' AS problema, coluna
FROM (SELECT * FROM esperado EXCEPT SELECT * FROM real)
UNION ALL
SELECT 'ctl_carga_raw: coluna inesperada', coluna
FROM (SELECT * FROM real EXCEPT SELECT * FROM esperado);
