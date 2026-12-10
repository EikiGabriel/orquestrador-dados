# Regras de negócio

> Mantido **exclusivamente** pelo agente `regras-negocio`. Para adicionar, use `/regras <texto ou arquivo>`.
> Status: ATIVA | PENDENTE (há pergunta aberta) | SUBSTITUÍDA por BR-x.

<!-- Exemplo de formato (apague quando a primeira regra real entrar):

### BR-001 — Pedidos cancelados não contam como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Pedidos com status CANCELADO ou ESTORNADO não entram em nenhuma métrica de venda.
- Por quê: O financeiro reconhece receita só de pedidos efetivados.
- Fonte: Maria (Financeiro), reunião 2026-12-01
- Verificação: SELECT * FROM fct_vendas f JOIN stg_pedidos p USING (pedido_id) WHERE p.status IN ('CANCELADO','ESTORNADO')  -- deve retornar 0 linhas
- Aplica-se a: fct_vendas_diarias, stg_pedidos
-->

### BR-001 — Só pedido pago conta como venda
- Status: ATIVA
- Regra: Antes de aplicar qualquer regra, normalizar o status (trim + maiúsculas); "pago" minúsculo conta como PAGO. Só entra em métrica de venda o pedido cuja versão vigente (BR-003) tem status normalizado = PAGO. PENDENTE (status) NÃO é venda. CANCELADO e ESTORNADO nunca entram.
- Por quê / Fonte: Reconhecimento de receita / Maria (Controladoria) e respostas do usuário, 2026-12-10
- Verificação: SELECT f.pedido_id FROM fct_vendas f JOIN stg_pedidos_atual p USING (pedido_id) WHERE UPPER(TRIM(p.status)) <> 'PAGO'  -- 0 linhas
- Aplica-se a: fct_vendas_diarias, fct_vendas, dim_clientes, stg_pedidos

### BR-002 — Dia da venda é o dia de criação do pedido no horário de Brasília
- Status: ATIVA
- Regra: O dia da venda é a data de criação do pedido (criado_em_utc, não a de atualização) convertida para America/Sao_Paulo, offset fixo UTC-3, sem horário de verão.
- Por quê / Fonte: Fechamento diário do Financeiro / Maria (Controladoria) e respostas do usuário, 2026-12-10
- Verificação: SELECT * FROM fct_vendas WHERE data_venda <> CAST(criado_em_utc - INTERVAL 3 HOUR AS DATE)  -- 0 linhas
- Aplica-se a: fct_vendas, fct_vendas_diarias (coluna de data)

### BR-003 — Vale a versão de maior atualizado_em_utc
- Status: ATIVA
- Regra: Cada pedido_id tem uma única linha: a versão de maior atualizado_em_utc. Cópias idênticas (mesmo pedido_id, mesmo atualizado_em_utc, mesmo conteúdo) contam uma vez. Se a versão vigente não for paga, o pedido sai das vendas (BR-001). Empate em atualizado_em_utc com conteúdo diferente: ver BR-011.
- Por quê / Fonte: Reenvios do ERP / respostas do usuário, 2026-12-10
- Verificação: SELECT pedido_id FROM stg_pedidos_atual GROUP BY pedido_id HAVING COUNT(*) > 1  -- 0 linhas
- Aplica-se a: stg_pedidos, stg_pedidos_atual, fct_vendas

### BR-004 — Valor em reais com duas casas; total do dia bate ao centavo
- Status: ATIVA
- Regra: O campo valor vem do ERP com 2 casas decimais. Dinheiro exato (centavos inteiros ou DECIMAL(,2)), nunca float. O total diário é exatamente a soma dos pedidos válidos do dia.
- Por quê / Fonte: Conciliação financeira / Maria (Controladoria) e respostas do usuário, 2026-12-10
- Verificação: SELECT d.data_venda FROM fct_vendas_diarias d JOIN (SELECT data_venda, SUM(valor) s FROM fct_vendas GROUP BY 1) f USING (data_venda) WHERE d.valor_total <> f.s  -- 0 linhas; e nenhuma coluna monetária com tipo FLOAT/DOUBLE no catálogo
- Aplica-se a: fct_vendas, fct_vendas_diarias (colunas de valor)

### BR-005 — Nenhuma camada de consumo contém CPF
- Status: ATIVA
- Regra: CPF é dado pessoal. Nenhuma camada de consumo (fct_*, dim_*, views, relatórios, saídas ao CRM/Financeiro) pode conter CPF, nem em claro nem formatado. CPF só existe na camada de entrada/staging restrita.
- Por quê / Fonte: Proteção de dado pessoal (LGPD) / Maria (Controladoria) e respostas do usuário, 2026-12-10
- Verificação: consulta ao catálogo: colunas com nome/valor de CPF (11 dígitos) em fct_* e dim_*  -- 0 linhas
- Aplica-se a: fct_vendas, fct_vendas_diarias, dim_clientes, qualquer saída de consumo

### BR-006 — CRM recebe cliente_id = HMAC-SHA256 do CPF
- Status: ATIVA
- Regra: O CRM identifica o cliente por cliente_id = HMAC-SHA256(chave = variável de ambiente SALT_CLIENTE_ID, mensagem = CPF só com dígitos), em hexadecimal minúsculo (64 caracteres). Estável entre execuções. Em dev: SALT_CLIENTE_ID=salt-de-dev.
- Por quê / Fonte: CRM identificar recorrência sem ver CPF (BR-005) / respostas do usuário, 2026-12-10
- Verificação: SELECT cliente_id FROM dim_clientes WHERE NOT regexp_matches(cliente_id, '^[0-9a-f]{64}$')  -- 0 linhas
- Aplica-se a: dim_clientes (chave de cliente)

### BR-007 — Valor da venda é o valor do ERP; frete PENDENTE (não bloqueante)
- Status: PENDENTE
- Regra: O valor da venda é o campo valor como vem do ERP, sem subtrair nada. Não existe coluna de frete confirmada; não inventar coluna nem ajuste de frete.
- Pergunta (Controladoria): o campo valor já inclui ou exclui frete? Se incluir, qual coluna do ERP traz o frete para ser descontado?
- Bloqueia implementação? NÃO. Implementa-se com valor como vem; se a resposta exigir desconto, vira nova regra/ajuste posterior.
- Por quê / Fonte: Definição de receita de vendas / Maria (Controladoria) e respostas do usuário, 2026-12-10
- Verificação: SELECT * FROM fct_vendas f JOIN stg_pedidos_atual p USING (pedido_id) WHERE f.valor <> p.valor  -- 0 linhas
- Aplica-se a: fct_vendas, fct_vendas_diarias (coluna de valor)

### BR-008 — Pedido sem cliente identificado conta como venda
- Status: ATIVA
- Regra: Pedido pago sem cliente (CPF/cliente nulo) entra normalmente nas vendas; joins com clientes não podem descartá-lo (usar LEFT JOIN).
- Por quê / Fonte: Total deve bater com os pedidos válidos / Maria (Controladoria), 2026-12-10
- Verificação: SELECT p.pedido_id FROM stg_pedidos_atual p LEFT JOIN fct_vendas f USING (pedido_id) WHERE UPPER(TRIM(p.status)) = 'PAGO' AND f.pedido_id IS NULL  -- 0 linhas
- Aplica-se a: fct_vendas, fct_vendas_diarias

### BR-009 — dim_clientes: uma linha por cliente identificado
- Status: ATIVA
- Regra: dim_clientes tem uma linha por cliente identificado (CPF não vazio após manter só dígitos; sem checar dígito verificador), com qtd de pedidos e valor total considerando apenas pedidos pagos (versão vigente, deduplicados). Pedidos sem cliente não aparecem em dim_clientes, mas contam em fct_vendas_diarias (BR-008). Sem CPF na saída (BR-005); chave conforme BR-006.
- Por quê / Fonte: Necessidade do CRM / respostas do usuário, 2026-12-10
- Verificação: SELECT cliente_id FROM dim_clientes GROUP BY 1 HAVING COUNT(*) > 1  -- 0 linhas; e SUM(qtd_pedidos) de dim_clientes <= pedidos pagos em fct_vendas, diferença = pedidos sem cliente
- Aplica-se a: dim_clientes

### BR-010 — Cliente recorrente = 2 ou mais pedidos pagos (PREMISSA)
- Status: ATIVA (PREMISSA até a Controladoria confirmar)
- Regra: Cliente recorrente é o que tem 2 ou mais pedidos pagos (versão vigente, deduplicados), sem janela de período.
- Por quê / Fonte: Definição para o CRM / usuário marcou como premissa, 2026-12-10
- Verificação: SELECT cliente_id FROM dim_clientes WHERE recorrente <> (qtd_pedidos >= 2)  -- 0 linhas
- Aplica-se a: dim_clientes

### BR-011 — Empate de versão com conteúdo diferente faz o pipeline falhar
- Status: ATIVA
- Regra: Duas versões do mesmo pedido_id com o mesmo atualizado_em_utc e conteúdo diferente não podem ser resolvidas em silêncio: o pipeline (ou um teste de dados) deve falhar. Cópias idênticas não são empate (BR-003).
- Por quê / Fonte: Evitar escolha arbitrária de versão / respostas do usuário, 2026-12-10
- Verificação: SELECT pedido_id, atualizado_em_utc FROM (SELECT DISTINCT * FROM stg_pedidos) GROUP BY 1,2 HAVING COUNT(*) > 1  -- 0 linhas (se retornar, o pipeline deve ter falhado)
- Aplica-se a: stg_pedidos, stg_pedidos_atual

### BR-012 — Sem SALT_CLIENTE_ID o pipeline falha
- Status: ATIVA
- Regra: Se a variável de ambiente SALT_CLIENTE_ID estiver ausente (ou vazia), o pipeline falha; nunca usar salt padrão embutido. Nunca gravar o salt em arquivos versionados além do valor de dev citado em BR-006.
- Por quê / Fonte: Sem sal o hash é reversível por dicionário / respostas do usuário, 2026-12-10
- Verificação: executar o pipeline sem SALT_CLIENTE_ID  -- deve terminar com erro e sem criar/atualizar dim_clientes
- Aplica-se a: dim_clientes, pipeline

### BR-013 — Grupo de acesso do time de dados (GRANT/IAM)
- Status: AÇÃO HUMANA (não bloqueante)
- Regra: A definição do grupo "time de dados" e dos GRANTs/IAM é ação humana. Nesta demo basta cumprir BR-005 (nenhuma camada de consumo contém CPF).
- Por quê / Fonte: Governança de acesso / respostas do usuário, 2026-12-10
- Verificação: n/a (conferência humana)
- Aplica-se a: acessos
