-- CA-05,CA-06 / BR-002: dia_venda da staging = DATE(criado_em_utc) em UTC-3 fixo (nao usa atualizado_em, nao usa UTC); todo dia de fct vem de criacao convertida
SELECT 'stg', pedido_id, dia_venda FROM stg_pedidos WHERE dia_venda IS NOT DATE(criado_em_utc, '-3 hours')
UNION ALL
SELECT 'fct', NULL, dia FROM fct_vendas_diarias WHERE dia NOT IN (SELECT DATE(criado_em_utc, '-3 hours') FROM stg_pedidos WHERE status = 'PAGO');
