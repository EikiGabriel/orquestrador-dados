-- CA-3/CA-4/CA-5/CA-6/CA-11/CA-12/CA-18 / BR-001..004,008,009: no CSV de dev, raw tem 11 linhas (recarga por substituição) e fct é exatamente [('2026-11-01',3,6999,'69.99'),('2026-11-02',3,16550,'165.50')], stg tem os casos obrigatórios 1003/1005/1006/1007/1008.
WITH dev_csv(pedido_id, cliente_cpf, status, valor, criado_em_utc, atualizado_em_utc) AS (VALUES
  ('1001', '123.456.789-09', 'PAGO', '19.90', '2026-11-01T13:05:00Z', '2026-11-01T13:05:00Z'),
  ('1002', '987.654.321-00', 'PAGO', '0.10', '2026-11-01T14:00:00Z', '2026-11-01T14:00:00Z'),
  ('1003', '111.222.333-44', 'PAGO', '0.20', '2026-11-01T15:00:00Z', '2026-11-01T15:00:00Z'),
  ('1003', '111.222.333-44', 'CANCELADO', '0.20', '2026-11-01T15:00:00Z', '2026-11-01T18:30:00Z'),
  ('1004', '555.666.777-88', 'ESTORNADO', '250.00', '2026-11-01T16:00:00Z', '2026-11-01T19:00:00Z'),
  ('1005', '123.456.789-09', 'PAGO', '49.99', '2026-11-02T01:30:00Z', '2026-11-02T01:30:00Z'),
  ('1006', '222.333.444-55', 'PAGO', '120.00', '2026-11-02T12:00:00Z', '2026-11-02T12:00:00Z'),
  ('1006', '222.333.444-55', 'PAGO', '120.00', '2026-11-02T12:00:00Z', '2026-11-02T12:00:00Z'),
  ('1007', '', 'PAGO', '35.50', '2026-11-02T13:00:00Z', '2026-11-02T13:00:00Z'),
  ('1008', '333.444.555-66', 'pago', '10.00', '2026-11-02T20:00:00Z', '2026-11-02T20:00:00Z'),
  ('1009', '444.555.666-77', 'PENDENTE', '80.00', '2026-11-02T21:00:00Z', '2026-11-02T21:00:00Z')
),
-- Guarda: só se aplica quando o raw tem exatamente o conjunto de linhas do CSV de dev (as sondas com CSV mutado desligam este teste).
eh_dev AS (
  SELECT NOT EXISTS (SELECT pedido_id, COALESCE(cliente_cpf,''), status, valor, criado_em_utc, atualizado_em_utc FROM raw_pedidos
                     EXCEPT SELECT * FROM dev_csv)
     AND NOT EXISTS (SELECT * FROM dev_csv
                     EXCEPT SELECT pedido_id, COALESCE(cliente_cpf,''), status, valor, criado_em_utc, atualizado_em_utc FROM raw_pedidos) AS ok
),
fct_esperada(dia, qtd, centavos, texto) AS (VALUES ('2026-11-01', 3, 6999, '69.99'), ('2026-11-02', 3, 16550, '165.50')),
stg_esperada(pedido_id, status, centavos, tem_cpf) AS (VALUES
  ('1001','PAGO',1990,1), ('1002','PAGO',10,1), ('1003','CANCELADO',20,1), ('1004','ESTORNADO',25000,1),
  ('1005','PAGO',4999,1), ('1006','PAGO',12000,1), ('1007','PAGO',3550,0), ('1008','PAGO',1000,1), ('1009','PENDENTE',8000,1))
SELECT 'raw_pedidos nao tem 11 linhas (recarga acumulou ou perdeu linhas)' AS problema, CAST((SELECT COUNT(*) FROM raw_pedidos) AS TEXT) AS detalhe
WHERE (SELECT ok FROM eh_dev) AND (SELECT COUNT(*) FROM raw_pedidos) <> 11
UNION ALL
SELECT 'fct difere do CA-18', COALESCE(e.dia, f.dia)
FROM fct_esperada e FULL OUTER JOIN fct_vendas_diarias f ON f.dia = e.dia
WHERE (SELECT ok FROM eh_dev) AND (e.dia IS NULL OR f.dia IS NULL OR f.qtd_pedidos IS NOT e.qtd
      OR f.valor_total_centavos IS NOT e.centavos OR f.valor_total IS NOT e.texto)
UNION ALL
SELECT 'stg difere do esperado', COALESCE(e.pedido_id, s.pedido_id)
FROM stg_esperada e FULL OUTER JOIN stg_pedidos s ON s.pedido_id = e.pedido_id
WHERE (SELECT ok FROM eh_dev) AND (e.pedido_id IS NULL OR s.pedido_id IS NULL OR s.status IS NOT e.status
      OR s.valor_centavos IS NOT e.centavos OR (s.cpf_digitos <> '') IS NOT e.tem_cpf);
