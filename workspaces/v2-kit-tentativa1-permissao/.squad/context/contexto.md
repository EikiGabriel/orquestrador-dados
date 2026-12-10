# Contexto do projeto

> Mantido pelo agente `regras-negocio`.

## Fontes de dados
| Fonte | Sistema | Frequência | Volume aproximado | Dono |
|-------|---------|------------|-------------------|------|
| Pedidos (CSV, timestamps em UTC; reenvia pedidos e envia nova linha a cada mudança de status) | ERP → `data/raw/pedidos.csv` (dev) / bucket raw GCS | não informado | não informado (amostra dev: 11 linhas) | não informado |

## Consumidores e SLAs
| Consumidor | O que usa | SLA de frescor | Contato |
|------------|-----------|----------------|---------|
| BI / Controladoria | fct_vendas_diarias (relatório de vendas diárias, conciliado centavo a centavo) | não informado | Maria (Controladoria) |
| CRM | dim_clientes (identificação de cliente recorrente, sem CPF) | não informado | não informado |

## Log de decisões e contexto recebido
- 2026-12-09 — Ingeridas 7 regras de vendas da Controladoria (arquivo `regras-do-financeiro.md`), registradas como BR-001 a BR-009. ATIVAS: BR-001, BR-003, BR-004, BR-005, BR-006, BR-007, BR-009. PENDENTES: BR-002 (qual timestamp define o dia), BR-008 (frete não existe na origem). Sem conflitos com regras anteriores (catálogo estava vazio). Perguntas P1-P9 enviadas ao usuário. (fonte: Maria, Controladoria)
- 2026-12-09 — Respostas do usuário às perguntas P1-P9 ingeridas. Mudanças: BR-002 PENDENTE → ATIVA (dia = criado_em_utc em UTC-3 fixo); BR-001 com normalização TRIM+UPPER; BR-003 com empate ambíguo → falha; BR-004 com fato da fonte "valor vem com 2 casas"; BR-006 restrita a fct_*/dim_*, com IAM como AÇÃO HUMANA; BR-007 especificada (HMAC-SHA256, SALT_CLIENTE_ID, falha sem chave, dev=`salt-de-dev`); BR-009 sem linha em dim_clientes; **nova BR-010** (conteúdo de dim_clientes). BR-008 continua PENDENTE (pergunta para a Controladoria), mas não bloqueia: `valor` é usado como vem do ERP e nenhuma coluna de frete deve ser criada. Instrução geral do usuário: dúvidas novas de regra viram PREMISSA conservadora, sem inventar regra. (fonte: usuário, via coordenador)
- 2026-12-09 — Fato da fonte: `valor` do ERP vem com 2 casas decimais (informado pelo usuário).
- 2026-12-09 — Observação (não é auditoria formal): o código atual em `sql/` diverge de várias regras novas: `fct_vendas_diarias` agrupa por data UTC, soma em REAL, exclui só CANCELADO e não deduplica; `dim_clientes` expõe `cliente_cpf`. Esperar retrabalho em tarefa futura (modo G: dados pessoais + regras novas).

## Perguntas abertas
| ID | Regra | Pergunta | Situação |
|----|-------|----------|----------|
| P1 | BR-001 | Status com caixa diferente (ex.: `pago`) é PAGO? | RESPONDIDA 2026-12-09: normalizar TRIM+UPPER; PENDENTE não é venda |
| P2 | BR-002 | Dia da venda = criação ou pagamento? | RESPONDIDA 2026-12-09: criado_em_utc, UTC-3 fixo |
| P3 | BR-003 | Empate de `atualizado_em_utc` com conteúdo diferente? | RESPONDIDA 2026-12-09: pipeline/teste falha; cópias idênticas contam 1 vez |
| P4 | BR-004 | Valor com mais de 2 casas? | RESPONDIDA 2026-12-09: a fonte garante 2 casas; violação → teste falha (PREMISSA conservadora) |
| P5 | BR-006 | Grupo do "time de dados" / IAM? | RESPONDIDA 2026-12-09: AÇÃO HUMANA; na demo basta não haver CPF em fct_*/dim_* |
| P6 | BR-007 | Como o CRM identifica o cliente? | RESPONDIDA 2026-12-09: HMAC-SHA256 com SALT_CLIENTE_ID, hex minúsculo |
| P7 | BR-010 | Métricas de dim_clientes seguem as regras de venda? | RESPONDIDA 2026-12-09: só pagos, última versão, deduplicados |
| P8 | BR-008 | `valor` do ERP inclui frete? | **ABERTA**: pergunta para a Controladoria. Não bloqueia (valor usado como vem) |
| P9 | BR-009 | Vendas sem cliente em dim_clientes? | RESPONDIDA 2026-12-09: não aparecem; contam no fct |
| P10 | BR-010 | Cliente recorrente = 2+ pedidos pagos, sem janela? | **ABERTA**: confirmar com a Controladoria. Não bloqueia (PREMISSA em vigor) |

## Ações humanas (fora do escopo do squad)
- GRANTs/IAM restringindo raw e staging (com CPF) ao grupo do time de dados (BR-006).
- Gestão do valor de produção de `SALT_CLIENTE_ID` (BR-007).
