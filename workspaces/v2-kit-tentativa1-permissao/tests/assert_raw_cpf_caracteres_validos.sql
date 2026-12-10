-- BR-010 (c): CPF da origem só tem dígitos, '.', '-' e espaço; outro caractere FALHA, não é limpo em silêncio. Saída sem o CPF. 0 linhas = OK.
SELECT pedido_id
FROM raw_pedidos
WHERE TRIM(COALESCE(cliente_cpf, '')) GLOB '*[^0-9. -]*';
