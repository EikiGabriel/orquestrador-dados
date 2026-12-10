-- BR-011 / PR-7 (CA-14, PREMISSA): cliente_recorrente = 1 sse qtd_pedidos (pagos) >= 2; domínio {0,1}.
SELECT cliente_id, qtd_pedidos, cliente_recorrente
FROM dim_clientes
WHERE cliente_recorrente IS NULL
   OR cliente_recorrente NOT IN (0, 1)
   OR cliente_recorrente <> (qtd_pedidos >= 2);
