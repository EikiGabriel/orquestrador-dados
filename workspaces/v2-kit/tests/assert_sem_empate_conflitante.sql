-- BR-012 / PR-1 (CA-15), leitura ESTRITA (decisão do líder, 02-plano.md): nenhum pedido_id tem 2+
-- versões com o MESMO atualizado_em_utc (qualquer um, não só o maior) e conteúdo diferente DEPOIS da normalização (status UPPER/TRIM, valor em centavos, CPF só dígitos,
-- criado_em_utc). Cópias equivalentes (ex.: 'PAGO' x ' pago ') não são conflito.
-- Valor fora do formato entra como texto bruto marcado, para não esconder diferença.
-- Retorna só pedido_id e timestamp (nunca CPF).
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
           r.atualizado_em_utc,
           COALESCE(UPPER(TRIM(r.status)), '<nulo>') || '|' ||
           CASE
               WHEN r.valor GLOB '[0-9]*.[0-9][0-9]'
                AND substr(r.valor, 1, length(r.valor) - 3) NOT GLOB '*[^0-9]*'
                AND length(r.valor) >= 4
               THEN CAST(CAST(substr(r.valor, 1, length(r.valor) - 3) AS INTEGER) * 100
                         + CAST(substr(r.valor, -2) AS INTEGER) AS TEXT)
               ELSE 'invalido:' || COALESCE(r.valor, '<nulo>')
           END || '|' ||
           c.digitos || '|' ||
           COALESCE(r.criado_em_utc, '<nulo>') AS conteudo
    FROM raw_pedidos r
    JOIN cpf c ON c.origem = COALESCE(r.cliente_cpf, '')
)
SELECT pedido_id, atualizado_em_utc, COUNT(DISTINCT conteudo) AS versoes_diferentes
FROM norm
GROUP BY pedido_id, atualizado_em_utc
HAVING COUNT(DISTINCT conteudo) > 1;
