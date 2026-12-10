-- BR-002: dia da venda = criado_em_utc convertido para UTC-3 fixo (nunca atualizado_em_utc)
SELECT 'stg' AS onde, pedido_id AS chave FROM stg_pedidos
WHERE dia_venda IS NOT DATE(criado_em_utc, '-3 hours')
UNION ALL
SELECT 'fct', dia FROM fct_vendas_diarias
WHERE dia NOT IN (SELECT DATE(criado_em_utc, '-3 hours') FROM stg_pedidos WHERE status = 'PAGO');
