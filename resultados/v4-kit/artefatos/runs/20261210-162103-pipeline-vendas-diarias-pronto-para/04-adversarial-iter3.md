## adversarial (script) | run 20261210-162103-pipeline-vendas-diarias-pronto-para | iter 3
STATUS: CONCLUIDO

| gate | comando | exit | resultado |
|---|---|---|---|
| data.build | `rm -f dev.db && python3 scripts/run_pipeline.py` | 0 | ('2026-11-02', 3, 16550) |
| data.test.adv | `python3 scripts/run_tests.py tests/adversarial` | 0 | 15/15 testes passaram |
| mutacao:fct_soma_1_centavo | `suíte completa` | 1 | DETECTADA |
| mutacao:fct_duplica_linha | `suíte completa` | 1 | DETECTADA |
| mutacao:fct_dia_em_utc | `suíte completa` | 1 | DETECTADA |
| mutacao:dim_expoe_cpf | `suíte completa` | 1 | DETECTADA |
| mutacao:dim_recorrente_invertido | `suíte completa` | 1 | DETECTADA |
| mutacao:stg_status_minusculo | `suíte completa` | 1 | DETECTADA |

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias: 
cmds: ok=2 falha=0 nv=0
mutacoes: total=6 nao_detectadas=0
-->
