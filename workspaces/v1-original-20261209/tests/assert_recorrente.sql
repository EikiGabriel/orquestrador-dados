-- CA-19 / BR-013 (PREMISSA): recorrente = 2 ou mais pedidos válidos, sem janela.
SELECT cliente_id, qtd_pedidos, recorrente
FROM dim_clientes
WHERE recorrente IS NOT (qtd_pedidos >= 2);
