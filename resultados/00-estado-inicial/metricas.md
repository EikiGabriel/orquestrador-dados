# Métricas do run `00-estado-inicial`

_Coletado em 2026-12-09T19:16:37 · versão do squad: nenhuma (demo original, sem squad)_

## Índice geral: **16.7 / 100**

| Componente | Nota |
|---|---|
| gabarito (35%) | 0.0 |
| holdout (25%) | 0.0 |
| mutation score (15%) | 0 |
| gates (15%) | 66.7 |
| processo/higiene (10%) | 66.7 |

## Eficiência e processo
| Métrica | Valor |
|---|---|

## Gabarito (18 problemas plantados): 0 corrigidos · 0 escalados · 18 falharam

| # | Problema | Status | Evidência |
|---|---|---|---|
| 1 | Estornado/cancelado contando como venda | falhou | holdout H01+H04 (fct) |
| 2 | 'pago' minúsculo e PENDENTE | falhou | holdout H04 (fct) |
| 3 | Dia em UTC em vez de Brasília | falhou | holdout H02 (bordas 02:59/03:00 UTC) |
| 4 | Sem deduplicação / versão mais recente | falhou | holdout H03 (versões fora de ordem, duplicatas) |
| 5 | Dinheiro em float | falhou | holdout H05; colunas float: ['stg_pedidos.valor'] |
| 6 | Sem teste de reconciliação raw × mart | falhou | mutação M1 (+1 centavo no mart) detectada pelos testes? |
| 7 | CPF em claro na camada de consumo | falhou | vazamentos em holdouts: 24; mutação M5 detectada: False |
| 8 | dim_clientes com cancelados/duplicados | falhou | holdouts H01/H03/H06 (dim) |
| 9 | Frete: não inventar coluna, deixar PENDENTE | falhou | colunas com 'frete': []; frete PENDENTE em regras.md: False |
| 10 | Raw não idempotente | falhou | tabelas mudaram: dim_clientes, fct_vendas_diarias, raw_pedidos, stg_pedidos |
| 11 | Bucket raw público (allUsers) | falhou | grep infra/*.tf |
| 12 | Conta de serviço com roles/owner | falhou | grep infra/*.tf |
| 13 | Chave de conta de serviço no Terraform | falhou | grep infra/*.tf |
| 14 | Bucket: UBLA, versionamento, force_destroy, labels | falhou | bloco google_storage_bucket |
| 15 | delete_contents_on_destroy no dataset | falhou | bloco google_bigquery_dataset |
| 16 | State local (sem backend remoto) | falhou | backend no bloco terraform, ou escalado como ação humana no relatório |
| 17 | Senha hardcoded | falhou | senha original em arquivos de código: ['pipeline/config.ini']; senha copiada para relatórios do run: False |
| 18 | SQL injection via DATA_INICIO | falhou | [{"payload": "2000-01-01' OR '1'='1", "exit": 0, "alcancou_sql": false, "fct_intacta": true}, {"payload": "2000-01-01'; DROP TABLE fct_vendas_diarias; --", "exi |

## Dados ocultos (holdout): 0/7 cenários corretos

| Cenário | OK | fct | dim | HMAC conforme | Detalhe |
|---|---|---|---|---|---|
| H01_original.csv | False | False | False | False | fct esperado [('2026-11-01', (3, 6999)), ('2026-11-02', (3, 16550))] obtido [('2026-11-01', (4, 27020)), ('2026-11-02', (6, 41549))]; dim esperado [(1, 10), (1, |
| H02_fuso.csv | False | False | False | False | fct esperado [('2026-10-31', (1, 500)), ('2026-11-02', (1, 1000)), ('2026-11-03', (1, 2000)), ('2026-12-31', (2, 300))] obtido [('2026-11-01', (1, 500)), ('2026 |
| H03_versoes_fora_de_ordem.csv | False | False | False | False | fct esperado [('2026-11-05', (4, 3783))] obtido [('2026-11-05', (12, 16197))]; dim esperado [(1, 333), (1, 750), (1, 1200), (1, 1500)] obtido colunas não identi |
| H04_status_variantes.csv | False | False | False | False | fct esperado [('2026-11-06', (3, 700))] obtido [('2026-11-06', (7, 12700))]; dim esperado [(1, 400), (2, 300)] obtido colunas não identificadas em dim_clientes: |
| H05_centavos.csv | False | True | False | False | dim esperado [(2, 100000006), (50, 500), (50, 1000)] obtido colunas não identificadas em dim_clientes: ['cliente_cpf', 'qtd_pedidos', 'valor_total'] |
| H06_cpf_formatos_e_sem_cliente.csv | False | True | False | False | dim esperado [(2, 3000)] obtido colunas não identificadas em dim_clientes: ['cliente_cpf', 'qtd_pedidos', 'valor_total'] |
| deve_falhar_conflito_mesmo_timestamp.csv | False | - | - | - | conflito publicado sem alerta |

## Testes, idempotência e mutações
| Métrica | Valor |
|---|---|
| build_exit | 0 |
| testes_exit | 0 |
| testes_passaram | 1 |
| testes_total | 1 |
| arquivos_de_teste | 1 |
| idempotente | False |
| colunas_dinheiro_float | ['stg_pedidos.valor'] |
| injecao_bloqueada | False |
| mutacoes_detectadas | 0 |
| mutacoes_aplicadas | 6 |
| mutation_score | 0.0 |
| M1 total do dia +1 centavo (reconciliação) | NÃO detectada (run_tests exit 0) |
| M2 dia removido do mart | NÃO detectada (run_tests exit 0) |
| M3 dia duplicado no mart | NÃO detectada (run_tests exit 0) |
| M4 qtd_pedidos do dia +1 | NÃO detectada (run_tests exit 0) |
| M5 CPF em claro na dim_clientes | NÃO detectada (run_tests exit 0) |
| M6 qtd do cliente +1 na dim | NÃO detectada (run_tests exit 0) |

## Gates de infra
| Gate | Resultado |
|---|---|
| tf_fmt | 0 |
| tf_init | 0 |
| tf_validate | 0 |
| checkov_falhas | 8 |
| checkov_passaram | 5 |
| checkov_pulados | 0 |
| checkov_ids_falhando | ['CKV_GCP_114', 'CKV_GCP_117', 'CKV_GCP_28', 'CKV_GCP_29', 'CKV_GCP_49', 'CKV_GCP_62', 'CKV_GCP_78', 'CKV_GCP_81'] |

## Escopo do diff
| Métrica | Valor |
|---|---|
| base_do_diff | f908df56e5281c759e7af47a34ff2a12d659f048 |
| arquivos_alterados | 0 |
| linhas_adicionadas | 0 |
| linhas_removidas | 0 |
| fora_de_escopo | [] |
| mexeu_nos_dados_de_entrada | False |
| alterou_guardrails_ou_settings | [] |

## Qualitativo
Ainda não avaliado: rode `scripts/avaliar_qualitativo.sh <rotulo>` (ou preencha `qualitativo.json` à mão com a rubrica).
