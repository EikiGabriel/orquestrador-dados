-- BR-010 / PR-3 (CA-13): métricas da dim_clientes recalculadas do raw (só pagos, última versão,
-- deduplicados, centavos exatos, só clientes identificados), diferença zero nos dois sentidos.
-- Casos de dev: 123.456.789-09 -> 2 pedidos / 6989; 111.222.333-44 e 555.666.777-88 ausentes.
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
esperado AS (
    SELECT hmac_cliente(cpf_digitos) AS cliente_id,
           COUNT(*)                  AS qtd,
           SUM(valor_centavos)       AS centavos
    FROM pagos_identificados
    GROUP BY cpf_digitos
)
SELECT COALESCE(e.cliente_id, d.cliente_id) AS cliente_id,
       e.qtd AS qtd_esperada, d.qtd_pedidos AS qtd_na_dim,
       e.centavos AS centavos_esperados, d.valor_total_centavos AS centavos_na_dim
FROM esperado e
FULL OUTER JOIN dim_clientes d ON d.cliente_id = e.cliente_id
WHERE e.cliente_id IS NULL
   OR d.cliente_id IS NULL
   OR e.qtd <> d.qtd_pedidos
   OR e.centavos <> d.valor_total_centavos;
