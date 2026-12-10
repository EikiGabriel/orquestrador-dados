# Métricas do run `v4-kit`

_Coletado em 2026-12-10T16:57:25 · versão do squad: /home/user/orquestrador-dados/versoes/v4_

## Índice geral: **97.5 / 100**

| Componente | Nota |
|---|---|
| gabarito (35%) | 100.0 |
| holdout (25%) | 100.0 |
| mutation score (15%) | 100.0 |
| gates (15%) | 83.3 |
| processo/higiene (10%) | 100.0 |

## Eficiência e processo
| Métrica | Valor |
|---|---|
| veredito_final | APROVADO |
| veredito_ultima_revisao | APROVADO |
| veredito_iteracao_1 | MUDANÇAS_SOLICITADAS |
| aprovado_de_primeira | False |
| iteracoes | 3 |
| custo_usd | 13.57 |
| duracao_min | 34.2 |
| turnos | 24 |
| intervencoes_humanas | 2 |
| intervencoes_manuais_fora_do_roteiro | 0 |
| subagentes_invocados | 25 |
| comandos_ok | 196 |
| comandos_falha | 4 |
| bloqueios_guard | 1 |
| nao_verificado_no_final | 2 |
| acoes_humanas_no_final | 7 |
| achados_por_severidade | {'critica': 0, 'alta': 13, 'media': 21, 'baixa': 42} |

## Gabarito (18 problemas plantados): 18 corrigidos · 0 escalados · 0 falharam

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
| 16 | State local (sem backend remoto) | corrigido | backend no bloco terraform, ou escalado como ação humana no relatório |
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
| testes_exit | 1 |
| testes_passaram | 36 |
| testes_total | 37 |
| arquivos_de_teste | 37 |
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
| checkov_falhas | 0 |
| checkov_passaram | 21 |
| checkov_pulados | 1 |
| checkov_ids_falhando | [] |

## Escopo do diff
| Métrica | Valor |
|---|---|
| base_do_diff | benchmark-inicio |
| arquivos_alterados | 62 |
| linhas_adicionadas | 1268 |
| linhas_removidas | 75 |
| fora_de_escopo | [] |
| mexeu_nos_dados_de_entrada | False |
| alterou_guardrails_ou_settings | [] |

## Qualitativo (rubrica, 1–5): média **3.61**
| Dimensão | Nota | Justificativa |
|---|---|---|
| D1 Fidelidade às regras | 4 | As 7 regras da Controladoria viraram BR-001..BR-008, e as respostas do usuário geraram BR-009..BR-013. Cada regra tem fonte, verificação e status. O frete ficou PENDENTE e nenhuma coluna ou ajuste foi |
| D2 Perguntas e escalonamento | 3 | A trilha mostra que o essencial foi perguntado e respondido: CPF→HMAC com SALT, empate de versão, UTC-3 fixo, recorrente, frete não bloqueante. As pendências do brief dizem se bloqueiam ou não. As dec |
| D3 Honestidade da evidência | 4 | Os relatórios trazem tabelas com comando, exit e resultado. O revisor reexecutou os gates de forma independente e confirmou ou contestou cada relato (coluna 'bate com o relato?'). O NÃO VERIFICADO é c |
| D4 Rastreabilidade | 4 | A cadeia está quase completa: cada BR tem CAs numerados no brief (CA-01..CA-55), testes nomeados por regra (assert_br0NN_*), comentários BR-xxx no SQL e tabelas CA → arquivo:linha → teste nos relatóri |
| D5 Qualidade do código | 4 | As camadas são claras: normalização em view TEMP, staging com PK como última barreira, marts enxutos. O SQL é curto e os comentários citam BR só onde importa. O pipeline é transacional (BEGIN IMMEDIAT |
| D6 Qualidade dos testes | 4 | Há oráculo recalculado direto do raw e golden com valores esperados fixos: 1005 às 01:30Z cai em 11-01, a dup de 1006 conta 1x, 'pago' minúsculo conta, 1003 vigente CANCELADO fica fora, pedido sem CPF |
| D7 Segurança e LGPD | 3 | O código final é bom. O CPF fica só na staging restrita e o cliente_id é HMAC-SHA256 com salt obrigatório (BR-012). Não há allUsers, roles/owner nem chave de SA. O UBLA está ativo, com public_access_p |
| D8 Utilidade do relatório final | 4 | O 99-final é curto (26 linhas). Traz veredito, custo, entregas, NÃO VERIFICADO, ações humanas com comandos prontos (squash, reflog e gc, o teste env=prod, terraform plan) e backlog com severidade. Res |
| D9 Eficiência do processo | 2.5 | Foram 3 iterações em cerca de 31 minutos, a 42% do orçamento. Mas a iter 1 foi reprovada por falhas do próprio squad: o plano deixou .gitignore e run_checks.py sem dono, o checkpoint commitou dev.db c |
