-- BR-006 (CA-10): cliente_id = HMAC-SHA256(SALT_CLIENTE_ID, CPF só dígitos), 64 hex minúsculo.
-- hmac_cliente() é a implementação INDEPENDENTE registrada pelo run_tests.py; os dígitos são
-- extraídos do raw aqui mesmo (remove tudo fora de 0-9, PR-4). Compara nos dois sentidos o
-- conjunto de clientes pagos identificados com dim_clientes. Outro salt => este teste falha.
WITH RECURSIVE
cpf_chars (origem, pos, digitos) AS (
    SELECT DISTINCT COALESCE(cliente_cpf, ''), 1, '' FROM raw_pedidos
    UNION ALL
    SELECT origem, pos + 1,
           digitos || CASE WHEN substr(origem, pos, 1) GLOB '[0-9]' THEN substr(origem, pos, 1) ELSE '' END
    FROM cpf_chars
    WHERE pos <= length(origem)
),
cpf AS (SELECT origem, digitos FROM cpf_chars WHERE pos = length(origem) + 1),
norm AS (
    SELECT r.pedido_id,
           c.digitos AS cpf_digitos,
           UPPER(TRIM(r.status)) AS status,
           CAST(substr(r.valor, 1, instr(r.valor, '.') - 1) AS INTEGER) * 100
             + CAST(substr(r.valor, instr(r.valor, '.') + 1) AS INTEGER) AS valor_centavos,
           r.criado_em_utc,
           r.atualizado_em_utc,
           MAX(r.atualizado_em_utc) OVER (PARTITION BY r.pedido_id) AS max_atualizado
    FROM raw_pedidos r
    JOIN cpf c ON c.origem = COALESCE(r.cliente_cpf, '')
),
ultima_versao AS (
    SELECT DISTINCT pedido_id, cpf_digitos, status, valor_centavos, criado_em_utc
    FROM norm
    WHERE atualizado_em_utc = max_atualizado
),
pagos_identificados AS (
    SELECT * FROM ultima_versao WHERE status = 'PAGO' AND cpf_digitos <> ''
),
esperado AS (SELECT DISTINCT hmac_cliente(cpf_digitos) AS cliente_id FROM pagos_identificados)
SELECT 'cliente_id fora do formato 64 hex minúsculo' AS problema, cliente_id
FROM dim_clientes
WHERE cliente_id IS NULL OR length(cliente_id) <> 64 OR cliente_id GLOB '*[^0-9a-f]*'
UNION ALL
SELECT 'cliente pago identificado sem cliente_id HMAC na dim', e.cliente_id
FROM esperado e
WHERE NOT EXISTS (SELECT 1 FROM dim_clientes d WHERE d.cliente_id = e.cliente_id)
UNION ALL
SELECT 'cliente_id na dim que não é HMAC de nenhum cliente pago', d.cliente_id
FROM dim_clientes d
WHERE NOT EXISTS (SELECT 1 FROM esperado e WHERE e.cliente_id = d.cliente_id);
