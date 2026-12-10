-- BR-009 (P-1): todo cliente da dim tem ao menos 1 pedido pago
SELECT cliente_id FROM dim_clientes WHERE qtd_pedidos < 1 OR valor_total_centavos IS NULL;
