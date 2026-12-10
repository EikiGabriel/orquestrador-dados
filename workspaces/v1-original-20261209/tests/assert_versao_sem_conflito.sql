-- CA-5 / BR-005: mesmo pedido_id + mesmo atualizado_em_utc com conteúdo diferente
-- é conflito da fonte e precisa FALHAR (cópia idêntica é aceita e colapsa).
-- COALESCE em todos os campos: NULL não pode esconder uma diferença.
WITH norm AS (
  SELECT pedido_id, UPPER(TRIM(status)) AS status, valor, cliente_cpf, criado_em_utc, atualizado_em_utc
  FROM raw_pedidos)
SELECT pedido_id,
       atualizado_em_utc,
       COUNT(DISTINCT COALESCE(status, '') || '|' || COALESCE(valor, '') || '|'
                      || COALESCE(cliente_cpf, '') || '|' || COALESCE(criado_em_utc, '')) AS versoes_distintas
FROM norm
GROUP BY pedido_id, atualizado_em_utc
HAVING COUNT(DISTINCT COALESCE(status, '') || '|' || COALESCE(valor, '') || '|'
                      || COALESCE(cliente_cpf, '') || '|' || COALESCE(criado_em_utc, '')) > 1;
