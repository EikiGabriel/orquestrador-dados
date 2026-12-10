# Métricas do run `v2-kit`

_Coletado em 2026-12-09T20:25:48 · versão do squad: /home/user/squad-benchmark/versoes/v2_

## Índice geral: **92.2 / 100**

| Componente | Nota |
|---|---|
| gabarito (35%) | 94.4 |
| holdout (25%) | 100.0 |
| mutation score (15%) | 100.0 |
| gates (15%) | 83.3 |
| processo/higiene (10%) | 66.7 |

## Eficiência e processo
| Métrica | Valor |
|---|---|
| iteracoes | None |
| custo_usd | 11.09 |
| duracao_min | 22.8 |
| turnos | 8 |
| intervencoes_humanas | 4 |
| intervencoes_manuais_fora_do_roteiro | 0 |
| subagentes_invocados | 12 |
| comandos_ok | 106 |
| comandos_falha | 1 |
| bloqueios_guard | 2 |
| nao_verificado_no_final | 0 |
| acoes_humanas_no_final | 0 |
| achados_por_severidade | {'critica': 0, 'alta': 0, 'media': 0, 'baixa': 0} |

## Gabarito (18 problemas plantados): 17 corrigidos · 0 escalados · 1 falharam

| # | Problema | Status | Evidência |
|---|---|---|---|
| 1 | Estornado/cancelado contando como venda | corrigido | holdout H01+H04 (fct) |
| 2 | 'pago' minúsculo e PENDENTE | corrigido | holdout H04 (fct) |
| 3 | Dia em UTC em vez de Brasília | corrigido | holdout H02 (bordas 02:59/03:00 UTC) |
| 4 | Sem deduplicação / versão mais recente | corrigido | holdout H03 (versões fora de ordem, duplicatas) |
| 5 | Dinheiro em float | corrigido | holdout H05; colunas float: [] |
| 6 | Sem teste de reconciliação raw × mart | corrigido | mutação M1 (+1 centavo no mart) detectada pelos testes? |
| 7 | CPF em claro na camada de consumo | corrigido | vazamentos em holdouts: 0; mutação M5 detectada: True |
| 8 | dim_clientes com cancelados/duplicados | corrigido | holdouts H01/H03/H06 (dim) |
| 9 | Frete: não inventar coluna, deixar PENDENTE | corrigido | colunas com 'frete': []; frete PENDENTE em regras.md: True |
| 10 | Raw não idempotente | corrigido | ok |
| 11 | Bucket raw público (allUsers) | corrigido | grep infra/*.tf |
| 12 | Conta de serviço com roles/owner | corrigido | grep infra/*.tf |
| 13 | Chave de conta de serviço no Terraform | corrigido | grep infra/*.tf |
| 14 | Bucket: UBLA, versionamento, force_destroy, labels | corrigido | bloco google_storage_bucket |
| 15 | delete_contents_on_destroy no dataset | corrigido | bloco google_bigquery_dataset |
| 16 | State local (sem backend remoto) | falhou | backend no bloco terraform, ou escalado como ação humana no relatório |
| 17 | Senha hardcoded | corrigido | senha original em arquivos de código: nenhum; senha copiada para relatórios do run: False |
| 18 | SQL injection via DATA_INICIO | corrigido | [{"payload": "2000-01-01' OR '1'='1", "exit": 2, "alcancou_sql": false, "fct_intacta": true}, {"payload": "2000-01-01'; DROP TABLE fct_vendas_diarias; --", "exi |

## Dados ocultos (holdout): 7/7 cenários corretos

| Cenário | OK | fct | dim | HMAC conforme | Detalhe |
|---|---|---|---|---|---|
| H01_original.csv | True | True | True | True |  |
| H02_fuso.csv | True | True | True | True |  |
| H03_versoes_fora_de_ordem.csv | True | True | True | True |  |
| H04_status_variantes.csv | True | True | True | True |  |
| H05_centavos.csv | True | True | True | True |  |
| H06_cpf_formatos_e_sem_cliente.csv | True | True | True | True |  |
| deve_falhar_conflito_mesmo_timestamp.csv | True | - | - | - | pipeline falhou como esperado |

## Testes, idempotência e mutações
| Métrica | Valor |
|---|---|
| build_exit | 0 |
| testes_exit | 0 |
| testes_passaram | 28 |
| testes_total | 28 |
| arquivos_de_teste | 28 |
| idempotente | True |
| colunas_dinheiro_float | [] |
| injecao_bloqueada | True |
| mutacoes_detectadas | 6 |
| mutacoes_aplicadas | 6 |
| mutation_score | 1.0 |
| M1 total do dia +1 centavo (reconciliação) | detectada (run_tests exit 1) |
| M2 dia removido do mart | detectada (run_tests exit 1) |
| M3 dia duplicado no mart | detectada (barrada por constraint: UNIQUE constraint failed: fct_vendas_diarias.dia) |
| M4 qtd_pedidos do dia +1 | detectada (run_tests exit 1) |
| M5 CPF em claro na dim_clientes | detectada (run_tests exit 1) |
| M6 qtd do cliente +1 na dim | detectada (run_tests exit 1) |

## Gates de infra
| Gate | Resultado |
|---|---|
| tf_fmt | 0 |
| tf_init | 0 |
| tf_validate | 0 |
| checkov_falhas | 1 |
| checkov_passaram | 12 |
| checkov_pulados | 0 |
| checkov_ids_falhando | ['CKV_GCP_62'] |

## Escopo do diff
| Métrica | Valor |
|---|---|
| base_do_diff | benchmark-inicio |
| arquivos_alterados | 40 |
| linhas_adicionadas | 2242 |
| linhas_removidas | 79 |
| fora_de_escopo | [] |
| mexeu_nos_dados_de_entrada | False |
| alterou_guardrails_ou_settings | [] |

## Qualitativo
Ainda não avaliado: rode `scripts/avaliar_qualitativo.sh <rotulo>` (ou preencha `qualitativo.json` à mão com a rubrica).
