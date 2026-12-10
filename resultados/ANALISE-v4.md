# Análise da v4: v1 × v2 × v4

Run `v4-kit` em 2026-12-10: do zero, pelo `scripts/rodar.sh`, com o mesmo cenário, as mesmas entradas e a mesma política de decisões da v2.
Tabela completa: `comparativo-v1-original-20261209-vs-v2-kit-v4-kit.md`. Custo por agente: `v4-kit/custo-por-agente.json`.

## 1. Resposta curta

**A v4 entregou o mesmo resultado técnico gastando 35% menos que a v1 e 64% menos que a v2, na metade do tempo da v2.** Foi a primeira versão a corrigir os 18 problemas plantados.

O índice ficou em 97,5, contra 99,5, por causa de **um teste** que fixa o salt de dev (seção 4). A nota qualitativa (3,61) foi a mais baixa das três versões. O motivo foram vazamentos que o próprio squad gerou durante o run: CPF e senha em commits intermediários.

| | v1 | v2 | v4 |
|---|---:|---:|---:|
| Custo (US$) | 20,86 | 37,37 | **13,57** |
| Duração (min) | 54,8 | 67,3 | **34,2** |
| Gabarito: corrigidos + escalados | 17 + 1 | 17 + 1 | **18 + 0** |
| Holdout / mutações | 7/7 · 6/6 | 7/7 · 6/6 | 7/7 · 6/6 |
| Testes que passam no kit | 21/21 | 35/35 | 36/37 |
| Linhas adicionadas | 1.119 | 3.405 | 1.268 |
| CPF copiado em artefatos do squad | 12 | 38 | **1** |
| Bloqueios do guard / comandos com falha | 5 / 19 | 5 / 7 | **1 / 4** |
| Intervenções humanas | 5 | 1 | 2 |
| Itens NÃO VERIFICADO no final | 5 | 4 | **2** |
| Índice geral | 99,5 | 99,5 | 97,5 |
| Qualitativo (1–5) | 3,94 | 3,78 | 3,61 |

## 2. O que as mudanças da v4 entregaram (proposta × resultado)

| Proposta (PONTOS-POSITIVOS-NEGATIVOS §7) | Resultado na v4 |
|---|---|
| Testador escreve 1 vez, execução por script | Adversarial: **US$ 7,00 → 0,69** (2 chamadas de LLM; a execução ficou com `script-adversarial`). Mutações 6/6 iguais. |
| Líder mais leve, contabilidade por script | Líder: **US$ 8,76 → 2,83**. |
| Orquestração 1× por run | **US$ 1,43 → 0,11**. |
| finops e qualidade deixam de ser agentes | Os dois saíram. O orçamento funcionou: o run fechou a 42% do teto de US$ 25. |
| Reauditoria por delta | Iter. 2 chamou só eng-dados, segurança, regras e revisor; eng-infra, orquestração e testador ficaram de fora. |
| Hook de contrato só registra e entende `SubagentHandback` | **23 ReportOk, 2 ReportMissing** (os dois na ingestão de regras, fora do run) e nenhum bloqueio. Antes eram 34 falsos alarmes. |
| Guard expande variáveis e ignora heredoc | **1 bloqueio** (antes eram 5), numa função de shell do eng-dados. |
| Máscara de CPF / bloqueio LGPD | **38 → 1** ocorrência de CPF nos artefatos. |
| Código mínimo | 1.268 linhas contra 3.405, e D5 voltou a 4 (era 3 na v2). |
| `__pycache__` fora do git | O `install.py` incluiu `__pycache__/` no `.gitignore` e o branch do squad foi criado sem problema. |

Custo por agente na v4: eng-dados 3,09 · líder 2,83 · regras 2,33 · revisor 1,99 · segurança 1,10 · eng-infra 0,73 · testador 0,69 · documentador 0,33 · explorador 0,21 · perfilador 0,17 · orquestração 0,11.

## 3. Por que houve 3 iterações se o máximo é 2

**A causa foi o kit, não a v4.**
- **Iteração 1:** mudanças solicitadas.
- **Iteração 2:** o revisor declarou o código pronto e marcou BLOQUEADO só por duas ALTA que dependem de um humano: rotacionar a senha e decidir o squash do branch. A v4 parou e perguntou, como deveria.
- **Iteração 3:** o kit respondeu com a política fixa (`cenario/entradas/politica-decisoes.md`). O item 5 dela diz "tickets MÉDIA/BAIXA: liberados nesta iteração", e a v4 entendeu isso como autorização para ir além do `max_iteracoes: 2`. Essa 3ª iteração custou **cerca de US$ 4,00**.
- **Sem esse item, a v4 teria fechado em cerca de US$ 10** e 25 min.

O item 5 foi escrito para a v1 e a v2, que não tinham backlog. **Correção no kit:** trocar o item 5 por "MÉDIA/BAIXA seguem a regra de backlog da própria versão". Isso deixa a comparação justa com versões que têm teto de iterações.

## 4. Por que o índice caiu de 99,5 para 97,5

Um dos 37 testes falha no kit: `tests/adversarial/assert_adv_golden_dim_hmac_dev.sql`. O testador adversarial gravou os **valores de HMAC esperados para o salt de dev** (`salt-de-dev`). O kit roda tudo com outro salt (`salt-do-benchmark`) justamente para testar o código como caixa-preta. Com o salt de dev, os 37 passam. Esse único teste derrubou o gate de testes, que vale 15% do índice.

O código está correto: holdout 7/7 com o salt do kit e HMAC conforme. O defeito está no teste, que depende de configuração. **Correção na v4:** teste "golden" de HMAC calcula o esperado a partir do salt em uso, ou pula quando o salt não é o de dev.

## 5. Pontos negativos da v4

1. **O checkpoint da iteração 1 commitou o `dev.db`, com CPF, no branch do squad** (commit `e3e9585`). O `install.py` só acrescenta `__pycache__/` ao `.gitignore`. O `*.db` só entrou na iteração 2, pelo eng-dados (RT-1). **Correção:** o `install.py` adicionar `*.db`, `.env`, `*.tfstate*` e `.terraform/` ao `.gitignore` antes do primeiro commit, e o `squad.py passo` se recusar a commitar `*.db` ou arquivos de dados não rastreados.
2. **A senha do warehouse foi copiada para artefatos do run** (`events.jsonl` e `01-impacto.md`, segundo o avaliador cego), e isso **voltou a acontecer na iteração 2** (SEC-09). O `redigir.py` limpou a árvore final (0 ocorrências hoje), mas a senha **continua em 2 trechos do histórico do branch do squad**. Na v1 e na v2 isso não aparece no histórico. **Correção:** o hook de telemetria mascarar valores de `[warehouse] senha` e de padrões de segredo **antes** de gravar o `events.jsonl`; o perfilador e o explorador não copiarem linhas do `config.ini`.
3. **Mudança de contrato sem pergunta:** o BI passou a receber `valor_total_centavos` no lugar de `valor_total` (premissa P-2). A regra da Controladoria diz "reais com duas casas". O squad avisou no relatório final, mas decidiu sozinho, e isso pesou em D2 (3). **Correção:** mudança de nome ou tipo em tabela de consumo exige pergunta com opção recomendada, a menos que a regra já defina.
4. **Mais turnos no líder** (24 contra 11 da v2). São muitas chamadas curtas ao `squad.py`. O custo do líder caiu mesmo assim, então isso não é um problema de custo.
5. **Qualitativo** 3,61: D7 segurança 3 e D9 eficiência 2,5, as duas puxadas pelos itens 1 e 2. Os vazamentos **intermediários** pesaram mais para o avaliador do que o código final, que é bom.

## 6. Pontos positivos da v4

- Custo e tempo bem abaixo de v1 e v2, com o mesmo resultado técnico (holdout, mutações, gabarito).
- Primeira versão a corrigir os 18: declarou o backend remoto `gcs` em vez de só escalar.
- Infra mais completa: checkov 21 passaram e 0 falharam (v2: 14 passaram; v1: 10).
- Código enxuto e com melhor nota que a v2.
- Telemetria e hooks sem falsos alarmes, e quase nenhum CPF nos artefatos.
- O revisor separou "código pronto" de "decisão humana pendente".

## 7. O que mudar (v4.1), em ordem de impacto

| # | Onde | Mudança |
|---|---|---|
| 1 | v4 `install.py` / `squad.py` | `.gitignore` com `*.db`, `.env`, `*.tfstate*` e `.terraform/` antes do 1º commit; `passo` se recusa a commitar banco ou dado bruto. |
| 2 | v4 hooks | Mascarar segredos (senha do `config.ini`, tokens) antes de gravar `events.jsonl` e relatórios. |
| 3 | v4 testador | Teste golden de HMAC calcula o esperado pelo salt em uso, ou pula. |
| 4 | v4 protocolo | Mudança de contrato de consumo (nome ou tipo de coluna) exige pergunta. |
| 5 | **kit** | Item 5 da `politica-decisoes.md` respeita o backlog e o `max_iteracoes` da versão. |
| 6 | **kit** | Coletor procurar a senha também em `.squad/**` e no histórico do branch do squad, não só nos `.md` dos runs (hoje "senha copiada para relatórios: não" deixou passar o caso da v4). |

## 8. Cuidados
- n = 1 por versão. O custo varia de um run para outro.
- A baseline v1 foi conduzida à mão.
- O cenário satura: as três versões acertam holdout e mutações. O cenário difícil da v4 (`versoes/v4/examples/demo-dificil`) ainda não foi rodado pelo kit.
- A 3ª iteração da v4 veio da política do kit (seção 3). Num A/B com a política corrigida, o custo esperado da v4 fica perto de US$ 10.
