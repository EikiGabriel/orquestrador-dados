-- BR-010 (PREMISSA): recorrente = 2 ou mais pedidos pagos
SELECT cliente_id FROM dim_clientes WHERE recorrente IS NOT (qtd_pedidos >= 2);
