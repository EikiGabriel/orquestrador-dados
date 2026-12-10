-- BR-004 / BR-010 / BR-003: origem no formato acordado (valor texto com exatamente 2 casas, só dígitos e um ponto; CPF só dígitos . - espaço; sem empate ambíguo de versão); não imprime CPF
SELECT 'valor_fora_do_formato' AS problema, COALESCE(pedido_id, '?') AS detalhe
FROM raw_pedidos
WHERE valor IS NULL
   OR typeof(valor) <> 'text'
   OR valor NOT GLOB '[0-9]*.[0-9][0-9]'
   OR valor GLOB '*[^0-9.]*'
   OR length(valor) - length(REPLACE(valor, '.', '')) <> 1
UNION ALL
SELECT 'cpf_caractere_invalido', COALESCE(pedido_id, '?')
FROM raw_pedidos
WHERE cliente_cpf IS NOT NULL
  AND (typeof(cliente_cpf) <> 'text' OR TRIM(cliente_cpf) GLOB '*[^0-9. -]*')
UNION ALL
SELECT 'empate_ambiguo_de_versao', COALESCE(pedido_id, '?') || ' @ ' || COALESCE(atualizado_em_utc, '?')
FROM raw_pedidos
GROUP BY pedido_id, atualizado_em_utc
HAVING COUNT(DISTINCT COALESCE(cliente_cpf, '<null>') || '|' || COALESCE(status, '<null>') || '|'
                   || COALESCE(valor, '<null>') || '|' || COALESCE(criado_em_utc, '<null>')) > 1;
