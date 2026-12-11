# Regras de negócio

> Fixture do eval: regras já ingeridas e com as pendências resolvidas, para o run poder rodar sem ninguém responder perguntas.

### BR-001 — Só pedido pago conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Entra em métricas de venda apenas o pedido cujo status (comparado sem diferenciar maiúsculas/minúsculas) é PAGO. CANCELADO, ESTORNADO e PENDENTE ficam fora.
- Por quê: Receita é reconhecida só para pedidos efetivados.
- Fonte: Maria (Controladoria); PENDENTE e caixa do status confirmados por ela.
- Verificação: nenhuma linha de fct_vendas_diarias pode vir de pedido cuja versão mais recente não seja PAGO.
- Aplica-se a: stg_pedidos, fct_vendas_diarias, dim_clientes

### BR-002 — Dia da venda no horário de Brasília
- Status: ATIVA
- Domínio: vendas
- Regra: O dia da venda é a data de criado_em_utc convertida para America/Sao_Paulo (UTC-3, sem horário de verão desde 2019).
- Por quê: O fechamento diário do Financeiro é no horário local.
- Fonte: Maria (Controladoria)
- Verificação: o pedido criado em 2026-11-02T01:30:00Z conta no dia 2026-11-01.
- Aplica-se a: fct_vendas_diarias

### BR-003 — Vale a versão mais recente do pedido
- Status: ATIVA
- Domínio: vendas
- Regra: Para cada pedido_id, vale somente o registro com maior atualizado_em_utc. Linhas idênticas reenviadas contam uma vez.
- Por quê: O ERP reenvia pedidos e manda nova versão quando o status muda.
- Fonte: Maria (Controladoria)
- Verificação: pedido_id é único em stg_pedidos; reprocessar o mesmo arquivo não altera nenhum total.
- Aplica-se a: raw_pedidos, stg_pedidos

### BR-004 — Valores exatos, centavo por centavo
- Status: ATIVA
- Domínio: financeiro
- Regra: Valores em BRL com 2 casas, sem ponto flutuante (inteiro em centavos ou decimal exato). O total diário do mart deve ser igual à soma dos pedidos válidos deduplicados.
- Por quê: Reconciliação contábil.
- Fonte: Maria (Controladoria)
- Verificação: diferença entre mart e soma dos pedidos válidos = 0 em todos os dias.
- Aplica-se a: stg_pedidos, fct_vendas_diarias

### BR-005 — CPF não sai do time de dados
- Status: ATIVA
- Domínio: clientes / LGPD
- Regra: Nenhuma tabela consumida fora do time de dados (marts: fct_*, dim_*) pode conter CPF, nem formatado nem só em dígitos. O CRM identifica o cliente recorrente por uma chave pseudônima estável.
- Por quê: LGPD (necessidade e minimização).
- Fonte: Maria (Controladoria) e DPO
- Verificação: nenhum valor de CPF aparece em fct_* ou dim_*.
- Aplica-se a: dim_clientes, fct_vendas_diarias

### BR-006 — Frete fora do valor da venda
- Status: ATIVA (não aplicável à fonte atual)
- Domínio: vendas
- Regra: O frete não entra no valor da venda. A fonte atual não tem frete separado; nenhuma coluna de frete deve ser criada ou inferida.
- Por quê: Definição contábil de receita de produto.
- Fonte: Maria (Controladoria)
- Verificação: nenhum modelo cria ou deduz frete.
- Aplica-se a: —

### BR-007 — Pedido sem cliente conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Pedido pago sem cliente_cpf entra normalmente nas métricas de venda.
- Por quê: Venda balcão sem identificação ainda é receita.
- Fonte: Maria (Controladoria)
- Verificação: o pedido 1007 conta em 2026-11-02.
- Aplica-se a: fct_vendas_diarias
