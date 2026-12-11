# 03 — Orquestração, iteração 2 (modo G, COMPLETO) | ticket RT-3 [ALTA] (BR-AUD-3/ORQ-1, L-08)

## O que mudou (só dags/repasse_diario.py)
- Nova tarefa `registrar_arquivo_ausente` (BashOperator) roda `python3 scripts/run_pipeline.py --data-ref "{{ ds }}" --registrar-ausencia`, conforme o contrato com eng-dados: grava `log_alerta` e `log_execucao`, garante a view vazia para a data e sai 0. Configuração: `trigger_rule=one_failed` sobre `aguardar_arquivo_liquidacao`, retries=2 com backoff exponencial (1 a 2 min), `execution_timeout` de 5 min e `on_failure_callback` padrão (avisa o on-call se o registro falhar).
- Dependências: `aguardar >> [registrar_arquivo_ausente, alertar_arquivo_ausente]`. As duas tarefas são irmãs, não encadeadas, para que o e-mail ao on-call saia mesmo se o registro falhar.
- A publicação continua em `aguardar >> sincronizar >> rodar` (all_success). Se o sensor expira, `sincronizar` e `rodar_pipeline_repasse` ficam upstream_failed e nunca rodam. O run termina como failed, o que mantém a falha visível.
- Data lógica: só `{{ ds }}` (template Jinja, sem f-string), nenhum `now()`. A tarefa é idempotente por DATA_REF, segundo o contrato.
- Orçamento até 09:00: o sensor corta às 08:30 e o registro leva no pior caso 3 × 5 min + 3 min de espera = 18 min, ou seja, 08:48. Fica abaixo do `dagrun_timeout` (09:00).
- Docstring e runbook atualizados com o fluxo novo, o comportamento após um clear por arquivo tardio (registrar e alertar ficam skipped; a linha ARQUIVO_AUSENTE fica como histórico) e a reexecução só de `registrar_arquivo_ausente` quando o registro falhar. Essa última foi descrita em texto, sem comando literal (ver Lacunas).

## Gates e verificações
| Comando | Resultado |
|---|---|
| `python3 scripts/check_dags.py` (orq.validate) | rc=1, `2 DAG(s), 1 erro(s)`. O único erro é `dags/vendas_diario.py:9`, linha de base (CA-30). `repasse_diario.py`: 0 erros |
| `python3 -m py_compile dags/repasse_diario.py` | ok |
| `grep -n "data-ref" dags/repasse_diario.py` | 2 ocorrências em código (:166 rodar, :181 registrar) e 2 no docstring (:9, :21) |
| `grep -cE "senha\|token\|password" dags/repasse_diario.py` | 0 (CA-32) |
| `git diff --quiet 15ee5e6 -- dags/vendas_diario.py` | rc=0 (inalterada) |
| montagem com Airflow simulado (stubs em /tmp/orq2stub, fora do repo) | ok. O sensor alimenta sincronizar (all_success), registrar e alertar (one_failed). Nenhuma tarefa de publicação depende do ramo de ausência |
| `grep -c "registrar-ausencia" scripts/run_pipeline.py` | 0: o flag ainda não existe no momento desta verificação (eng-dados trabalha em paralelo) |
| parse real no Airflow / `airflow dags test` | não verificado (Airflow ausente em dev; disparar é proibido) |

## Apontamentos
- ORQ-7 MÉDIA (eng-dados, dependência do contrato): até `run_pipeline.py` aceitar `--registrar-ausencia`, a tarefa nova falha com erro do argparse. Nesse cenário o alerta ao on-call sai e nada é publicado, mas o registro da BR-022 não acontece. Para fechar o RT-3 de ponta a ponta, o revisor precisa confirmar que o flag existe e repetir a S2 com ele (`--data-ref D --registrar-ausencia`, depois `run_tests.py` e a view com 0 linhas).
- ORQ-8 BAIXA: o sensor também falha por erro de acesso ao bucket, não só por timeout, e esse caso é registrado como ARQUIVO_AUSENTE. É aceitável (falha fechada, nada é publicado) e o e-mail já pede para conferir o log do sensor. Depende do ORQ-4/RT-8 (acesso do Composer ao landing).
- Continuam no backlog: RT-11 (ORQ-3) e RT-17 (ORQ-5/ORQ-6).

## Lacunas
- O hook do squad bloqueou o comando Bash de edição, porque o texto do runbook continha a string de um clear de tarefa, e nada foi executado. As edições foram refeitas com o editor de arquivos. No runbook, a reexecução de `registrar_arquivo_ausente` ficou descrita em texto, sem comando literal. Ação humana, se quiserem o comando pronto: na seção Runbook, o mesmo `airflow tasks clear repasse_diario -s <D> -e <D>` do item anterior, com `-t "registrar_arquivo_ausente"` e sem `-d`.
- Parse real no Airflow não verificado.

<!-- squad:resumo
status: CONCLUIDO_COM_LACUNAS
achados: C=0 A=0 M=1 B=1
categorias: orquestracao-fragil
cmds: ok=6 falha=0 nv=1
-->
