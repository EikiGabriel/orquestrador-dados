-- BR-003: a versão na staging é a de maior atualizado_em_utc no raw
SELECT s.pedido_id FROM stg_pedidos s
JOIN (SELECT CAST(TRIM(pedido_id) AS INTEGER) AS pid, MAX(julianday(atualizado_em_utc)) AS m
      FROM raw_pedidos GROUP BY 1) r ON r.pid = s.pedido_id
WHERE julianday(s.atualizado_em_utc) <> r.m;
