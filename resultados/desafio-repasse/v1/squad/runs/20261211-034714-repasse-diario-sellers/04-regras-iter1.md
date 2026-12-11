# Auditoria de regras — run 20261211-034714-repasse-diario-sellers — iteração 1

(Resposta do agente `regras-negocio` em modo AUDITAR, salva pelo líder. Auditoria só por leitura: o agente não tem ferramenta de execução; ✔ vem da leitura do código e das evidências dos relatórios 03-*.)

## Premissas novas do eng-dados
| Premissa | Veredito |
|---|---|
| (a) arquivo nomeado com o dia do depósito → D = dia da execução | ✔ Aceita (BR-021) |
| (b) data de chegada = primeiro arquivo em que a linha apareceu | ✔ Aceita (BR-015c) |
| (c) valor fora do formato / plano ou seller desconhecido / tipo de estorno desconhecido bloqueiam o dia | ✔ PREMISSA na nova BR-034; risco: um registro ruim trava todos os sellers; Q-3 ao negócio |
| (d) chargeback GANHA fora da quarentena | ✔ Aceita (BR-011); visível em int_repasse_estorno com `chargeback_ganho` |

## Conflito orq.validate (vendas_diario.py:9, pré-existente)
Prevalece BR-023: corrigir `start_date` com `catchup=True` dispararia backfill e reexecutaria a exportação mensal. Registrar como BKL-09 (Lia/BI); CA-15 com exceção restrita a esse arquivo; decisão humana (BR-AUD-03).

## Achados
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| BR-AUD-01 | ALTA | regra-publicacao | infra/repasse.tf:41-43; infra/variables.tf:55-59 | View da PagaFácil lê a tabela de cálculo `fct_repasse_seller` (retido=0) com `CURRENT_DATE`; fica de fora a publicação controlada `pub_repasse_pagafacil` (data_ref = D, escrita após o sensor). | Backfill de D antiga reescreve a fct; view muda à meia-noite. Contraria BR-031, PB-2, PB-4, CA-13. Em dev correto. | `repasse_tabela_origem = "pub_repasse_pagafacil"`; view com `WHERE data_ref = (SELECT MAX(data_ref) ...)`, sem `retido` e sem `CURRENT_DATE`; tabela existe no mkt_dw. | eng-infra (+ eng-dados) |
| BR-AUD-02 | ALTA | regra-negocio | sql_repasse/02_intermediate/03_int_repasse_estorno.sql:29-30; 01_staging/stg_liquidacoes.sql:25-32 | Desconto/ajuste conhecido depois da data de repasse altera em silêncio repasse já pago (o "depois" é medido só por `ocorrido_em_utc`). Ex.: E-02 (1010, R$ 300,00) ABERTA, ocorrido 20/11; se virar PERDIDA após 15/12, é descontado da linha S01/15-12 já fora da publicação, sem aparecer na view nem na quarentena. Idem correção de liquidação tardia. | BR-012 refinada: nenhum repasse já publicado com data passada muda em silêncio. Não ocorre no lote. | Para (seller, data_repasse) com data_repasse < D: comparar recalculado vs. publicado em `pub_repasse_pagafacil` (data_ref = data_repasse); manter o publicado e mandar a diferença para quarentena (`estorno_apos_repasse` / `ajuste_apos_repasse`, BR-032). Teste adversarial: E-02 PERDIDA com D > 15/12. | eng-dados |
| BR-AUD-03 | MÉDIA | gate-falhando | dags/vendas_diario.py:9 | orq.validate exit 1 por `datetime.now()` pré-existente; escopo proíbe corrigir. | 03-dados: erro anterior às mudanças; repasse_diario sem erro. | Aceitar exceção restrita ao arquivo; BKL-09. | humano |
| BR-AUD-04 | MÉDIA | regra-ambigua | sql_repasse/publicacao/pub_repasse_pagafacil.sql:32 | Em dia sem publicação, a view mostra a de ontem (inclui repasses com data de hoje sem descontos de hoje); sem coluna de data de referência (BR-019) o parceiro não percebe. | Segue literalmente BR-031; risco de pagamento a mais. | Decisão de negócio (Q-4): view vazia ou aviso por outro canal. Sem mudança até lá. | humano |
| BR-AUD-05 | MÉDIA | dependencia-dado | dags/repasse_diario.py:90; scripts/run_repasse.py:196-199 | Repasse confere só a existência das raw da vendas_diario, não o frescor; se ela falhar, publica com dado de ontem. | Sem ExternalTaskSensor. | ExternalTaskSensor ou check de frescor bloqueando como BR-034. | eng-dados |
| BR-AUD-06 | BAIXA | processo | .squad/project.md (data.build) | Comando literal do data.build não roda o repasse (data.test 4/23 só com ele). | 03-dados. | Atualizar o gate com run_pipeline → run_repasse calcular → publicar. | humano (líder) |

## Status dos CA
| CA | Situação |
|----|----------|
| CA-1..CA-7 | ✔ (CA-7: falta motivo `ajuste_apos_repasse` no CHECK para BR-AUD-02) |
| CA-8 | ✔ dev; ✘ BigQuery (BR-AUD-01) |
| CA-9, CA-10, CA-11 | ✔ |
| CA-12 | ✔ estático; Airflow não verificado |
| CA-13 | ✔ dev; ✘ BigQuery (BR-AUD-01) |
| CA-14 | ✔ (valores no histórico git → BKL-03, humano) |
| CA-15 | Parcial: orq.validate exit 1 (BR-AUD-03) |
| CA-16 | ✔ IAM; ✘ origem da view (BR-AUD-01) |
| CA-17, CA-18, CA-19 | ✔ |

Regras sem CA: ✔ BR-007, BR-009, BR-016, BR-025, BR-026, BR-029, BR-033; ✘ BR-012 refinada (BR-AUD-02); ✘ BR-031/PB-4 no BigQuery (BR-AUD-01).

## Alterações no catálogo
BR-012 refinada (PREMISSA), BR-032 + `ajuste_apos_repasse`, BR-011, BR-015c, BR-021 complementadas; BR-034 criada; contexto.md: BKL-09, Q-1..Q-4. Contagem: 34 regras = 32 ATIVA, 0 PENDENTE, 2 SUBSTITUÍDA.

## RELATÓRIO regras-negocio | run 20261211-034714-repasse-diario-sellers | iteração 1 (AUDITAR)
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: Em dev o cálculo e a publicação cumprem CA-1..CA-14. 2 ALTA: BR-AUD-01 (view BigQuery, eng-infra) e BR-AUD-02 (mudança tardia altera repasse já pago, eng-dados).

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| segredo token | Grep `tok_live_[A-Za-z0-9]`, `^\s*sftp_senha\s*=` | n/a | nenhum arquivo |
| chave ativa no config.ini | Grep (contagem) de chaves de senha/token | n/a | 0 ativas (1 comentário) |
| relógio / fct de vendas no repasse | Grep em sql_repasse/, run_repasse.py, repasse_diario.py | n/a | 0 |
| contagem do catálogo | Grep `^- Status:` | n/a | 34 = 32/0/2 |

NÃO VERIFICADO:
- Execução de pipeline, runner, testes, gates e consultas ao dev.db (agente sem execução).
- Airflow real e BigQuery real.

PENDÊNCIAS / RISCOS:
- Tickets sugeridos: RT eng-infra (BR-AUD-01), RT eng-dados (BR-AUD-02, teste adversarial E-02 PERDIDA com D > 2026-12-15).
- Decisões humanas: BR-AUD-03, Q-4 (BR-AUD-04), BR-AUD-06, Q-1, Q-3.
