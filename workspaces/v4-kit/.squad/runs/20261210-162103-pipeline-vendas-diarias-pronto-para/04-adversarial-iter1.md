## adversarial (script) | run 20261210-162103-pipeline-vendas-diarias-pronto-para | iter 1
STATUS: CONCLUIDO_COM_LACUNAS

| gate | comando | exit | resultado |
|---|---|---|---|
| data.build | `rm -f dev.db && python3 scripts/run_pipeline.py` | 0 | ('2026-11-02', 3, 16550) |
| data.test.adv | `python3 scripts/run_tests.py tests/adversarial` | 0 | 15/15 testes passaram |
| mutacao:fct_soma_1_centavo | `suíte completa` | 1 | DETECTADA |
| mutacao:fct_duplica_linha | `aplicar` | 1 | mutação não aplicou: sqlite3.IntegrityError: UNIQUE constraint failed: fct_vendas_diarias.dia |
| mutacao:fct_dia_em_utc | `aplicar` | 1 | mutação não aplicou: sqlite3.IntegrityError: UNIQUE constraint failed: fct_vendas_diarias.dia |
| mutacao:dim_expoe_cpf | `suíte completa` | 1 | DETECTADA |
| mutacao:dim_recorrente_invertido | `suíte completa` | 1 | DETECTADA |
| mutacao:stg_status_minusculo | `suíte completa` | 1 | DETECTADA |

NÃO VERIFICADO:
- mutação fct_duplica_linha não aplicou
- mutação fct_dia_em_utc não aplicou

<!-- squad:resumo
status: CONCLUIDO_COM_LACUNAS
achados: C=0 A=0 M=0 B=0
categorias: 
cmds: ok=2 falha=0 nv=2
mutacoes: total=6 nao_detectadas=0
-->
