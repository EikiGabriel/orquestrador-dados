# Contexto do projeto

> Mantido pelo agente `regras-negocio`.

## Fontes de dados
| Fonte | Sistema | Frequência | Volume aproximado | Dono |
|-------|---------|------------|-------------------|------|
| pedidos (CSV, timestamps em UTC, com reenvios e versões por mudança de status) | ERP → `data/raw/pedidos.csv` → `raw_pedidos` | não informada | não informado (amostra dev: ~11 linhas) | não informado |

## Consumidores e SLAs
| Consumidor | O que usa | SLA de frescor | Contato |
|------------|-----------|----------------|---------|
| Controladoria / BI | fct_vendas_diarias (relatório de vendas diárias) | não informado | Maria (Controladoria) |
| CRM | dim_clientes (identificar cliente recorrente, sem CPF) | não informado | não informado |

## Log de decisões e contexto recebido
- 2026-12-09: Ingeridas as regras de vendas da Controladoria (arquivo `regras-do-financeiro.md`, fonte: Maria). Ficaram 13 regras: ATIVAS BR-001, 003, 005, 007, 008, 010, 012. PENDENTES BR-002 (grafia do status), 004 (evento que define o dia), 006 (desempate de versões), 009 (frete sem coluna na fonte), 011 (método de pseudonimização do CPF), 013 (pedido sem cliente no dim_clientes). Premissas registradas: recência por `atualizado_em_utc`, recálculo integral de dias passados, UTC-3 fixo, CPF normalizado em 11 dígitos. (fonte: Maria, Controladoria)
- 2026-12-09: Pergunta aberta sem BR: as métricas de dim_clientes (qtd_pedidos, valor_total) seguem os mesmos filtros de venda (só PAGO, dedup)? (fonte: lacuna da ingestão)
- 2026-12-09 (2ª ingestão): Respostas do usuário às perguntas abertas. Resolvidas e agora ATIVAS: BR-002 (normalizar status com trim + maiúsculas), BR-004 (dia = criado_em_utc em UTC-3 fixo), BR-006 (conflito de versão faz o pipeline ou um teste falhar), BR-011 (cliente_id = HMAC-SHA256 com env SALT_CLIENTE_ID, falha sem a chave, dev = `salt-de-dev`), BR-013 (sem cliente fica fora de dim_clientes). Novas regras: BR-014 (métricas de dim_clientes só de pedidos válidos) e BR-015 (recorrente = 2 ou mais pedidos pagos, sem janela, PREMISSA até a Controladoria confirmar). BR-009 (frete) continua PENDENTE sem bloquear: usa o valor do ERP como vem. BR-010 passa a valer para toda camada de consumo (fct_*/dim_*), inclusive CPF mascarado. O controle de acesso do time de dados (GRANTs/IAM) é AÇÃO HUMANA. A pergunta sobre as métricas de dim_clientes ficou resolvida por BR-014. (fonte: usuário)
- 2026-12-09 (2ª ingestão): Premissas conservadoras registradas: conflito de versão compara todos os campos depois de normalizar; "só dígitos" remove tudo que não for 0-9; só entram em dim_clientes clientes com ≥ 1 pedido pago; flag de recorrência é opcional e, se existir, tem que ser igual a `qtd_pedidos >= 2`; nomes de colunas dos marts seguem o contrato do run.
- 2026-12-09 (2ª ingestão): Pendência externa: BR-009, a pergunta sobre frete, segue para a Controladoria. BR-015 precisa da confirmação da Controladoria.
- 2026-12-09: Observação para BRIEF/AUDITAR (não é decisão): o código atual diverge das regras ATIVAS. `fct_vendas_diarias.sql` filtra só `<> 'CANCELADO'`, agrupa a data em UTC, não deduplica e soma REAL. `stg_pedidos.sql` faz cast para REAL. `dim_clientes.sql` expõe `cliente_cpf`.
