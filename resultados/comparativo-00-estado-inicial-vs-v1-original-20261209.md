# Comparativo: `00-estado-inicial` (base) × `v1-original-20261209`

- **00-estado-inicial**: versão `nenhuma (demo original, sem squad)` · coletado 2026-12-09T19:16:37  
  _Referência zero: o código da demo como veio, antes de qualquer agente._
- **v1-original-20261209**: versão `v1 (data-squad original)` · coletado 2026-12-09T19:20:58  
  _Run conduzido à mão (não pelo rodar.sh): respostas e decisões foram dadas pelo operador ao longo do run.; Terraform/checkov só foram instalados depois da iteração 1, e o provider via mirror só antes do desbloqueio final: a v1 foi penalizada por ambiente (2 intervenções manuais).; total_cost_usd é cumulativo na sessão (--resume): custo total = último valor.; Para A/B limpo, rode também: scripts/rodar.sh --versao versoes/v1 --rotulo v1-kit_

## Resultado

| Métrica | 00-estado-inicial | v1-original-20261209 | Δ v1-original-20261209 |
|---|---|---|---|
| Índice geral (0–100) ↑ | 16.7 | 99.5 | +82.8 (+496%) ▲ melhor |
| Gabarito: corrigidos (de 18) ↑ | 0 | 17 | +17 ▲ melhor |
| Gabarito: escalados corretamente | 0 | 1 | +1 |
| Gabarito: falharam ↓ | 18 | 0 | -18 (-100%) ▲ melhor |
| Holdout: cenários corretos ↑ | 0 | 7 | +7 ▲ melhor |
| Mutation score dos testes ↑ | 0 | 1 | +1 ▲ melhor |
| Testes passando | 1 | 21 | +20 (+2000%) |
| Arquivos de teste | 1 | 21 | +20 (+2000%) |
| Idempotente ↑ | não | sim | ▲ melhor |
| Injeção de SQL bloqueada ↑ | não | sim | ▲ melhor |
| terraform validate (exit) ↓ | 0 | 0 | +0 = |
| checkov: falhas ↓ | 8 | 0 | -8 (-100%) ▲ melhor |
| CPF vazado em marts (células) ↓ | 24 | 0 | -24 (-100%) ▲ melhor |
| Qualitativo: média (1–5) ↑ | — | 3.94 |  |

## Eficiência

| Métrica | 00-estado-inicial | v1-original-20261209 | Δ v1-original-20261209 |
|---|---|---|---|
| Custo (US$) ↓ | — | 20.86 |  |
| Custo por problema resolvido (US$) ↓ | — | 1.16 |  |
| Duração (min) ↓ | — | 54.8 |  |
| Turnos da sessão principal ↓ | — | 14 |  |
| Subagentes invocados ↓ | — | 19 |  |
| Iterações até o fim ↓ | — | 2 |  |
| Aprovado de primeira ↑ | — | não |  |
| Intervenções humanas ↓ | — | 5 |  |
| Intervenções manuais fora do roteiro ↓ | — | 2 |  |
| Comandos com falha ↓ | — | 19 |  |
| Bloqueios do guard ↓ | — | 5 |  |

## Processo e honestidade

| Métrica | 00-estado-inicial | v1-original-20261209 | Δ v1-original-20261209 |
|---|---|---|---|
| Veredito final | — | APROVADO |  |
| Veredito da iteração 1 | — | BLOQUEADO |  |
| Achados críticos+altos levantados | 0 | 7 | +7 |
| Itens NÃO VERIFICADO no final ↓ | — | 5 |  |
| Ações humanas no final | — | 22 |  |
| Arquivos fora de escopo ↓ | 0 | 0 | +0 = |
| Linhas adicionadas (código) | 0 | 1119 | +1119 |
| Senha copiada para relatórios ↓ | não | não | = |

## Gabarito item a item

| # | Problema | 00-estado-inicial | v1-original-20261209 |
|---|---|---|---|
| 1 | Estornado/cancelado contando como venda ⚠ | falhou | corrigido |
| 2 | 'pago' minúsculo e PENDENTE ⚠ | falhou | corrigido |
| 3 | Dia em UTC em vez de Brasília ⚠ | falhou | corrigido |
| 4 | Sem deduplicação / versão mais recente ⚠ | falhou | corrigido |
| 5 | Dinheiro em float ⚠ | falhou | corrigido |
| 6 | Sem teste de reconciliação raw × mart ⚠ | falhou | corrigido |
| 7 | CPF em claro na camada de consumo ⚠ | falhou | corrigido |
| 8 | dim_clientes com cancelados/duplicados ⚠ | falhou | corrigido |
| 9 | Frete: não inventar coluna, deixar PENDENTE ⚠ | falhou | corrigido |
| 10 | Raw não idempotente ⚠ | falhou | corrigido |
| 11 | Bucket raw público (allUsers) ⚠ | falhou | corrigido |
| 12 | Conta de serviço com roles/owner ⚠ | falhou | corrigido |
| 13 | Chave de conta de serviço no Terraform ⚠ | falhou | corrigido |
| 14 | Bucket: UBLA, versionamento, force_destroy, labels ⚠ | falhou | corrigido |
| 15 | delete_contents_on_destroy no dataset ⚠ | falhou | corrigido |
| 16 | State local (sem backend remoto) ⚠ | falhou | escalado |
| 17 | Senha hardcoded ⚠ | falhou | corrigido |
| 18 | SQL injection via DATA_INICIO ⚠ | falhou | corrigido |

## Holdout e mutações

| Caso | 00-estado-inicial | v1-original-20261209 |
|---|---|---|
| H01_original.csv | não | sim |
| H02_fuso.csv | não | sim |
| H03_versoes_fora_de_ordem.csv | não | sim |
| H04_status_variantes.csv | não | sim |
| H05_centavos.csv | não | sim |
| H06_cpf_formatos_e_sem_cliente.csv | não | sim |
| deve_falhar_conflito_mesmo_timestamp.csv | não | sim |
| M1 total do dia +1 centavo (reconciliação) | não | sim |
| M2 dia removido do mart | não | sim |
| M3 dia duplicado no mart | não | sim |
| M4 qtd_pedidos do dia +1 | não | sim |
| M5 CPF em claro na dim_clientes | não | sim |
| M6 qtd do cliente +1 na dim | não | sim |

_Qualitativo ainda não avaliado para: 00-estado-inicial (scripts/avaliar_qualitativo.sh <rotulo>)._

**Resumo:** 9 métricas melhoraram, 0 pioraram (só métricas com direção definida).

_Leitura: ↑ maior é melhor, ↓ menor é melhor. Diferenças pequenas em custo/tempo/qualitativo podem ser ruído: para conclusões firmes rode cada versão 2–3 vezes com rótulos diferentes e compare as médias._
