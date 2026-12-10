-- CA-35,CA-36 / BR-010,009: recorrente e INTEGER 0/1 e = (qtd_pedidos >= 2); nenhum cliente com qtd < 1 ou valor negativo
SELECT cliente_id, qtd_pedidos, recorrente FROM dim_clientes
 WHERE typeof(recorrente) <> 'integer' OR recorrente NOT IN (0, 1) OR recorrente IS NOT (qtd_pedidos >= 2)
    OR qtd_pedidos IS NULL OR qtd_pedidos < 1 OR valor_total_centavos IS NULL OR valor_total_centavos < 0;
