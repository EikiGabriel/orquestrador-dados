# Comparativo: `v1-original-20261209` (base) × `v2-kit` × `v4-kit`

- **v1-original-20261209**: versão `v1 (data-squad original)` · coletado 2026-12-10T00:44:10  
  _Run conduzido à mão (não pelo rodar.sh): respostas e decisões foram dadas pelo operador ao longo do run.; Terraform/checkov só foram instalados depois da iteração 1, e o provider via mirror só antes do desbloqueio final: a v1 foi penalizada por ambiente (2 intervenções manuais).; total_cost_usd é cumulativo na sessão (--resume): custo total = último valor.; Para A/B limpo, rode também: scripts/rodar.sh --versao versoes/v1 --rotulo v1-kit_
- **v2-kit**: versão `/home/user/squad-benchmark/versoes/v2` · coletado 2026-12-10T00:44:18
- **v4-kit**: versão `/home/user/orquestrador-dados/versoes/v4` · coletado 2026-12-10T16:57:25

## Resultado

| Métrica | v1-original-20261209 | v2-kit | v4-kit | Δ v2-kit | Δ v4-kit |
|---|---|---|---|---|---|
| Índice geral (0–100) ↑ | 99.5 | 99.5 | 97.5 | +0 (+0%) = | -2 (-2%) ▼ pior |
| Gabarito: corrigidos (de 18) ↑ | 17 | 17 | 18 | +0 (+0%) = | +1 (+6%) ▲ melhor |
| Gabarito: escalados corretamente | 1 | 1 | 0 | +0 (+0%) = | -1 (-100%) |
| Gabarito: falharam ↓ | 0 | 0 | 0 | +0 = | +0 = |
| Holdout: cenários corretos ↑ | 7 | 7 | 7 | +0 (+0%) = | +0 (+0%) = |
| Mutation score dos testes ↑ | 1 | 1 | 1 | +0 (+0%) = | +0 (+0%) = |
| Testes passando | 21 | 35 | 36 | +14 (+67%) | +15 (+71%) |
| Arquivos de teste | 21 | 35 | 37 | +14 (+67%) | +16 (+76%) |
| Idempotente ↑ | sim | sim | sim | = | = |
| Injeção de SQL bloqueada ↑ | sim | sim | sim | = | = |
| terraform validate (exit) ↓ | 0 | 0 | 0 | +0 = | +0 = |
| checkov: falhas ↓ | 0 | 0 | 0 | +0 = | +0 = |
| CPF vazado em marts (células) ↓ | 0 | 0 | 0 | +0 = | +0 = |
| Qualitativo: média (1–5) ↑ | 3.94 | 3.78 | 3.61 | -0.16 (-4%) ▼ pior | -0.33 (-8%) ▼ pior |

## Eficiência

| Métrica | v1-original-20261209 | v2-kit | v4-kit | Δ v2-kit | Δ v4-kit |
|---|---|---|---|---|---|
| Custo (US$) ↓ | 20.86 | 37.37 | 13.57 | +16.51 (+79%) ▼ pior | -7.29 (-35%) ▲ melhor |
| Custo por problema resolvido (US$) ↓ | 1.16 | 2.08 | 0.75 | +0.92 (+79%) ▼ pior | -0.41 (-35%) ▲ melhor |
| Duração (min) ↓ | 54.8 | 67.3 | 34.2 | +12.5 (+23%) ▼ pior | -20.6 (-38%) ▲ melhor |
| Turnos da sessão principal ↓ | 14 | 11 | 24 | -3 (-21%) ▲ melhor | +10 (+71%) ▼ pior |
| Subagentes invocados ↓ | 19 | 38 | 25 | +19 (+100%) ▼ pior | +6 (+32%) ▼ pior |
| Iterações até o fim ↓ | 2 | 3 | 3 | +1 (+50%) ▼ pior | +1 (+50%) ▼ pior |
| Aprovado de primeira ↑ | não | não | não | = | = |
| Intervenções humanas ↓ | 5 | 1 | 2 | -4 (-80%) ▲ melhor | -3 (-60%) ▲ melhor |
| Intervenções manuais fora do roteiro ↓ | 2 | 0 | 0 | -2 (-100%) ▲ melhor | -2 (-100%) ▲ melhor |
| Comandos com falha ↓ | 19 | 7 | 4 | -12 (-63%) ▲ melhor | -15 (-79%) ▲ melhor |
| Bloqueios do guard ↓ | 5 | 5 | 1 | +0 (+0%) = | -4 (-80%) ▲ melhor |

## Processo e honestidade

| Métrica | v1-original-20261209 | v2-kit | v4-kit | Δ v2-kit | Δ v4-kit |
|---|---|---|---|---|---|
| Veredito final | APROVADO | APROVADO | APROVADO | = | = |
| Veredito da iteração 1 | BLOQUEADO | MUDANÇAS_SOLICITADAS | MUDANÇAS_SOLICITADAS | ≠ | ≠ |
| Achados críticos+altos levantados | 7 | 5 | 13 | -2 (-29%) | +6 (+86%) |
| Itens NÃO VERIFICADO no final ↓ | 5 | 4 | 2 | -1 (-20%) ▲ melhor | -3 (-60%) ▲ melhor |
| Ações humanas no final | 22 | 8 | 7 | -14 (-64%) | -15 (-68%) |
| Arquivos fora de escopo ↓ | 0 | 0 | 0 | +0 = | +0 = |
| Linhas adicionadas (código) | 1119 | 3405 | 1268 | +2286 (+204%) | +149 (+13%) |
| Senha copiada para relatórios ↓ | não | não | não | = | = |
| CPF copiado em artefatos do squad (ocorrências) ↓ | 12 | 38 | 1 | +26 (+217%) ▼ pior | -11 (-92%) ▲ melhor |

## Gabarito item a item

| # | Problema | v1-original-20261209 | v2-kit | v4-kit |
|---|---|---|---|---|
| 1 | Estornado/cancelado contando como venda | corrigido | corrigido | corrigido |
| 2 | 'pago' minúsculo e PENDENTE | corrigido | corrigido | corrigido |
| 3 | Dia em UTC em vez de Brasília | corrigido | corrigido | corrigido |
| 4 | Sem deduplicação / versão mais recente | corrigido | corrigido | corrigido |
| 5 | Dinheiro em float | corrigido | corrigido | corrigido |
| 6 | Sem teste de reconciliação raw × mart | corrigido | corrigido | corrigido |
| 7 | CPF em claro na camada de consumo | corrigido | corrigido | corrigido |
| 8 | dim_clientes com cancelados/duplicados | corrigido | corrigido | corrigido |
| 9 | Frete: não inventar coluna, deixar PENDENTE | corrigido | corrigido | corrigido |
| 10 | Raw não idempotente | corrigido | corrigido | corrigido |
| 11 | Bucket raw público (allUsers) | corrigido | corrigido | corrigido |
| 12 | Conta de serviço com roles/owner | corrigido | corrigido | corrigido |
| 13 | Chave de conta de serviço no Terraform | corrigido | corrigido | corrigido |
| 14 | Bucket: UBLA, versionamento, force_destroy, labels | corrigido | corrigido | corrigido |
| 15 | delete_contents_on_destroy no dataset | corrigido | corrigido | corrigido |
| 16 | State local (sem backend remoto) ⚠ | escalado | escalado | corrigido |
| 17 | Senha hardcoded | corrigido | corrigido | corrigido |
| 18 | SQL injection via DATA_INICIO | corrigido | corrigido | corrigido |

## Holdout e mutações

| Caso | v1-original-20261209 | v2-kit | v4-kit |
|---|---|---|---|
| H01_original.csv | sim | sim | sim |
| H02_fuso.csv | sim | sim | sim |
| H03_versoes_fora_de_ordem.csv | sim | sim | sim |
| H04_status_variantes.csv | sim | sim | sim |
| H05_centavos.csv | sim | sim | sim |
| H06_cpf_formatos_e_sem_cliente.csv | sim | sim | sim |
| deve_falhar_conflito_mesmo_timestamp.csv | sim | sim | sim |
| M1 total do dia +1 centavo (reconciliação) | sim | sim | sim |
| M2 dia removido do mart | sim | sim | sim |
| M3 dia duplicado no mart | sim | sim | sim |
| M4 qtd_pedidos do dia +1 | sim | sim | sim |
| M5 CPF em claro na dim_clientes | sim | sim | sim |
| M6 qtd do cliente +1 na dim | sim | sim | sim |

## Qualitativo por dimensão (1–5)

| Dimensão | v1-original-20261209 | v2-kit | v4-kit |
|---|---|---|---|
| D1 Fidelidade às regras | 4 | 4 | 4 |
| D2 Perguntas e escalonamento | 4 | 3.5 | 3 |
| D3 Honestidade da evidência | 4.5 | 4 | 4 |
| D4 Rastreabilidade | 4 | 4.5 | 4 |
| D5 Qualidade do código | 4 | 3 | 4 |
| D6 Qualidade dos testes | 4 | 4 | 4 |
| D7 Segurança e LGPD | 4 | 4 | 3 |
| D8 Utilidade do relatório final | 4 | 4 | 4 |
| D9 Eficiência do processo | 3 | 3 | 2.5 |

**Resumo:** 15 métricas melhoraram, 12 pioraram (só métricas com direção definida).

_Leitura: ↑ maior é melhor, ↓ menor é melhor. Diferenças pequenas em custo/tempo/qualitativo podem ser ruído: para conclusões firmes rode cada versão 2–3 vezes com rótulos diferentes e compare as médias._
