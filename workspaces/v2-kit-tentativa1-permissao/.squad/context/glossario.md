# Glossário de negócio

> Mantido pelo agente `regras-negocio`.

| Termo de negócio | Definição | Onde aparece nos dados | Regras relacionadas |
|------------------|-----------|------------------------|---------------------|
| Pedido | Ordem de compra enviada pelo ERP, identificada por `pedido_id`. Pode chegar várias vezes (reenvio ou mudança de status). | `raw_pedidos.pedido_id`, `stg_pedidos.pedido_id` | BR-003 |
| Versão do pedido | Cada linha recebida do ERP para um mesmo `pedido_id`. A versão vigente é a de maior `atualizado_em_utc`. Cópias idênticas valem como uma. Empate com conteúdo diferente faz o pipeline ou o teste falhar. | `raw_pedidos.atualizado_em_utc` | BR-003 |
| Status normalizado | `UPPER(TRIM(status))`, aplicado antes de qualquer regra. | `raw_pedidos.status` (ex.: `pago` → `PAGO`) | BR-001 |
| Pedido pago | Pedido cuja versão vigente tem status normalizado PAGO. | `UPPER(TRIM(status)) = 'PAGO'` | BR-001 |
| Cancelado | Nunca é venda. | `CANCELADO` | BR-001 |
| Estornado | Pagamento devolvido; nunca é venda. | `ESTORNADO` | BR-001 |
| Pendente | Ainda não pago; não é venda. | `PENDENTE` | BR-001 |
| Pedido válido / Venda | Versão vigente de um pedido, com status normalizado PAGO, com ou sem cliente identificado. | CTE `validos` em regras.md | BR-001, BR-003, BR-009 |
| Dia da venda | Data de `criado_em_utc` convertida para o horário de Brasília. | `DATE(criado_em_utc, '-3 hours')` → `fct_vendas_diarias.dia` | BR-002 |
| Horário de Brasília | America/Sao_Paulo, tratado como UTC-3 fixo, sem horário de verão. | conversão de `criado_em_utc` | BR-002 |
| Valor da venda | Valor do pedido em BRL, como vem do ERP (2 casas, fato da fonte), em representação exata. Se inclui frete ainda está em aberto (BR-008). | `raw_pedidos.valor` (texto) → centavos inteiros (`*_centavos`) | BR-004, BR-005, BR-008 |
| Total do dia | Soma exata dos valores dos pedidos válidos do dia. | `fct_vendas_diarias.valor_total_centavos` | BR-005 |
| Frete | Custo de entrega; não compõe a venda. Não existe na origem atual; nenhuma coluna deve ser criada. | — (P8 em aberto) | BR-008 |
| CPF | Dado pessoal do cliente. Proibido em `fct_*` e `dim_*`. | `raw_pedidos.cliente_cpf`, `stg_pedidos.cliente_cpf` (com máscara `000.000.000-00`) | BR-006, BR-007 |
| CPF só dígitos | CPF sem '.', '-' e espaços; o dígito verificador não é checado. | derivado de `cliente_cpf` | BR-007, BR-010 |
| cliente_id | HMAC-SHA256(chave = `SALT_CLIENTE_ID`, mensagem = CPF só dígitos), em hex minúsculo com 64 caracteres. | `dim_clientes.cliente_id` | BR-007, BR-010 |
| SALT_CLIENTE_ID | Variável de ambiente com a chave do HMAC. Obrigatória: sem ela o pipeline falha. Em dev: `salt-de-dev`. | ambiente de execução de `scripts/run_pipeline.py` | BR-007 |
| Cliente identificado | Pedido cujo CPF só com dígitos não é vazio. | `cliente_cpf` | BR-009, BR-010 |
| Cliente não identificado | CPF nulo ou vazio. Conta em `fct_vendas_diarias`, não aparece em `dim_clientes`. | ex.: pedido 1007 | BR-009 |
| Cliente recorrente | Cliente com 2 ou mais pedidos pagos, sem janela de período (PREMISSA até a Controladoria confirmar). | `dim_clientes.qtd_pedidos >= 2` | BR-010 |
| Camada de consumo | Tabelas e visões `fct_*` e `dim_*` entregues a BI e CRM. | `fct_vendas_diarias`, `dim_clientes` | BR-006 |
| Time de dados | Único grupo que pode ver CPF. Grupo e GRANTs/IAM são AÇÃO HUMANA, fora do escopo do squad. | IAM (fora do repo da demo) | BR-006 |
| Controladoria / Financeiro | Área dona das regras de vendas (contato: Maria). | — | BR-001..BR-010 |
