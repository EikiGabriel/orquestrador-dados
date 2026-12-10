-- CA-34 / BR-015, RT-2 (origem BR-AUD-004): criado_em_utc e atualizado_em_utc do raw
-- estão no formato ISO-8601 UTC fixo YYYY-MM-DDTHH:MM:SSZ (sufixo Z, sem frações).
-- BR-004 (MAX de texto) e BR-003 (DATE(..., '-3 hours')) dependem disso.
-- Não é fail-fast (D-7): o pipeline não converte nem corrige; este teste falha.
-- O GLOB não valida o calendário (ex.: mês 13); isso não foi pedido (BR-015).
-- A saída devolve só pedido_id e o nome da coluna (P-12).
SELECT pedido_id, 'criado_em_utc' AS coluna
FROM raw_pedidos
WHERE criado_em_utc IS NULL
   OR criado_em_utc NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'

UNION ALL

SELECT pedido_id, 'atualizado_em_utc'
FROM raw_pedidos
WHERE atualizado_em_utc IS NULL
   OR atualizado_em_utc NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z';
