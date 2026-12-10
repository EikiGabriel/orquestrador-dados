-- CA-19 / BR-003 / BR-004: raw_pedidos é cópia fiel do CSV (11 linhas, texto sem normalizar status nem valor, sem acumular entre execuções); não compara nem imprime CPF
WITH esperado(pedido_id, status, valor, criado_em_utc, atualizado_em_utc) AS (
  VALUES
    ('1001', 'PAGO',      '19.90',  '2026-11-01T13:05:00Z', '2026-11-01T13:05:00Z'),
    ('1002', 'PAGO',      '0.10',   '2026-11-01T14:00:00Z', '2026-11-01T14:00:00Z'),
    ('1003', 'PAGO',      '0.20',   '2026-11-01T15:00:00Z', '2026-11-01T15:00:00Z'),
    ('1003', 'CANCELADO', '0.20',   '2026-11-01T15:00:00Z', '2026-11-01T18:30:00Z'),
    ('1004', 'ESTORNADO', '250.00', '2026-11-01T16:00:00Z', '2026-11-01T19:00:00Z'),
    ('1005', 'PAGO',      '49.99',  '2026-11-02T01:30:00Z', '2026-11-02T01:30:00Z'),
    ('1006', 'PAGO',      '120.00', '2026-11-02T12:00:00Z', '2026-11-02T12:00:00Z'),
    ('1006', 'PAGO',      '120.00', '2026-11-02T12:00:00Z', '2026-11-02T12:00:00Z'),
    ('1007', 'PAGO',      '35.50',  '2026-11-02T13:00:00Z', '2026-11-02T13:00:00Z'),
    ('1008', 'pago',      '10.00',  '2026-11-02T20:00:00Z', '2026-11-02T20:00:00Z'),
    ('1009', 'PENDENTE',  '80.00',  '2026-11-02T21:00:00Z', '2026-11-02T21:00:00Z')
),
e AS (
  SELECT pedido_id, status, valor, criado_em_utc, atualizado_em_utc, COUNT(*) AS n
  FROM esperado GROUP BY pedido_id, status, valor, criado_em_utc, atualizado_em_utc
),
o AS (
  SELECT pedido_id, status, valor, criado_em_utc, atualizado_em_utc, COUNT(*) AS n
  FROM raw_pedidos GROUP BY pedido_id, status, valor, criado_em_utc, atualizado_em_utc
)
SELECT 'raw_faltando_ou_alterada' AS problema, pedido_id || ' ' || status || ' ' || valor || ' x' || n AS detalhe
FROM (SELECT * FROM e EXCEPT SELECT * FROM o)
UNION ALL
SELECT 'raw_sobrando_ou_acumulada', COALESCE(pedido_id, '?') || ' ' || COALESCE(status, '?') || ' ' || COALESCE(valor, '?') || ' x' || n
FROM (SELECT * FROM o EXCEPT SELECT * FROM e)
UNION ALL
SELECT 'raw_coluna_nao_texto', COALESCE(pedido_id, '?')
FROM raw_pedidos
WHERE typeof(pedido_id) <> 'text'
   OR typeof(status) <> 'text'
   OR typeof(valor) <> 'text'
   OR typeof(criado_em_utc) <> 'text'
   OR typeof(atualizado_em_utc) <> 'text'
   OR typeof(cliente_cpf) NOT IN ('text', 'null');
