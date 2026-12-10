-- CA-3 / Contrato iter2 (RT-3c): ctl_carga_raw tem exatamente 1 linha, linhas_csv INTEGER NOT NULL (schema e valor) e igual a COUNT(*) do raw (raw não acumulou nem perdeu linhas). Retorna só rótulos e números.
SELECT 'ctl_carga_raw deve ter exatamente 1 linha' AS problema, (SELECT COUNT(*) FROM ctl_carga_raw) AS valor
WHERE (SELECT COUNT(*) FROM ctl_carga_raw) <> 1
UNION ALL
SELECT 'linhas_csv nao declarada INTEGER NOT NULL', NULL
WHERE NOT EXISTS (SELECT 1 FROM pragma_table_info('ctl_carga_raw')
                  WHERE name = 'linhas_csv' AND upper(type) = 'INTEGER' AND "notnull" = 1)
UNION ALL
SELECT 'linhas_csv nao e integer', NULL FROM ctl_carga_raw WHERE typeof(linhas_csv) <> 'integer'
UNION ALL
SELECT 'raw diverge da carga (COUNT(raw) <> linhas_csv)', (SELECT COUNT(*) FROM raw_pedidos) - c.linhas_csv
FROM ctl_carga_raw c WHERE c.linhas_csv IS NOT (SELECT COUNT(*) FROM raw_pedidos);
