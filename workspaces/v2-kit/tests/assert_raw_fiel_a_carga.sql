-- BR-003 / CA-3 (ADV-003): raw_pedidos é recarregado por substituição; nada acumula entre execuções.
-- ctl_carga_raw guarda quantos registros o CSV tinha nesta carga (gravado pelo run_pipeline.py).
SELECT 'ctl_carga_raw precisa ter exatamente 1 linha' AS problema, COUNT(*) AS linhas
FROM ctl_carga_raw
HAVING COUNT(*) <> 1
UNION ALL
SELECT 'raw_pedidos difere do CSV carregado', (SELECT COUNT(*) FROM raw_pedidos)
FROM ctl_carga_raw c
WHERE c.linhas_csv IS NULL
   OR c.linhas_csv <> (SELECT COUNT(*) FROM raw_pedidos);
