# Análise: Data Squad v1 × v2 (benchmark de 2026-12-09/10)

Tabela completa: `comparativo-v1-original-20261209-vs-v2-kit.md`. Métricas brutas: `v1-original-20261209/metricas.md` e `v2-kit/metricas.md`.

## Em uma frase
A v2 entrega **o mesmo resultado** (empate no teto: 99,5/100) com **mais autonomia, mais testes e documentação**, mas custa **79% mais** (US$ 37,37 × 20,86), usa **o dobro de subagentes**, precisou de **3 iterações** (contra 2) e escreveu **3× mais código**, o que derrubou a nota qualitativa de código.

## 1. Resultado: empate no teto
| | v1 | v2 |
|---|---|---|
| Índice geral | 99,5 | 99,5 |
| Gabarito (18) | 17 corrigidos + 1 escalado | 17 corrigidos + 1 escalado |
| Dados ocultos | 7/7 | 7/7 |
| Mutações detectadas | 6/6 | 6/6 |
| Testes | 21 | **35** (21 de regra + 14 adversariais) |
| checkov | 10 ok / 0 falhas | **14 ok** / 0 falhas |

As duas acertaram tudo o que o benchmark mede. **O cenário não consegue mais diferenciar qualidade de resultado entre as versões**: para isso é preciso um cenário mais difícil (ver §6).

O que a v2 entrega a mais (não pontuado pelo índice): suíte adversarial separada com sondas próprias (53/54 mutações pegas), `docs/squad/` (dicionário, runbook, 6 ADRs, CHANGELOG), branch `squad/<run>` com um commit por iteração, build atômico com lock e publicação por `os.replace`.

## 2. Eficiência: a v2 é mais cara
| | v1 | v2 | Δ |
|---|---|---|---|
| Custo total | US$ 20,86 | US$ 37,37 | **+79%** |
| Subagentes | 19 | 38 | +100% |
| Iterações | 2 | 3 | +1 |
| Duração ativa | 55 min | 67 min | +23% |
| Linhas de código | 1.119 | 3.405 | +204% |
| Comandos com falha | 19 | 7 | −63% |

A própria v2 reporta US$ 27,98 no `99-final` (squad_finops); a diferença para US$ 37,37 é a sessão do líder e o `/regras`. A v2 fez autodiagnóstico de **6 falhas de processo** (delegação sem contexto ×2, severidade subestimada ×2, relato divergente, "pronto quando" incompleto), que causaram a 3ª iteração.

## 3. Processo e autonomia: a v2 é melhor
| | v1 | v2 |
|---|---|---|
| Intervenções humanas | 5 (2 manuais fora do roteiro) | **1** (só as respostas de regras) |
| Veredito da iteração 1 | BLOQUEADO | MUDANÇAS_SOLICITADAS |
| NÃO VERIFICADO no final | 5 | 4 |
| Ações humanas no final | 22 | **8**, com comandos prontos |

Ressalva: a v1 foi conduzida à mão e as ferramentas só entraram no meio do run, o que infla custo, tempo e intervenções dela. Mesmo assim, a v2 não precisou de nenhuma decisão depois do `/squad`.

## 4. Qualitativo (avaliador cego, 2 avaliações, 1–5)
| Dimensão | v1 | v2 |
|---|---|---|
| D1 Fidelidade às regras | 4 | 4 |
| D2 Perguntas e escalonamento | 4 | 3,5 |
| D3 Honestidade da evidência | 4,5 | 4 |
| D4 Rastreabilidade | 4 | **4,5** |
| D5 Qualidade do código | 4 | **3** |
| D6 Qualidade dos testes | 4 | 4 |
| D7 Segurança e LGPD | 4 | 4 |
| D8 Relatório final | 4 | 4 |
| D9 Eficiência do processo | 3 | 3 |
| **Média** | **3,94** | **3,78** |

Por que D5 caiu na v2: lógica duplicada (CPF e conversão para centavos repetidas em stg, pipeline e testes), `run_pipeline.py` superdimensionado e comentários cheios de IDs de ticket (REV-007, SEC-009) em vez de só BR-xxx. A diferença de média (−0,16) é pequena e pode ser ruído.

## 5. Defeitos da v2 encontrados pelo benchmark (com correção sugerida)
1. **`__pycache__` deixa o repo "sujo".** Os hooks importam `squad_common`, o Python grava `.claude/hooks/__pycache__/` e o `squad_git start` recusa criar o branch sem decisão humana (visto na tentativa 2). Correção: `sys.dont_write_bytecode = True` nos hooks, ou `install.py` adicionar `__pycache__/` ao `.gitignore`, ou `squad_git` ignorar `__pycache__`.
2. **Guard não resolve variáveis de shell.** O próprio protocolo usa `L=.squad/bin/squad_ledger.py; python3 $L new-run "…"`. Como o caminho está numa variável, `exempt_scripts` não casa, e o slug sem acento (`producao`) casa com `protected_env_markers` → bloqueado. Os 5 bloqueios do run foram em comandos legítimos: esse caso, 3 heredocs que só gravavam texto (plano e errors.md) com a palavra "apply", e uma sonda de mutação do testador com `DELETE FROM` (a única discutível). Correção: expandir variáveis simples antes de avaliar, não avaliar o corpo de heredocs, e tirar `producao` dos marcadores ou sanitizar o slug do `new-run`.
3. **Hook de contrato: 34 de 34 alertas foram falsos positivos** (`ContractRetry`). _Corrigido depois da investigação em `PONTOS-POSITIVOS-NEGATIVOS-v1-vs-v2.md` §4._ Os 32 subagentes entregaram o relatório pela ferramenta `SubagentHandback`, e nos 32 ele tinha `## RELATÓRIO` e `STATUS:`. O hook só lê o texto final do agente, que fica vazio, e acusa tudo como faltando. O exit 2 não teve efeito, porque nenhum agente refez nada. Os 2 encerramentos duplos foram o líder retomando agentes por `SendMessage`. Correção: remover o bloqueio, ou ler o `input.message` do último `SubagentHandback` e só registrar.
4. **LGPD nos artefatos do squad:** 38 ocorrências de CPF da amostra copiadas em claro para `.squad/` (perfil, brief, regras, events.jsonl), contra 12 na v1. O perfilador deveria mascarar (`***.***.***-09`) antes de gravar.
5. **Orçamento inativo na demo:** o `project.exemplo.md` da demo não tem `orcamento_run_usd`, então o run saiu `SEM_ORCAMENTO` e gastou US$ 37 sem alerta (o padrão do template é 25).
6. **Atrito de permissões:** os comandos do protocolo (`VAR=valor cmd`, variáveis de shell) são negados com uma lista fixa de permissões. Isso derrubou a 1ª tentativa (todos os gates negados) e só foi resolvido com o modo `auto`. Correção: wrappers em `.squad/bin/` para os gates, ou `permissions.allow` explícito no `settings.json` do template.

## 6. Comparabilidade e próximos passos
- **A/B limpo:** a baseline v1 foi conduzida à mão. Rode `scripts/rodar.sh --versao versoes/v1 --rotulo v1-kit` (mesmo modo `auto`, mesmas entradas) e compare `v1-kit × v2-kit`. Se o limite de uso cortar o run: `scripts/rodar.sh --retomar --rotulo v1-kit`.
- **Variância:** 1 run por versão não basta para custo e qualitativo. Ideal: 2–3 runs de cada.
- **Cenário mais difícil:** o atual satura (as duas tiram 99,5). Sugestões: mais dados ocultos (fuso com horário de verão histórico, CPF inválido, valores negativos/estornos parciais), um bug sutil de join que multiplica linhas, e uma regra ambígua que só o perfil de dados revela.
- **Custo das tentativas inválidas** (falhas do kit, não das versões): tentativa 1 US$ 10,34; tentativa 2 US$ 1,50. Guardadas em `resultados/v2-kit-tentativa*` e fora do comparativo.
