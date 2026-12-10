-- CA-33,CA-35,CA-36 / BR-009,010: multiconjunto (qtd, valor, recorrente) por cliente em dim_clientes = recalculado do raw por CPF so digitos (pagos vigentes, dedup, sem CPF vazio)
WITH r AS (
  SELECT DISTINCT CAST(TRIM(pedido_id) AS INTEGER) AS pid,
         NULLIF(REPLACE(REPLACE(REPLACE(REPLACE(TRIM(COALESCE(cliente_cpf,'')),'.',''),'-',''),' ',''),'/',''),'') AS cpf,
         UPPER(TRIM(status)) AS st, CAST(REPLACE(TRIM(valor),'.','') AS INTEGER) AS cent, TRIM(atualizado_em_utc) AS atu
  FROM raw_pedidos),
v AS (SELECT r.* FROM r WHERE julianday(r.atu) = (SELECT MAX(julianday(r2.atu)) FROM r r2 WHERE r2.pid = r.pid)),
c AS (SELECT cpf, COUNT(*) AS q, SUM(cent) AS s, CASE WHEN COUNT(*) >= 2 THEN 1 ELSE 0 END AS rec FROM v WHERE st = 'PAGO' AND cpf IS NOT NULL GROUP BY cpf),
eo AS (SELECT q, s, rec, COUNT(*) AS n FROM c GROUP BY 1, 2, 3),
ed AS (SELECT qtd_pedidos AS q, valor_total_centavos AS s, recorrente AS rec, COUNT(*) AS n FROM dim_clientes GROUP BY 1, 2, 3)
SELECT 'dim_sobra', * FROM (SELECT * FROM ed EXCEPT SELECT * FROM eo)
UNION ALL
SELECT 'dim_falta', * FROM (SELECT * FROM eo EXCEPT SELECT * FROM ed);
