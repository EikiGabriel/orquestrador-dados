-- BR-011: nenhuma versão (pedido_id, atualizado_em_utc) com conteúdo diferente depois da
-- normalização do pipeline (so_digitos no CPF, valor em centavos). pedidos_normalizados é a
-- view TEMP de sql/00_normalizacao, criada por scripts/run_tests.py.
SELECT pedido_id, MIN(atualizado_em_utc) AS atualizado_em_utc
FROM pedidos_normalizados
GROUP BY pedido_id, julianday(atualizado_em_utc)
HAVING COUNT(*) > 1;
