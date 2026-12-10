-- CA-7b/CA-23 / BR-004,BR-002,BR-006,BR-011: dinheiro e contagens são INTEGER (typeof), dia é 'YYYY-MM-DD' válido, valor_total é texto exato derivado dos centavos, cliente_id é 64 hex minúsculo, recorrente é 0/1.
SELECT 'fct linha invalida' AS problema, dia AS chave, typeof(qtd_pedidos) AS t_qtd, typeof(valor_total_centavos) AS t_centavos, valor_total
FROM fct_vendas_diarias
WHERE typeof(dia) <> 'text'
   OR dia NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
   OR date(dia) IS NOT dia
   OR typeof(qtd_pedidos) <> 'integer' OR qtd_pedidos < 1
   OR typeof(valor_total_centavos) <> 'integer' OR valor_total_centavos < 0
   OR typeof(valor_total) <> 'text'
   OR valor_total IS NOT printf('%d.%02d', valor_total_centavos / 100, valor_total_centavos % 100)
UNION ALL
SELECT 'dim linha invalida', CASE WHEN length(cliente_id) = 64 AND cliente_id NOT GLOB '*[^0-9a-f]*' THEN cliente_id ELSE '<cliente_id fora do formato: ocultado>' END, typeof(qtd_pedidos), typeof(valor_total_centavos), cliente_recorrente
FROM dim_clientes
WHERE typeof(cliente_id) <> 'text'
   OR length(cliente_id) <> 64
   OR cliente_id GLOB '*[^0-9a-f]*'
   OR typeof(qtd_pedidos) <> 'integer' OR qtd_pedidos < 1
   OR typeof(valor_total_centavos) <> 'integer' OR valor_total_centavos < 0
   OR typeof(cliente_recorrente) <> 'integer' OR cliente_recorrente NOT IN (0, 1);
