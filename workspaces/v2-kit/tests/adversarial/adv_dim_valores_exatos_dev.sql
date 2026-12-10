-- CA-19/CA-10/CA-11/CA-14 / BR-005,006,008,010,011: no CSV de dev, dim_clientes tem COUNT/SUM(qtd)/SUM(centavos) = (4,5,19999), valores exatos por cliente (via hmac_cliente), ausência de 1003/1004/1009 e só o cliente de 1001/1005 recorrente. Saída usa rótulos por pedido, nunca CPF.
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
esperado(rotulo, digitos, qtd, centavos, recorrente) AS (VALUES
  ('cliente de 1001+1005', '12345678909', 2, 6989, 1),
  ('cliente de 1002',      '98765432100', 1, 10, 0),
  ('cliente de 1006',      '22233344455', 1, 12000, 0),
  ('cliente de 1008',      '33344455566', 1, 1000, 0)),
ausente(rotulo, digitos) AS (VALUES
  ('cliente de 1003 (cancelado)', '11122233344'),
  ('cliente de 1004 (estornado)', '55566677788'),
  ('cliente de 1009 (pendente)',  '44455566677'))
SELECT 'dim totais diferem de (4,5,19999)' AS problema,
       (SELECT COUNT(*) || '/' || COALESCE(SUM(qtd_pedidos),0) || '/' || COALESCE(SUM(valor_total_centavos),0) FROM dim_clientes) AS detalhe
WHERE (SELECT ok FROM eh_dev) AND (SELECT COUNT(*) || '/' || COALESCE(SUM(qtd_pedidos),0) || '/' || COALESCE(SUM(valor_total_centavos),0) FROM dim_clientes) <> '4/5/19999'
UNION ALL
SELECT 'dim errada para ' || e.rotulo, COALESCE(d.qtd_pedidos, 'ausente') || '/' || COALESCE(d.valor_total_centavos, '-') || '/' || COALESCE(d.cliente_recorrente, '-')
FROM esperado e LEFT JOIN dim_clientes d ON d.cliente_id = hmac_cliente(e.digitos)
WHERE (SELECT ok FROM eh_dev) AND (d.cliente_id IS NULL OR d.qtd_pedidos IS NOT e.qtd
      OR d.valor_total_centavos IS NOT e.centavos OR d.cliente_recorrente IS NOT e.recorrente)
UNION ALL
SELECT 'dim nao deveria ter ' || a.rotulo, 'presente'
FROM ausente a JOIN dim_clientes d ON d.cliente_id = hmac_cliente(a.digitos)
WHERE (SELECT ok FROM eh_dev)
UNION ALL
SELECT 'dim tem linha para pedido sem cliente (1007)', 'presente'
FROM dim_clientes d
WHERE (SELECT ok FROM eh_dev) AND d.cliente_id IN (hmac_cliente(''), '', 'null')
;
