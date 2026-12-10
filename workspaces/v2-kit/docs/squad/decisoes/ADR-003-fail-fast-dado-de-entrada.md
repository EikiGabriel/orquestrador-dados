# ADR-003: falha imediata (fail-fast) em dado de entrada inválido

- **Status:** aceita. Política fixa do humano, item 2. Regras: PR-2, PR-8, PR-9, PR-13.
- **Contexto:** descartar, arredondar ou corrigir dado inválido em silêncio publica número errado (ex.: um pedido pago com status `PAG0` sumiria do total).
- **Decisão:** dado de entrada inválido faz o build falhar e **nada é publicado**. Cobre: cabeçalho do CSV; `valor` fora de `^[0-9]+\.[0-9]{2}$` ou que não cabe em 64 bits; timestamp fora de `YYYY-MM-DDTHH:MM:SSZ`; `pedido_id` vazio ou com espaço nas bordas; **status fora de {PAGO, CANCELADO, ESTORNADO, PENDENTE}** após `UPPER(TRIM)` (inclui `PAGO` + TAB, NBSP, vazio, NULL). ` Pago ` é aceito. Ambiente (salt, `DATA_INICIO`) é validado antes de abrir o banco. Exit 3 para dado, 2 para ambiente. Mensagens citam `pedido_id`, nunca CPF, status ou salt.
- **Alternativas:** quarentena das linhas ruins e publicação do resto (publica total parcial); correção automática (esconde erro da fonte).
- **Consequências:** uma linha ruim bloqueia a publicação inteira; a correção é na fonte. Zeros à esquerda com mais de 22 caracteres antes do ponto também são rejeitados (REV-010): informar a Controladoria junto com PB-1.
