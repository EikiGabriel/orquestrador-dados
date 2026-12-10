-- CA-15 / BR-012,PR-1 (leitura ESTRITA, decisão do líder iter1): nenhum par de versões do mesmo pedido_id com o mesmo atualizado_em_utc (em QUALQUER timestamp, não só o maior) e conteúdo normalizado diferente (status, centavos, CPF dígitos, criado_em_utc). Retorna só pedido_id.
WITH RECURSIVE
cpfs AS (SELECT DISTINCT COALESCE(cliente_cpf, '') AS cpf FROM raw_pedidos),
chars(cpf, i, ch) AS (
  SELECT cpf, 1, substr(cpf, 1, 1) FROM cpfs WHERE length(cpf) > 0
  UNION ALL
  SELECT cpf, i + 1, substr(cpf, i + 1, 1) FROM chars WHERE i < length(cpf)
),
dig AS (SELECT cpf, group_concat(ch, '' ORDER BY i) AS d FROM chars WHERE ch GLOB '[0-9]' GROUP BY cpf),
norm AS (
  SELECT r.pedido_id,
         UPPER(TRIM(r.status))                          AS status,
         CAST(REPLACE(r.valor, '.', '') AS INTEGER)     AS valor_centavos, -- exato p/ formato ^[0-9]+\.[0-9]{2}$ (adv_raw_valor_formato garante)
         COALESCE(d.d, '')                               AS cpf_digitos,
         r.criado_em_utc, r.atualizado_em_utc
  FROM raw_pedidos r LEFT JOIN dig d ON d.cpf = COALESCE(r.cliente_cpf, '')
),
versoes AS (
  SELECT DISTINCT pedido_id, status, valor_centavos, cpf_digitos, criado_em_utc, atualizado_em_utc
  FROM norm
)
SELECT 'empate conflitante (mesmo atualizado_em_utc, conteudo diferente)' AS problema, pedido_id, atualizado_em_utc,
       COUNT(*) AS versoes_distintas
FROM versoes
GROUP BY pedido_id, atualizado_em_utc
HAVING COUNT(*) > 1;
