# Scorecard de qualidade do squad

_Gerado em 2026-12-10 00:38. 28 registros no ledger, 561 eventos de telemetria._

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
| correcao | 1.00 | 0 |
| regras | 1.00 | 1 |
| seguranca | 0.67 | 1 |
| testes | 1.00 | 0 |
| escopo | 2.00 | 0 |

## Achados registrados por estágio (soma das iterações)

_Um achado que continua aberto é contado em cada iteração. Para o que está aberto agora, veja 'Últimos runs'._

| Estágio | Crítica | Alta | Média | Baixa |
|---|---|---|---|---|
| perfil | 0 | 0 | 0 | 0 |
| impacto | 0 | 0 | 0 | 0 |
| build | 0 | 0 | 0 | 0 |
| orquestracao | 0 | 0 | 3 | 9 |
| adversarial | 0 | 0 | 4 | 2 |
| seguranca | 0 | 1 | 4 | 3 |
| regras | 0 | 0 | 3 | 0 |
| revisao | 0 | 4 | 14 | 18 |

## Erros de produto mais frequentes

| Categoria | Ocorrências | Runs distintos |
|---|---|---|
| lgpd-dado-pessoal | 7 | 1 |
| teste-fraco | 6 | 1 |
| orquestracao-fragil | 6 | 1 |
| doc-desatualizada | 3 | 1 |
| idempotencia | 2 | 1 |
| segredo-hardcoded | 2 | 1 |
| dado-inesperado | 2 | 1 |
| regra-violada | 2 | 1 |
| quebra-de-consumidor | 1 | 1 |
| dinheiro-float | 1 | 1 |

## Falhas de processo do squad

| Grupo | Ocorrências | Principais |
|---|---|---|
| especificacao | 1 | pronto-quando-incompleto (1) |
| desalinhamento | 5 | delegacao-sem-contexto (2), severidade-subestimada (2), relato-divergente (1) |
| verificacao | 0 | - |

Telemetria: relatório fora do contrato corrigido após bloqueio = 33, encerrado fora do contrato = 0, escrita fora da posse bloqueada = 0.

## Verificação (relatada pelos agentes)

- Gates executados com sucesso: 36
- Gates com falha: 0
- Itens NÃO VERIFICADO: 18

## Telemetria por agente (hooks)

| Agente | Invocações | Duração média | Tokens entrada (+cache) | Tokens saída | Modelo mais usado | Custo (US$) | Cmds ok | Cmds falha | Bloqueios |
|---|---|---|---|---|---|---|---|---|---|
| documentador | 1 | 2.1 min | 614.6k | 20.0k | claude-sonnet-5-5 | 0.45 | 14 | 1 | 0 |
| eng-dados | 3 | 6.9 min | 7.34M | 148.7k | claude-opus-5-5 | 6.09 | 79 | 2 | 0 |
| eng-infra | 3 | 1.7 min | 716.7k | 32.2k | claude-opus-5-5 | 1.30 | 21 | 0 | 0 |
| eng-orquestracao | 4 | 2.7 min | 857.8k | 41.1k | claude-opus-5-5 | 1.60 | 27 | 0 | 0 |
| explorador-impacto | 1 | 0.6 min | 33.2k | 5.3k | claude-sonnet-5-5 | 0.09 | 2 | 0 | 0 |
| main | 0 | n/a | 0 | 0 | - | 0.00 | 38 | 0 | 3 |
| perfilador-dados | 1 | 0.6 min | 57.8k | 5.6k | claude-sonnet-5-5 | 0.13 | 3 | 0 | 0 |
| qualidade | 4 | 0.9 min | 592.2k | 21.7k | claude-sonnet-5-5 | 0.52 | 23 | 0 | 1 |
| regras-negocio | 8 | 1.7 min | 2.46M | 92.6k | claude-opus-5-5 | 4.50 | 0 | 0 | 0 |
| revisor | 3 | 4.7 min | 5.14M | 88.1k | claude-opus-5-5 | 4.16 | 79 | 2 | 0 |
| seguranca | 4 | 2.5 min | 2.12M | 49.2k | claude-opus-5-5 | 2.63 | 41 | 0 | 0 |
| testador-adversarial | 6 | 5.5 min | 6.71M | 189.0k | claude-opus-5-5 | 7.30 | 118 | 2 | 1 |

Custo total de subagentes: **US$ 28.76**. A sessão do líder não entra nessa conta.

## Últimos runs

| Run | Modo | Iterações | Desfecho | Em aberto no fim (C/A/M/B) |
|---|---|---|---|---|
| 20261209-200733-vendas-diarias-hardening | G | 3 | APROVADO | 0/0/1/3 |

_Em aberto no fim = contagens da última revisão do run (o que o revisor ainda considera aberto, de todas as origens)._

