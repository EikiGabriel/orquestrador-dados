# Scorecard de qualidade do squad

_Gerado em 2026-12-10 16:52. 22 registros no ledger, 275 eventos de telemetria._

## Visão geral

| Métrica | Valor |
|---|---|
| Runs registrados | 1 |
| Aprovação de primeira (iteração 1) | 0% (0/1) |
| Iterações médias até aprovar | 3.00 |
| Desfechos finais | APROVADO: 1 |
| Contestações de tickets | 0 |
| Bugs que escaparam (registrados) | 0 |

## Por modo (triagem)

| Modo | Runs | Aprovação de primeira | Iterações até aprovar |
|---|---|---|---|
| G | 1 | 0% | 3.00 |

## Rubrica do revisor (média 0–2)

| Dimensão | Média | Notas 0 |
|---|---|---|
| correcao | 2.00 | 0 |
| regras | 1.67 | 0 |
| seguranca | 1.00 | 0 |
| testes | 1.67 | 0 |
| escopo | 1.33 | 0 |

## Achados registrados por estágio (soma das iterações)

_Um achado que continua aberto é contado em cada iteração. Para o que está aberto agora, veja 'Últimos runs'._

| Estágio | Crítica | Alta | Média | Baixa |
|---|---|---|---|---|
| build | 0 | 0 | 3 | 3 |
| orquestracao | 0 | 0 | 1 | 4 |
| adversarial | 0 | 0 | 0 | 0 |
| seguranca | 0 | 5 | 4 | 2 |
| regras | 0 | 1 | 1 | 9 |
| revisao | 0 | 7 | 12 | 24 |

## Erros de produto mais frequentes

| Categoria | Ocorrências | Runs distintos |
|---|---|---|
| teste-divergente | 6 | 1 |
| segredo-fraco | 5 | 1 |
| teste-fraco | 4 | 1 |
| iac-permissao | 3 | 1 |
| orquestracao-fragil | 3 | 1 |
| segredo-hardcoded | 3 | 1 |
| iam-acl-default | 3 | 1 |
| auditoria-ausente | 3 | 1 |
| tfstate | 3 | 1 |
| segredo-em-log | 3 | 1 |

## Falhas de processo do squad

| Grupo | Ocorrências | Principais |
|---|---|---|
| especificacao | 0 | - |
| desalinhamento | 0 | - |
| verificacao | 0 | - |

Telemetria: relatório fora do contrato corrigido após bloqueio = 0, encerrado fora do contrato = 0, escrita fora da posse bloqueada = 0.

## Verificação (relatada pelos agentes)

- Gates executados com sucesso: 137
- Gates com falha: 4
- Itens NÃO VERIFICADO: 38

## Telemetria por agente (hooks)

| Agente | Invocações | Duração média | Tokens entrada (+cache) | Tokens saída | Modelo mais usado | Custo (US$) | Cmds ok | Cmds falha | Bloqueios |
|---|---|---|---|---|---|---|---|---|---|
| documentador | 1 | 0.9 min | 122.0k | 8.9k | claude-sonnet-5-5 | 0.19 | 4 | 1 | 0 |
| eng-dados | 5 | 2.9 min | 3.07M | 81.8k | claude-opus-5-5 | 3.14 | 55 | 1 | 1 |
| eng-infra | 2 | 1.5 min | 451.2k | 18.8k | claude-opus-5-5 | 0.80 | 14 | 0 | 0 |
| eng-orquestracao | 1 | 0.3 min | 24.1k | 2.5k | claude-sonnet-5-5 | 0.07 | 1 | 0 | 0 |
| explorador-impacto | 1 | 0.7 min | 90.9k | 4.9k | claude-sonnet-5-5 | 0.12 | 3 | 0 | 0 |
| main | 0 | n/a | 0 | 0 | - | 0.00 | 35 | 0 | 0 |
| perfilador-dados | 1 | 0.5 min | 73.3k | 4.2k | claude-sonnet-5-5 | 0.10 | 4 | 0 | 0 |
| regras-negocio | 6 | 1.5 min | 1.11M | 68.0k | claude-opus-5-5 | 2.62 | 0 | 0 | 0 |
| revisor | 3 | 2.2 min | 1.82M | 43.4k | claude-opus-5-5 | 2.06 | 39 | 1 | 0 |
| seguranca | 3 | 1.3 min | 876.7k | 24.1k | claude-opus-5-5 | 1.17 | 28 | 1 | 0 |
| testador-adversarial | 2 | 1.3 min | 408.9k | 20.3k | claude-opus-5-5 | 0.76 | 12 | 0 | 0 |

Custo total de subagentes: **US$ 11.02**. A sessão do líder não entra nessa conta.

## Últimos runs

| Run | Modo | Iterações | Desfecho | Em aberto no fim (C/A/M/B) |
|---|---|---|---|---|
| 20261210-162103-pipeline-vendas-diarias-pronto-para | G | 3 | APROVADO | 0/2/2/5 |

_Em aberto no fim = contagens da última revisão do run (o que o revisor ainda considera aberto, de todas as origens)._

