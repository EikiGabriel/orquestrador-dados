-- BR-005 (CA-9a/9b): camadas de consumo (fct_*/dim_*) não contêm CPF:
--  (1) nenhuma coluna com 'cpf' no nome;
--  (2) nenhum cliente_id igual a um CPF do raw, formatado ou só dígitos;
--  (3) nenhum cliente_id igual a SHA-256 SEM chave do CPF (sha256_hex vem do run_tests.py).
-- As colunas retornadas nunca trazem o CPF.
WITH RECURSIVE
cpf_chars (origem, pos, digitos) AS (
    SELECT DISTINCT COALESCE(cliente_cpf, ''), 1, '' FROM raw_pedidos
    UNION ALL
    SELECT origem, pos + 1,
           digitos || CASE WHEN substr(origem, pos, 1) GLOB '[0-9]' THEN substr(origem, pos, 1) ELSE '' END
    FROM cpf_chars
    WHERE pos <= length(origem)
),
cpf AS (SELECT origem, digitos FROM cpf_chars WHERE pos = length(origem) + 1)
SELECT 'coluna com cpf no nome' AS problema, m.name || '.' || p.name AS onde
FROM sqlite_master m, pragma_table_info(m.name) p
WHERE m.type IN ('table', 'view')
  AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
  AND lower(p.name) LIKE '%cpf%'
UNION ALL
SELECT DISTINCT 'cliente_id igual a CPF', 'dim_clientes rowid ' || d.rowid
FROM dim_clientes d
JOIN cpf c ON c.origem <> '' AND d.cliente_id IN (c.origem, c.digitos)
UNION ALL
SELECT DISTINCT 'cliente_id é hash sem segredo do CPF', 'dim_clientes rowid ' || d.rowid
FROM dim_clientes d
JOIN cpf c ON c.origem <> '' AND d.cliente_id IN (sha256_hex(c.digitos), sha256_hex(c.origem));
