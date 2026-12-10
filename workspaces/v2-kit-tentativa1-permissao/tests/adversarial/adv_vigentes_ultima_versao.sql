-- BR-003 / BR-001 / CA-6: int_pedidos_vigentes tem 1 linha por pedido (9), a de maior atualizado_em_utc, escolhida antes do filtro de status (1003 CANCELADO, 1008 PAGO normalizado)
WITH esperado(pid, status, a) AS (
  VALUES (1001, 'PAGO',      '2026-11-01T13:05:00Z'),
         (1002, 'PAGO',      '2026-11-01T14:00:00Z'),
         (1003, 'CANCELADO', '2026-11-01T18:30:00Z'),
         (1004, 'ESTORNADO', '2026-11-01T19:00:00Z'),
         (1005, 'PAGO',      '2026-11-02T01:30:00Z'),
         (1006, 'PAGO',      '2026-11-02T12:00:00Z'),
         (1007, 'PAGO',      '2026-11-02T13:00:00Z'),
         (1008, 'PAGO',      '2026-11-02T20:00:00Z'),
         (1009, 'PENDENTE',  '2026-11-02T21:00:00Z')
),
o AS (
  SELECT CAST(pedido_id AS INTEGER) AS pid, status, atualizado_em_utc AS a FROM int_pedidos_vigentes
)
SELECT 'vigente_faltando_ou_diferente' AS problema, pid || ' ' || status AS detalhe
FROM (SELECT pid, status, a FROM esperado EXCEPT SELECT pid, status, a FROM o)
UNION ALL
SELECT 'vigente_sobrando', COALESCE(pid, '?') || ' ' || COALESCE(status, '?')
FROM (SELECT pid, status, a FROM o EXCEPT SELECT pid, status, a FROM esperado)
UNION ALL
SELECT 'vigente_repetido', CAST(pid AS TEXT)
FROM o GROUP BY pid HAVING COUNT(*) > 1
UNION ALL
SELECT 'vigente_nao_e_a_ultima_versao', CAST(o.pid AS TEXT)
FROM o
WHERE o.a < (SELECT MAX(r.atualizado_em_utc) FROM raw_pedidos r WHERE CAST(r.pedido_id AS INTEGER) = o.pid);
