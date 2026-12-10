-- BR-009 (CA-12): status na stg = UPPER(TRIM(status do raw)) da versão escolhida.
SELECT 'status não normalizado' AS problema, pedido_id, status
FROM stg_pedidos
WHERE status IS NULL OR status <> UPPER(TRIM(status))
UNION ALL
SELECT 'status da stg não corresponde ao raw normalizado', s.pedido_id, s.status
FROM stg_pedidos s
WHERE NOT EXISTS (
    SELECT 1 FROM raw_pedidos r
    WHERE r.pedido_id = s.pedido_id
      AND r.atualizado_em_utc = s.atualizado_em_utc
      AND UPPER(TRIM(r.status)) = s.status
);
