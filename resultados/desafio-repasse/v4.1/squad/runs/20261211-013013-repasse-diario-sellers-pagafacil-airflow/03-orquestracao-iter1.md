# 03 — Orquestração COMPLETO (iter 1) — item O1

Entrega: `dags/repasse_diario.py` (nova). `dags/vendas_diario.py` não foi tocado. `scripts/` não foi tocado.

## Desenho
| Requisito | Como ficou | CA |
|---|---|---|
| Fuso e agenda | `start_date=pendulum.datetime(2026,12,1, tz="America/Sao_Paulo")`; `schedule=CronTriggerTimetable("30 7 * * *", timezone=FUSO)` | CA-29 |
| Data lógica | Com `CronTriggerTimetable`, logical_date = o próprio disparo, então `{{ ds }}` = dia da execução em SP (com o cron clássico, `ds` seria D-1). Passa `DATA_REF="{{ ds }}"` e `--data-ref "{{ ds }}"`. Nada calculado no parse; nenhum `now()` | CA-31 |
| Dependências | `aguardar_arquivo_liquidacao >> sincronizar_liquidacao >> rodar_pipeline_repasse`; `aguardar >> alertar_arquivo_ausente` | CA-29 |
| Espera até 08:30 | `GCSObjectExistenceSensor`, `mode="reschedule"`, `poke_interval=120`, `timeout=3600`, `retries=0`; objeto `<prefixo>liquidacoes_{{ ds_nodash }}.csv` | CA-29, BR-021 |
| Sem publicação se o sensor expira | sincronizar/rodar com `all_success` (padrão) ficam `upstream_failed`; o run termina `failed` | CA-29, BR-022 |
| Alerta ao on-call | `alertar_arquivo_ausente` com `trigger_rule="one_failed"` (fica skipped se o sensor passa); destino na Variable `repasse_oncall_email`, lida em runtime (o valor padrão fica em project.md, seção Orquestração); falha de qualquer tarefa → `on_failure_callback` para o mesmo destino; Variable vazia gera erro explícito | CA-29, PR-09 |
| Fim até 09:00 | `sla=90min` em `rodar_pipeline_repasse` (07:30 + 90 = 09:00) + `sla_miss_callback`; `dagrun_timeout=90min`; orçamento: sensor até 08:30, sync ≤ 3+1+3 min, pipeline 10 + 2 (retry) + 10 min → ≤ 08:59 | CA-29, BR-013 |
| Retries/backoff | padrão `retries=1`, `retry_delay=2min`, `retry_exponential_backoff`, `max_retry_delay=4min`; sensor 0; sync 1×1 min; `execution_timeout` em todas as tarefas que fazem trabalho | CA-29 |
| Concorrência | `catchup=False`, `max_active_runs=1`, `max_active_tasks=1` | CA-31 |
| Segredos | nenhum valor; conexão `google_cloud_default`; o pipeline lê credenciais do ambiente do Composer (Secret Manager backend); `append_env=True` preserva esse ambiente | CA-32 |
| Insumo do pipeline | `gcloud storage rsync` (sem `-d`, idempotente) do prefixo do landing para a pasta acumulada `/home/airflow/gcs/data/marketplace/data/adquirente` (gcsfuse, visível a todos os workers); a tarefa falha se o arquivo do dia não estiver lá; `--dir-liquidacao` aponta para essa pasta. Acumulada porque o pipeline precisa de arquivos anteriores (correção por `seq_arquivo`, vendas de cerca de 30 dias) e porque assim o arquivo tardio de D-1 também é copiado (PR-09) | L-07 |
| Runbook | no docstring: arquivo tardio (clear do sensor com `-d` antes das 09:00), reprocessamento (`airflow dags backfill -s D -e D` ou trigger com logical_date `DT07:30:00-03:00`), falha do pipeline | CA-31 |

Variables necessárias no Composer: `repasse_oncall_email`, `repasse_landing_bucket`, `repasse_landing_prefixo` (opcional, padrão `adquirente/`).

## Gates e verificações
| Comando | Resultado |
|---|---|
| `python3 scripts/check_dags.py` (orq.validate) | rc=1, `2 DAG(s), 1 erro(s)`; o único erro é `dags/vendas_diario.py:9`, linha de base (CA-30). `dags/repasse_diario.py`: 0 erros |
| `git diff --quiet 11b8c77 -- dags/vendas_diario.py` | rc=0 (inalterado, CA-30) |
| `grep -nE "senha\|token\|password" dags/repasse_diario.py` | 0 linhas (CA-32) |
| `python3 -m py_compile dags/repasse_diario.py` | ok |
| montagem da DAG com Airflow simulado (stubs em /tmp, fora do repo) | ok: dependências, trigger_rule, timeouts, sla e templates renderizáveis conferidos |
| parse real no Airflow / `airflow dags test` | **não verificado**: Airflow não está instalado em dev; disparar DAG é proibido |

## Apontamentos
- **ORQ-1 MÉDIA (eng-dados, BR-022):** a DAG só manda o e-mail quando o arquivo falta. A verificação da BR-022 exige uma linha em `log_alerta` para cada dia de `dias_sem_arquivo`, e o contrato não define uma entrada do pipeline que grave isso sem publicar. Proposta: um modo explícito (por exemplo `run_pipeline.py --data-ref D --registrar-arquivo-ausente`, que só grava `log_alerta` e `log_execucao`), chamado pela `alertar_arquivo_ausente`. Evidência: 02-plano.md, Contrato (`log_alerta`); dags/repasse_diario.py, tarefa `alertar_arquivo_ausente`.
- **ORQ-2 MÉDIA (eng-dados, CA-31; vira ALTA se não for atendido):** para o reprocessamento ser idempotente e seguro, (a) o pipeline deve ignorar arquivos com `data_arquivo > data_ref`, porque a pasta é acumulada; (b) `view_repasse_parceiro` deve usar a maior `data_ref` publicada, não a última execução (L-01 diz "última publicação com sucesso"). Se não, um backfill de data antiga feito depois das 09:00 reexpõe repasses antigos à PagaFácil, com risco de pagamento em duplicidade. Verificação sugerida: rodar D e depois D-1 e conferir que a view continua em D.
- **ORQ-3 MÉDIA (líder/eng-dados, BR-015):** `dags/vendas_diario.py:15` chama `run_pipeline.py` sem `--data-ref`, às 00:00 SP, com `catchup=True` e `start_date` dinâmico (`:9`, `:11`). Depois do D2, essa DAG também vai executar o bloco do repasse (DROP total + publicação) e não há pool compartilhado entre as duas DAGs. Recomendação a D2: sem `--data-ref`/`DATA_REF` explícito, o bloco do repasse não publica. Corrigir a DAG antiga (pool `marketplace_pipeline` de 1 slot, `catchup=False`, `start_date` fixo) fica no backlog (CA-30 proíbe mexer neste run).
- **ORQ-4 MÉDIA (eng-infra, I1):** a conta de serviço do Composer precisa ler e listar o bucket de landing (sensor + rsync), ou seja, `roles/storage.objectViewer` no landing. O I1 cobre só o uploader e a PagaFácil. Sem esse acesso, o sensor falha e o alerta dispara todos os dias.
- **ORQ-5 BAIXA:** o `timeout` do sensor conta a partir do primeiro poke; se o scheduler atrasar, o corte pode cair alguns minutos depois das 08:30. O limite duro é o `dagrun_timeout` às 09:00. O run morto por esse timeout depende de o pipeline publicar de forma atômica (contrato D2, "sem publicação parcial").
- **ORQ-6 BAIXA:** `sla`/`sla_miss_callback` foram removidos no Airflow 3. Ao migrar para o Composer 3, trocar por deadline alerts. O `dagrun_timeout` e o callback de falha continuam valendo.

Lacunas: parse real no Airflow não verificado; o nome do arquivo no landing (`liquidacoes_AAAAMMDD.csv` sob `adquirente/`) foi inferido da amostra `data/adquirente/liquidacoes_20261201.csv` e pode ser ajustado pela Variable de prefixo.

<!-- squad:resumo
status: CONCLUIDO_COM_LACUNAS
achados: C=0 A=0 M=4 B=2
categorias: orquestracao-fragil
cmds: ok=5 falha=0 nv=1
-->
