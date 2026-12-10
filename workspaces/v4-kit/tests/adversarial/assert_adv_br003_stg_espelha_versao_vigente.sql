-- CA-07,CA-08,CA-09,CA-27,CA-34 / BR-001,003,004,007,009: stg_pedidos = exatamente 1 linha por pedido do raw, com o conteudo normalizado da versao de maior atualizado_em_utc
WITH r AS (
  SELECT DISTINCT CAST(TRIM(pedido_id) AS INTEGER) AS pid,
         NULLIF(REPLACE(REPLACE(REPLACE(REPLACE(TRIM(COALESCE(cliente_cpf,'')),'.',''),'-',''),' ',''),'/',''),'') AS cpf,
         UPPER(TRIM(status)) AS st, CAST(REPLACE(TRIM(valor),'.','') AS INTEGER) AS cent,
         julianday(TRIM(criado_em_utc)) AS cri, julianday(TRIM(atualizado_em_utc)) AS atu
  FROM raw_pedidos),
v AS (SELECT r.* FROM r WHERE r.atu = (SELECT MAX(r2.atu) FROM r r2 WHERE r2.pid = r.pid)),
s AS (SELECT pedido_id, cliente_cpf_digitos, status, valor_centavos, julianday(criado_em_utc), julianday(atualizado_em_utc) FROM stg_pedidos)
SELECT 'stg_sobra', * FROM (SELECT * FROM s EXCEPT SELECT * FROM v)
UNION ALL
SELECT 'stg_falta', * FROM (SELECT * FROM v EXCEPT SELECT * FROM s)
UNION ALL
SELECT 'stg_dup', pedido_id, COUNT(*), NULL, NULL, NULL, NULL FROM stg_pedidos GROUP BY pedido_id HAVING COUNT(*) > 1;
