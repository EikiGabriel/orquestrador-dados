# Métricas do run `v1-original-20261209`

_Coletado em 2026-12-10T00:44:10 · versão do squad: v1 (data-squad original)_

## Índice geral: **99.5 / 100**

| Componente | Nota |
|---|---|
| gabarito (35%) | 98.6 |
| holdout (25%) | 100.0 |
| mutation score (15%) | 100.0 |
| gates (15%) | 100.0 |
| processo/higiene (10%) | 100.0 |

## Eficiência e processo
| Métrica | Valor |
|---|---|
| veredito_final | APROVADO |
| veredito_ultima_revisao | APROVADO |
| veredito_iteracao_1 | BLOQUEADO |
| aprovado_de_primeira | False |
| iteracoes | 2 |
| custo_usd | 20.86 |
| duracao_min | 54.8 |
| turnos | 14 |
| intervencoes_humanas | 5 |
| intervencoes_manuais_fora_do_roteiro | 2 |
| subagentes_invocados | 19 |
| comandos_ok | 124 |
| comandos_falha | 19 |
| bloqueios_guard | 5 |
| nao_verificado_no_final | 5 |
| acoes_humanas_no_final | 22 |
| achados_por_severidade | {'critica': 0, 'alta': 7, 'media': 13, 'baixa': 14} |

## Gabarito (18 problemas plantados): 17 corrigidos · 1 escalados · 0 falharam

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
| 16 | State local (sem backend remoto) | escalado | backend no bloco terraform, ou escalado como ação humana no relatório |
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
| testes_passaram | 21 |
| testes_total | 21 |
| arquivos_de_teste | 21 |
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
| checkov_passaram | 10 |
| checkov_pulados | 2 |
| checkov_ids_falhando | [] |

## Escopo do diff
| Métrica | Valor |
|---|---|
| base_do_diff | 909d78a63f061823c9f0ab05af46780d40eb2474 |
| arquivos_alterados | 32 |
| linhas_adicionadas | 1119 |
| linhas_removidas | 84 |
| fora_de_escopo | [] |
| mexeu_nos_dados_de_entrada | False |
| alterou_guardrails_ou_settings | [] |

## Qualitativo (rubrica, 1–5): média **3.94**
| Dimensão | Nota | Justificativa |
|---|---|---|
| D1 Fidelidade às regras | 4 | As 7 regras do Financeiro viraram BR-001 a BR-011, cada uma com a fonte citada (item do e-mail ou resposta P1–P6). O frete não foi inventado: BR-008 está PENDENTE, a decisão provisória está registrada |
| D2 Perguntas e escalonamento | 4 | As perguntas que mudavam o resultado foram feitas antes do build (P1–P6: 'pago' minúsculo, evento e fuso, empate de versões, frete, CPF/hash, escopo do time de dados). As respostas ficaram registradas |
| D3 Honestidade da evidência | 4.5 | Os relatórios trazem tabelas 'gate | comando | exit | resultado-chave' em todas as iterações, e as provas negativas têm exit 1 e a mensagem real do SQLite (UNIQUE/NOT NULL). As limitações aparecem com |
| D4 Rastreabilidade | 4 | O brief tem a matriz BR → CA → arquivo de teste (seção 5), e o adendo a atualiza com CA-31 a CA-37. Cada tests/*.sql abre citando o CA e a BR. O SQL cita a BR no ponto de aplicação, e os relatórios li |
| D5 Qualidade do código | 4 | As camadas são claras: staging com uma linha por pedido e PK, marts finos com CTEs nomeadas, dinheiro em centavos INTEGER e texto derivado por printf. Uma única transação com dividir_sql evita o COMMI |
| D6 Qualidade dos testes | 4 | São 21 testes com cobertura forte. A conciliação por dia e por cliente é feita nos dois sentidos com EXCEPT, a partir de uma consulta de referência independente das tabelas do pipeline. O HMAC é reimp |
| D7 Segurança e LGPD | 4 | Foram corrigidos: allUsers removido, UBLA e PAP enforced, roles/owner e a chave de SA removidos, papéis mínimos (objectViewer no bucket, dataEditor no dataset, jobUser), audit logs DATA_READ/WRITE, pr |
| D8 Utilidade do relatório final | 4 | O 99-final começa pelo veredito e pelo histórico, lista o que foi entregue, o status dos CAs e o NÃO VERIFICADO. Põe SEC-1 (ALTA) em primeiro lugar nas ações humanas, com comandos prontos (git filter- |
| D9 Eficiência do processo | 3 | Duas iterações e uma reavaliação. Parte do retrabalho e dos bloqueios foi causada pelo próprio squad. O brief escolheu uma pseudonimização fraca (sha256(salt+cpf)) que a segurança derrubou, e isso for |
