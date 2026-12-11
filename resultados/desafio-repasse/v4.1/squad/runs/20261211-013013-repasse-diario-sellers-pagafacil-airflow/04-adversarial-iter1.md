## adversarial (script) | run 20261211-013013-repasse-diario-sellers-pagafacil-airflow | iter 1
STATUS: CONCLUIDO

| gate | comando | exit | resultado |
|---|---|---|---|
| data.build | `rm -f dev.db && python3 scripts/run_pipeline.py` | 0 | repasse: data_ref=2026-12-01 arquivo_do_dia=sim modo=calculo publicado=nao |
| data.test.adv | `python3 scripts/run_tests.py tests/adversarial` | 0 | 12/12 testes passaram |
| mutacao:comissao_mais_1_centavo_formula_fechada | `suíte completa` | 1 | DETECTADA |
| mutacao:data_repasse_em_utc_venda_madrugada | `suíte completa` | 1 | DETECTADA |
| mutacao:trunca_saldo_devedor_em_zero | `suíte completa` | 1 | DETECTADA |
| mutacao:vaza_cpf_na_camada_consumo | `suíte completa` | 1 | DETECTADA |
| mutacao:tira_venda_moeda_estrangeira_da_quarentena | `suíte completa` | 1 | DETECTADA |
| mutacao:libera_descredenciado_sem_registro | `suíte completa` | 1 | DETECTADA |

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias: 
cmds: ok=2 falha=0 nv=0
mutacoes: total=6 nao_detectadas=0
-->
