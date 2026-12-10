-- BR-007: valor da staging = campo valor do ERP (sem frete nem outro ajuste)
SELECT s.pedido_id FROM stg_pedidos s
JOIN raw_pedidos r ON CAST(TRIM(r.pedido_id) AS INTEGER) = s.pedido_id
                  AND julianday(r.atualizado_em_utc) = julianday(s.atualizado_em_utc)
WHERE s.valor_centavos <> CAST(REPLACE(TRIM(r.valor), '.', '') AS INTEGER);
