-- CA-24,CA-33,CA-36 / BR-006,009,010: dim_clientes identica ao esperado do CSV de dev com SALT_CLIENTE_ID=salt-de-dev (HMAC-SHA256 do CPF so digitos, pre-calculado fora da implementacao)
WITH e(cid, q, s, rec) AS (VALUES
  ('3d1166a708e4c3ad1eef114405f7154d5168b089b5711db23c2d19c9137d79e2', 1, 10, 0),
  ('5d26d211c981d377994132726cc4df913d93ebacb738c1cc2ac95329c34aa375', 1, 12000, 0),
  ('8ed93606f28afac8b41bec338aa2ab02262c8f04e272f8e0cfd974e592b07a6a', 2, 6989, 1),
  ('e7443cbefe33ff528483d793d0afbba56672a1d08307048ba5140589a6f2a63d', 1, 1000, 0))
SELECT 'sobra', cliente_id, qtd_pedidos, valor_total_centavos, recorrente FROM (SELECT cliente_id, qtd_pedidos, valor_total_centavos, recorrente FROM dim_clientes EXCEPT SELECT cid, q, s, rec FROM e)
UNION ALL
SELECT 'falta', cid, q, s, rec FROM (SELECT cid, q, s, rec FROM e EXCEPT SELECT cliente_id, qtd_pedidos, valor_total_centavos, recorrente FROM dim_clientes)
UNION ALL
SELECT 'linhas', COUNT(*), NULL, NULL, NULL FROM dim_clientes HAVING COUNT(*) <> 4;
