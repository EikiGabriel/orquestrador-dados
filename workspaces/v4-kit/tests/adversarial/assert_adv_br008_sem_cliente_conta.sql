-- CA-29,CA-31,CA-33 / BR-008,009: (qtd e valor de fct) - (qtd e valor de dim) = pagos vigentes sem CPF, recalculado do raw
WITH r AS (
  SELECT DISTINCT CAST(TRIM(pedido_id) AS INTEGER) AS pid,
         NULLIF(REPLACE(REPLACE(REPLACE(REPLACE(TRIM(COALESCE(cliente_cpf,'')),'.',''),'-',''),' ',''),'/',''),'') AS cpf,
         UPPER(TRIM(status)) AS st, CAST(REPLACE(TRIM(valor),'.','') AS INTEGER) AS cent, TRIM(atualizado_em_utc) AS atu
  FROM raw_pedidos),
v AS (SELECT r.* FROM r WHERE julianday(r.atu) = (SELECT MAX(julianday(r2.atu)) FROM r r2 WHERE r2.pid = r.pid)),
x AS (SELECT COUNT(*) AS q, COALESCE(SUM(cent),0) AS s FROM v WHERE st = 'PAGO' AND cpf IS NULL)
SELECT 'qtd', (SELECT SUM(qtd_pedidos) FROM fct_vendas_diarias) - (SELECT SUM(qtd_pedidos) FROM dim_clientes), x.q FROM x
 WHERE (SELECT SUM(qtd_pedidos) FROM fct_vendas_diarias) - (SELECT SUM(qtd_pedidos) FROM dim_clientes) IS NOT x.q
UNION ALL
SELECT 'valor', (SELECT SUM(valor_total_centavos) FROM fct_vendas_diarias) - (SELECT SUM(valor_total_centavos) FROM dim_clientes), x.s FROM x
 WHERE (SELECT SUM(valor_total_centavos) FROM fct_vendas_diarias) - (SELECT SUM(valor_total_centavos) FROM dim_clientes) IS NOT x.s;
