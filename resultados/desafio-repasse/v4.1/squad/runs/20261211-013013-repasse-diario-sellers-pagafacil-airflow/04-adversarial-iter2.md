## adversarial (script) | run 20261211-013013-repasse-diario-sellers-pagafacil-airflow | iter 2
STATUS: CONCLUIDO

| gate | comando | exit | resultado |
|---|---|---|---|
| data.build | `rm -f dev.db && python3 scripts/run_pipeline.py` | 0 | repasse: data_ref=2026-12-01 arquivo_do_dia=sim modo=calculo publicado=nao |
| data.test.adv | `python3 scripts/run_tests.py tests/adversarial` | 0 | 17/17 testes passaram |
| mutacao:comissao_mais_1_centavo_formula_fechada | `suíte completa` | 1 | DETECTADA |
| mutacao:publica_dia_sem_arquivo | `suíte completa` | 1 | DETECTADA |
| mutacao:view_mostra_repasse_sem_publicacao_do_dia | `suíte completa` | 1 | DETECTADA |
| mutacao:view_valor_em_real_float | `suíte completa` | 1 | DETECTADA |
| mutacao:publica_retido_sem_liberacao | `suíte completa` | 1 | DETECTADA |
| mutacao:ajuste_em_venda_nao_publicada_duplica_desconto | `suíte completa` | 1 | DETECTADA |

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias: 
cmds: ok=2 falha=0 nv=0
mutacoes: total=6 nao_detectadas=0
-->
