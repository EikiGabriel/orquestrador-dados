# Contexto do projeto

> Mantido pelo agente `regras-negocio`.

## Fontes de dados
| Fonte | Sistema | Frequência | Volume aproximado | Dono |
|-------|---------|------------|-------------------|------|
| Pedidos (CSV, timestamps em UTC, com reenvios) | ERP → GCS bucket raw → raw_pedidos | não informada | amostra de dev: 11 linhas / 9 pedidos | não informado |

## Consumidores e SLAs
| Consumidor | O que usa | SLA de frescor | Contato |
|------------|-----------|----------------|---------|
| Financeiro / Controladoria (relatório de vendas diárias, via BI) | fct_vendas_diarias | não informado | Maria (Controladoria) |
| CRM | dim_clientes (identificação de cliente recorrente, sem CPF) | não informado | não informado |

## Log de decisões e contexto recebido
- 2026-12-09 — Ingeridas as regras do Financeiro (`regras-do-financeiro.md`). Criadas BR-001..BR-009. Ativas: BR-001 (só pago), BR-003 (versão mais recente), BR-004 (centavo exato), BR-005 (CPF restrito), BR-008 (sem cliente conta). Pendentes: BR-002 (qual instante define o dia), BR-006 (pseudonimização para o CRM), BR-007 (frete sem coluna na fonte), BR-009 (status `pago` minúsculo; vem dos dados, não do negócio). (fonte: Maria, Controladoria)
- 2026-12-09 (rodada 2) — O usuário respondeu às perguntas abertas.
  - Resolvidas: BR-002 (dia pela criação, UTC-3 fixo), BR-006 (cliente_id = HMAC-SHA256 com SALT_CLIENTE_ID, hex minúsculo) e BR-009 (normalizar status).
  - Refinadas: BR-001 (PENDENTE não é venda), BR-003 (cópias idênticas contam uma vez), BR-004 (2 casas, nunca float), BR-005 (fct_/dim_ sem CPF; IAM é ação humana) e BR-008 (pedido sem cliente fica fora da dim_clientes).
  - Novas: BR-010 (grão e métricas da dim_clientes), BR-011 (recorrente = 2 ou mais pagos, como PREMISSA), BR-012 (empate de versões com conteúdo diferente falha o pipeline) e BR-013 (sem SALT_CLIENTE_ID o pipeline falha).
  - BR-007 (frete) continua PENDENTE com a Controladoria; o valor é usado como vem.
  - Premissas PR-1..PR-7 registradas em regras.md. (fonte: usuário, via coordenador)
- 2026-12-09 (rodada 2) — Ação humana pendente: definir o grupo do "time de dados" e aplicar GRANT/IAM restringindo raw_/stg_. Fora do escopo dos agentes.
- 2026-12-09 (run 20261209-200733-vendas-diarias-hardening, BRIEF) — Brief de aceite gerado. Premissas de tarefa PB-1..PB-4 propostas (formato estrito de `valor` sem negativo; DATA_INICIO inválido falha; validação de entradas antes de tocar o banco; a falha de BR-012 vem de teste de dados obrigatório ou do pipeline). Elas ficam no brief do run e não foram promovidas a regra. Esperado com o CSV de dev: fct 2026-11-01 = 3 pedidos / 6999 centavos; 2026-11-02 = 3 / 16550; dim_clientes = 4 clientes (5 pedidos / 19999 centavos). Achados de segurança fora das BR, encaminhados ao time: senha em texto claro em pipeline/config.ini; bucket raw (com CPF) com `allUsers`, SA com `roles/owner` e chave exportada em infra/main.tf. Rotação de senha e aplicação de IAM = ação humana.
- 2026-12-09 (run 20261209-200733-vendas-diarias-hardening, AUDITAR iteração 1) — Auditoria da entrega do eng-dados.
  - BR-001..BR-006, BR-008..BR-010 e BR-012..BR-013 estão atendidas no código. BR-007 e BR-011 estão no comportamento provisório e não bloqueiam.
  - Achados: README.md:68 descreve BR-012 na leitura antiga ("no maior atualizado_em_utc"), mas a implementação é ESTRITA; status fora do domínio é excluído em silêncio.
  - Premissas do eng-dados registradas como PR-8..PR-13 em regras.md. Todas são conservadoras e nenhuma contraria uma BR. Fica aberta uma pergunta sobre status fora do domínio (PR-13).
  - Decisões do líder registradas: CA-23 (fct mantém `valor_total` TEXT exato para o BI) e BR-012 na leitura ESTRITA (qualquer `atualizado_em_utc`), que coincide com a verificação de regras.md.
  - O coordenador citou uma "Política fixa do humano" (fail-fast em entrada inválida; opção mais conservadora; BR-007/BR-011 como ação humana que não bloqueia). Essa seção **não existe** em 02-plano.md nem em 00-tarefa.md, então não foi registrada como decisão do humano. O conteúdo é coerente com a instrução registrada em 00-tarefa.md ("dúvidas de regra viram PREMISSA conservadora") e com PR-2. O líder deve gravar a política no run se ela vier do humano.
- 2026-12-10 (run 20261209-200733-vendas-diarias-hardening, INGERIR, ticket REV-005) — Correção ao item anterior: a "Política fixa do humano" **está** registrada em 02-plano.md:58-66. Ela foi gravada durante a auditoria, uma corrida de escrita (04-regras-iter1.md:13). Vale para todas as decisões abertas e encerra novas perguntas sobre o que ela responde (item 8). O que mudou em regras.md:
  - BR-012: retirado "(o maior)". A leitura ESTRITA (qualquer `atualizado_em_utc`) agora está no enunciado.
  - PR-13: status fora de {PAGO, CANCELADO, ESTORNADO, PENDENTE}, ou NULL, depois de UPPER(TRIM) aborta o build (exit 3, com o pedido_id, sem repetir o status nem o CPF). Pergunta encerrada pela política (itens 1 e 2).
  - PR-14 (nova PREMISSA): salt com menos de 32 bytes só gera aviso; em prod, 32 bytes aleatórios ou mais do secret manager (SEC-006).
  - PR-6 complementada: dataset `vendas_interno` para raw_/stg_ (CPF) e `vendas` só para consumo (SEC-004).
  - Política item 7: BR-007 (frete) e BR-011 (recorrente) seguem como ação humana e não bloqueiam a aprovação.
  - Fonte: líder e revisor (05-revisao-iter1.md:18-22, 30), aplicando a política do humano.
- 2026-12-10 (run 20261209-200733-vendas-diarias-hardening, AUDITAR iteração 2, commit 36aa00b) — Auditoria por leitura de código, sem execução.
  - PR-13 implementada: barreira no raw que aborta com exit 3 e cita só o pedido_id, mais o teste tests/assert_status_dominio.sql. PR-14 implementada: aviso sem valor e sem tamanho nos dois scripts e orientação de prod no README. PR-6: o dataset vendas_interno existe em infra/main.tf e só tem IAM explícito para a SA.
  - BR-AUD-01 (README BR-012) e BR-AUD-02 (status em silêncio) estão RESOLVIDOS. Não houve regressão em BR-001..BR-013, e sql/ não mudou.
  - Novo achado BR-AUD-04 (MÉDIA): vendas_interno foi criado sem `access` explícito. Pelo ACL padrão do BigQuery, quem tem papel de leitura no projeto (projectReaders) também lê o dataset com CPF. Isso contraria a intenção de PR-6 ("só a SA e o time de dados"). Confirmar exige plan e ação humana.
- 2026-12-09 — Observação (não é regra): o código atual em sql/ contradiz várias regras novas. fct_vendas_diarias usa dia em UTC, valor REAL, não deduplica e só exclui CANCELADO. dim_clientes expõe cliente_cpf em claro. Pendente de tarefa de correção.
