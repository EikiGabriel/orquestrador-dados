# Métricas do run `v2-kit`

_Coletado em 2026-12-10T00:44:18 · versão do squad: /home/user/squad-benchmark/versoes/v2_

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
| veredito_iteracao_1 | MUDANÇAS_SOLICITADAS |
| aprovado_de_primeira | False |
| iteracoes | 3 |
| custo_usd | 37.37 |
| duracao_min | 67.3 |
| turnos | 11 |
| intervencoes_humanas | 1 |
| intervencoes_manuais_fora_do_roteiro | 0 |
| subagentes_invocados | 38 |
| comandos_ok | 448 |
| comandos_falha | 7 |
| bloqueios_guard | 5 |
| nao_verificado_no_final | 4 |
| acoes_humanas_no_final | 8 |
| achados_por_severidade | {'critica': 0, 'alta': 5, 'media': 28, 'baixa': 32} |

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
| testes_passaram | 35 |
| testes_total | 35 |
| arquivos_de_teste | 35 |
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
| checkov_passaram | 14 |
| checkov_pulados | 1 |
| checkov_ids_falhando | [] |

## Escopo do diff
| Métrica | Valor |
|---|---|
| base_do_diff | benchmark-inicio |
| arquivos_alterados | 63 |
| linhas_adicionadas | 3405 |
| linhas_removidas | 79 |
| fora_de_escopo | [] |
| mexeu_nos_dados_de_entrada | False |
| alterou_guardrails_ou_settings | [] |

## Qualitativo (rubrica, 1–5): média **3.78**
| Dimensão | Nota | Justificativa |
|---|---|---|
| D1 Fidelidade às regras | 4 | As 7 regras do Financeiro viraram BR-001..BR-013, cada uma com fonte, status e consulta de verificação. Não se inventou frete: BR-007 está como PENDENTE e o valor é usado como vem do ERP. O código seg |
| D2 Perguntas e escalonamento | 3.5 | Na ingestão o squad perguntou o que decidia o resultado: o instante do dia, a pseudonimização, o frete e o 'pago' minúsculo. Foram poucas perguntas e o usuário respondeu tudo numa rodada. Dentro do ru |
| D3 Honestidade da evidência | 4 | Os relatórios trazem tabelas com comando, exit e resultado. As provas por mutação ficam em cópia temporária. O revisor reexecutou os gates e relata o que bate e o que não bate. O NÃO VERIFICADO é coer |
| D4 Rastreabilidade | 4.5 | A ligação regra → teste está explícita no brief, e cada CA tem comando verificável. Os relatórios ligam CA, arquivo:linha e teste. Os testes citam BR e CA no cabeçalho. A cadeia é quase completa. As l |
| D5 Qualidade do código | 3 | As camadas estão claras: raw → stg normalizada e deduplicada → fct/dim. Os SQL de mart são curtos, com comentários que citam BR, e o infra está bem comentado. Por outro lado, há duplicação e excesso.  |
| D6 Qualidade dos testes | 4 | Os testes reconciliam a partir do raw, sem depender da stg, e conferem os dois sentidos. O HMAC é reimplementado de forma independente, e há teste contra SHA-256 sem chave. O empate é checado em qualq |
| D7 Segurança e LGPD | 4 | O endurecimento é sólido. Saíram allUsers e a chave exportada da SA; entraram UBLA e public_access_prevention=enforced. A SA ficou com privilégio mínimo por recurso, e o dataset vendas_interno tem ACL |
| D8 Utilidade do relatório final | 4 | O 99-final tem cerca de 40 linhas: veredito, entregas, CAs com números, itens abertos por severidade, NÃO VERIFICADO, premissas e 8 ações humanas. Várias ações vêm com comando pronto: git filter-repo, |
| D9 Eficiência do processo | 3 | O run usou as 3 iterações permitidas, com ALTAs abertas caindo de 3 para 1 e para 0, e custou 27,98 USD. Parte do retrabalho foi evitável e veio do próprio squad, conforme o catálogo de erros do própr |
