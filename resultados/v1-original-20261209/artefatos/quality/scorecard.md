# Scorecard de qualidade do squad

_Gerado em 2026-12-09 18:50. 13 registros no ledger, 182 eventos de telemetria._

## Visão geral

| Métrica | Valor |
|---|---|
| Runs registrados | 1 |
| Runs com revisão | 1 |
| Aprovação de primeira (iteração 1) | 0% (0/1) |
| Iterações médias até aprovar | 2.0 |
| Desfechos finais | APROVADO: 1 |
| Bugs que escaparam (registrados) | 0 |

## Achados por estágio

| Estágio | Crítica | Alta | Média | Baixa |
|---|---|---|---|---|
| build | 0 | 0 | 0 | 0 |
| seguranca | 0 | 2 | 7 | 8 |
| regras | 0 | 2 | 2 | 2 |
| revisao | 0 | 5 | 5 | 6 |

## Categorias de erro mais frequentes

| Categoria | Ocorrências | Runs distintos |
|---|---|---|
| gate-nao-executado | 8 | 1 |
| segredo-historico | 7 | 1 |
| dado-pessoal-log | 3 | 1 |
| regressao-sem-teste | 3 | 1 |
| dados-pessoais-acesso | 2 | 1 |
| iac-state | 2 | 1 |
| pseudonimizacao | 2 | 1 |
| minimizacao | 2 | 1 |
| publicacao-sem-gate | 2 | 1 |
| ambiente-bloqueio | 2 | 1 |

## Verificação (relatada pelos agentes)

- Gates executados com sucesso: 26
- Gates com falha: 2
- Itens NÃO VERIFICADO: 35

## Telemetria por agente (hooks)

| Agente | Invocações | Duração média | Comandos ok | Comandos com falha | Bloqueios do guard |
|---|---|---|---|---|---|
| eng-dados | 2 | 6.6 min | 37 | 12 | 0 |
| eng-infra | 2 | 1.9 min | 9 | 2 | 0 |
| main | 0 | n/a | 7 | 0 | 2 |
| qualidade | 4 | 1.0 min | 17 | 2 | 1 |
| regras-negocio | 6 | 3.5 min | 0 | 0 | 0 |
| revisor | 3 | 4.2 min | 41 | 3 | 1 |
| seguranca | 2 | 3.0 min | 11 | 0 | 0 |

## Últimos runs

| Run | Iterações | Desfecho | Crít+Alta encontrados |
|---|---|---|---|
| 20261209-174932-vendas-diarias-pronto | 2 | APROVADO | 9 |

