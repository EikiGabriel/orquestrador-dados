-- BR-003 (c): duas versões do mesmo pedido com o mesmo atualizado_em_utc e conteúdo diferente (comparado sem normalizar) = empate ambíguo, FALHA. 0 linhas = OK.
SELECT pedido_id, atualizado_em_utc, COUNT(*) AS versoes
FROM raw_pedidos
GROUP BY pedido_id, atualizado_em_utc
HAVING COUNT(DISTINCT COALESCE(cliente_cpf, '<null>') || '|' || COALESCE(status, '<null>') || '|'
                   || COALESCE(valor, '<null>') || '|' || COALESCE(criado_em_utc, '<null>')) > 1;
