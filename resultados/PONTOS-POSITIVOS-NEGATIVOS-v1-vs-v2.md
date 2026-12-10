# v1 × v2: o que ajudou, o que não ajudou e o que mudar na v3

Base: run `v1-original-20261209` × run `v2-kit` (mesmo cenário, mesmas respostas, mesmo gabarito).
Complementa `ANALISE-v1-vs-v2.md` com uma pergunta só: **cada coisa nova da v2 se pagou?**

> Custo por agente: `scripts/custo_por_agente.py`, que lê os transcripts de cada subagente e reparte o custo total medido pelos tokens (entrada 1 · escrita de cache 1,25 · leitura de cache 0,1 · saída 5). É estimativa, mas a ordem de grandeza por agente é confiável. Dados brutos: `resultados/<run>/custo-por-agente.json`.

## 1. Resposta curta

- **Resultado igual.** As duas tiraram 99,5. Mesmos 17 corrigidos + 1 escalado, holdout 7/7 e mutações 6/6. Nada do que a v2 acrescentou mudou uma nota do gabarito, do holdout ou das mutações.
- **A v2 custou US$ 16,51 a mais (+79%), demorou 12,5 min a mais e fez uma iteração a mais.** Quase todo o aumento tem três origens:
  1. **agentes novos: +US$ 9,62**, dos quais o testador adversarial sozinho custou US$ 7,00;
  2. **líder mais pesado: +US$ 5,60**;
  3. **a 3ª iteração: cerca de US$ 5,30**, gastos endurecendo casos de borda fora do escopo da tarefa.
- **O que a v2 ganhou de verdade** não aparece no gabarito:
  - 1 intervenção humana contra 5;
  - 8 ações humanas objetivas contra 22;
  - retomada após o limite de uso, que funcionou;
  - branch e commit por iteração;
  - 35 testes contra 21;
  - infra mais bem auditada (checkov 14 passaram contra 10).
- **Hook de contrato: zero utilidade neste run.** Ele não fez nenhum agente refazer nada. Os 34 alertas foram **falsos positivos**, e a causa está na seção 4.

## 2. De onde vieram os US$ 16,51 a mais

| Agente | v1 (US$) | v2 (US$) | Δ | Invocações v1 → v2 |
|---|---:|---:|---:|---|
| **testador-adversarial** (novo) | — | 7,00 | **+7,00** | 0 → 5 |
| **líder** (sessão principal) | 3,15 | 8,76 | **+5,61** | 1 → 1 |
| eng-dados | 4,51 | 6,13 | +1,62 | 2 → 3 |
| **eng-orquestracao** (novo) | — | 1,43 | +1,43 | 0 → 3 |
| **documentador** (novo) | — | 0,82 | +0,82 | 0 → 1 |
| seguranca | 2,04 | 2,45 | +0,41 | 2 → 3 |
| revisor | 3,88 | 4,20 | +0,32 | 3 → 3 |
| eng-infra | 0,89 | 1,16 | +0,27 | 2 → 3 |
| **perfilador-dados** (novo) | — | 0,21 | +0,21 | 0 → 1 |
| **explorador-impacto** (novo) | — | 0,16 | +0,16 | 0 → 1 |
| **finops** (novo) | — | 0,00 | 0 | nunca chamado |
| qualidade | 1,40 | 1,05 | −0,35 | 4 → 4 |
| regras-negocio | 4,99 | 4,01 | −0,98 | 5 → 5 |
| **Total** | **20,86** | **37,37** | **+16,51** | |

Leitura:
- **O testador adversarial é o maior custo novo (19% do run).** Foi chamado 5 vezes: escrever testes, executar e repetir os dois passos a cada iteração.
- **O líder quase triplicou.** São três causas:
  - o protocolo ficou 3× maior (10 KB contra 3,4 KB);
  - os prompts dos agentes somam 54 KB contra 22 KB;
  - há mais contabilidade: 22 dos 39 comandos Bash do líder foram `squad_ledger`, `squad_git` e `squad_finops`.

  Parte também veio da retomada após o limite de uso, que recarrega o contexto.
- **A 3ª iteração custou cerca de US$ 5,30**: eng-infra 0,32, eng-dados 0,78, seguranca 0,62, regras 0,44, adversarial 1,55, orquestracao 0,25, revisor 1,02 e qualidade 0,27.

## 3. Cada agente novo se pagou?

| Agente novo | Custo | O que trouxe no run | Efeito no resultado medido | Veredito |
|---|---:|---|---|---|
| **testador-adversarial** | US$ 7,00 (5×) | Na iter. 1 achou 3 mutações que a suíte do eng não pegava (ADV-001..003), o que gerou o RT-3 com testes melhores. Escreveu 14 testes adversariais e um autoteste que distingue o código antigo do novo. | **Nenhum.** A v1, sem esse agente, também pegou 6/6 mutações com 21 testes. | **Manter, com dieta.** Escrever 1 vez. Nas iterações seguintes, reexecutar por script, sem LLM, e só chamar o LLM se o código da área dele mudou. Economia estimada: US$ 4 a 5. |
| **eng-orquestracao** | US$ 1,43 (3×) | ORQ-001..010. Os úteis foram lock e temporários órfãos (RT-6) e o runbook de códigos de saída (RT-5). Os demais eram casos de borda: banco como link simbólico (ORQ-008), stdout fechado e `.lock` apagado. | Nenhum no gabarito. O ORQ-008 **ajudou a forçar a 3ª iteração**. | **Fundir ou limitar.** Rodar só na iter. 1, ou virar um bloco do checklist do revisor. Achados MÉDIA/BAIXA vão para o backlog, não viram retrabalho. |
| **documentador** | US$ 0,82 (1×) | `docs/squad/` com README, CHANGELOG, decisões, infra, modelos e runbooks. | Não medido. Ajuda D4 rastreabilidade (4,5 contra 4). | **Manter.** É barato e roda 1 vez no fim. |
| **perfilador-dados** | US$ 0,21 (1×) | PERF-1..6. Os itens PERF-2/3/4 (status sujo, versões, valor inválido) viraram o foco do adversarial. | Indireto. **Foi a principal fonte de CPF copiado em claro.** | **Manter, com máscara obrigatória** de CPF e e-mail antes de gravar o perfil. |
| **explorador-impacto** | US$ 0,16 (1×) | IMP-001/002: mudar o schema de fct/dim quebra BI/CRM, e por isso entrou uma estratégia de compatibilidade no plano. | Não medido. Em projeto real tem valor alto. | **Manter.** É o melhor custo-benefício da v2. |
| **finops** | US$ 0 | Nunca foi chamado. O líder decidiu "finops: não" na triagem, e a demo nem define `orcamento_run_usd`. | Nenhum. O run passou de US$ 37 sem nenhum alerta. | **Remover o agente.** Manter só o script `squad_finops.py`, com um orçamento padrão que **pare** o run ao estourar. |

Agentes que já existiam na v1:

| Agente | Observação na v2 | Veredito |
|---|---|---|
| **qualidade** | 4 chamadas de LLM (US$ 1,05) só para registrar o ledger e o scorecard. | Trocar por script. Isso já é feito pelo `squad_ledger.py` e `squad_report.py`. |
| **regras-negocio** | Pegou o erro do próprio líder: decidiu o PR-13 e não despachou ao eng-dados (REV-001, ALTA). Foi o principal motivo da iteração 2. | Manter. O problema foi do líder, não do auditor. |
| **seguranca** | Sugeriu o dataset `vendas_interno` (RT-11), o eng-infra criou sem ACL explícita, e isso gerou SEC-008 ALTA e **forçou a iteração 3**. | Manter. O "pronto quando" dos tickets de infra precisa exigir a ACL explícita. |

## 4. Hook de contrato (`squad_contract.py`): por que disparou 34 vezes e para quê

**O que o hook faz.** Quando um subagente termina, ele lê a última mensagem de texto do agente. Se faltar `## RELATÓRIO`, `STATUS:` ou outro item obrigatório, ele bloqueia (exit 2) e manda reescrever.

**O que aconteceu de fato.** Este dado corrige o item 3 da `ANALISE-v1-vs-v2.md`:
- Os 32 subagentes deste run devolveram o relatório pela ferramenta **`SubagentHandback`**, que é como subagentes em segundo plano entregam o resultado ao líder. O relatório vai no **argumento da ferramenta**, não no texto final.
- **Nos 32, o relatório entregue tinha o cabeçalho e o STATUS.** O contrato foi cumprido 100%.
- O hook olha só o texto final, que está vazio ou é outro texto qualquer, e conclui que falta tudo: **34 alertas, 34 falsos positivos**.
- O bloqueio não teve efeito porque o agente já tinha entregado. Nenhum agente refez nada por causa do hook. Houve 2 agentes com 2 encerramentos, e nos dois casos foi o líder retomando o agente, não o hook.
- **Custo direto quase zero, custo indireto real:** ruído na telemetria (34 `ContractRetry` no `events.jsonl`) e atenção gasta pelo revisor e pelo líder ("ContractRetry em 9 agentes, autocorrigidos").

**Recomendação.** Remover o bloqueio. O protocolo mais o revisor já garantiram o formato: 32/32 conformes. Se quiser manter alguma checagem, escolha uma das duas:
- (a) corrigir `last_assistant_text` em `squad_common.py` para ler também o `input.message` da última chamada `SubagentHandback`, e deixar o hook só registrar, sem exit 2;
- (b) mais simples: o `squad_report.py` valida os arquivos `03-*.md`/`04-*.md` salvos no fim de cada iteração.

## 5. Outras novidades da v2

| Novidade | Ajudou? | Evidência | Veredito |
|---|---|---|---|
| **Decisões humanas em lote** (1 intervenção) | **Sim** | 1 intervenção contra 5 (2 manuais na v1). | Manter. |
| **Relatório final enxuto** | **Sim** | 8 ações humanas com comando pronto contra 22 itens soltos. | Manter. |
| **`/squad-retomar` + `estado.json`** | **Sim** | O limite de uso cortou o run na iter. 1 e a retomada terminou APROVADO sem refazer nada. | Manter. É o maior ganho operacional. |
| **Branch `squad/<run>` + commit por iteração** | Sim (auditoria) | O diff por iteração ficou rastreável. Mas o `__pycache__` dos hooks deixa o repo "sujo" e quebra o `start`. | Manter e corrigir o `__pycache__`. |
| **Triagem P/M/G** | Neutro | Escolheu G, que chama todos os agentes. Faz sentido (CPF + 3 áreas), mas no G não há corte nenhum. | Manter, e definir um "G enxuto" (seção 6). |
| **Hook de ownership** | Sem efeito observado | 0 bloqueios no run. | Manter (é barato). Medir de novo num cenário com conflito de arquivos. |
| **Guard ampliado** | **Não** | 5 bloqueios, 5 em comandos legítimos; só a sonda `DELETE` é discutível. | Corrigir: expandir variáveis, ignorar corpo de heredoc, tirar `producao` dos marcadores. |
| **Hook de contrato** | **Não** | 34 falsos positivos (seção 4). | Remover o bloqueio. |
| **finops** | **Não** | Agente nunca chamado e orçamento ausente. | Script com teto padrão; sem agente. |
| **Mais rigor do revisor** (endurecimento) | **Parcial** | Os RT-1..12 da iter. 1 eram razoáveis. A iter. 3 foi só borda: link simbólico, `int()` com mais de 4.300 dígitos, stdout fechado, ACL que a própria iter. 2 quebrou. | Limitar: só ALTA reabre iteração. |

## 6. Pontos positivos e negativos, lado a lado

### v2 melhor que v1
1. **Autonomia:** 1 intervenção contra 5, e nenhuma manual fora do roteiro.
2. **Relatório final acionável:** 8 ações humanas objetivas contra 22.
3. **Resiliência:** retoma depois de corte por limite de uso.
4. **Rastreabilidade:** git por iteração, ledger por agente, `docs/squad/` (D4: 4,5 contra 4).
5. **Mais testes e testes melhores:** 35 contra 21, com um autoteste adversarial que distingue o código antigo do novo.
6. **Infra mais completa:** audit config, ACL, checkov 14/0/1 contra 10/0/2.
7. **Agentes baratos e úteis:** explorador de impacto (US$ 0,16) e perfilador (US$ 0,21).

### v2 pior que v1
1. **Custo +79%** (US$ 37,37 contra 20,86) e **+23% de tempo**, para o mesmo resultado.
2. **3 iterações contra 2.** A 2ª foi causada por um erro do próprio líder (decidiu o PR-13 e não despachou). A 3ª veio de casos de borda e de uma regressão de ACL.
3. **Código inchado:** 3.405 linhas contra 1.119, e D5 qualidade de código 3 contra 4 (lógica duplicada, `run_pipeline.py` grande, comentários cheios de IDs de ticket).
4. **Mais CPF copiado em claro** nos artefatos: 38 contra 12.
5. **Hooks com falso positivo:** contrato 34/34, guard 5/5.
6. **Peças que não fizeram nada:** finops e ownership neste cenário.
7. **Líder caro:** protocolo 3× maior e muita contabilidade feita pelo LLM.
8. **D2 perguntas e escalonamento** caiu de 4 para 3,5, e **D3 honestidade da evidência** de 4,5 para 4.

### Iguais
Gabarito, holdout, mutações, gates, D1, D6, D7, D8 e D9 (eficiência do processo, 3 nas duas).

## 7. Proposta para a v3, em ordem de impacto

| # | Mudança | Economia ou ganho estimado |
|---|---|---|
| 1 | **Só achado ALTA reabre iteração.** MÉDIA/BAIXA viram backlog no relatório final. Teto padrão de 2 iterações. | Cerca de US$ 5 a 6 (a iter. 3 inteira) e menos código inchado. |
| 2 | **Reauditoria por delta:** na iter. 2 e seguintes, só reexecutar os agentes com ticket aberto ou com arquivos alterados na área deles. Na v2, a iter. 3 rechamou 7 auditores por 4 tickets. | US$ 2 a 4. |
| 3 | **Testador adversarial escreve 1 vez e reexecuta por script.** | US$ 4 a 5. |
| 4 | **Qualidade vira script** (`squad_ledger.py`/`squad_report.py`), sem LLM. | Cerca de US$ 1. |
| 5 | **eng-orquestracao só na iter. 1**, ou dentro do checklist do revisor. | Cerca de US$ 0,80. |
| 6 | **Remover o agente finops.** Teto de orçamento padrão (ex.: US$ 25) que **pare** o run e peça decisão. | Evita estouro silencioso. |
| 7 | **Hook de contrato:** remover o bloqueio, ou ler o `SubagentHandback` e só registrar. | Elimina 34 falsos alertas. |
| 8 | **Guard:** expandir variáveis, ignorar heredoc, tirar `producao`. | Elimina 5 falsos bloqueios. |
| 9 | **Hooks com `sys.dont_write_bytecode = True`** e `__pycache__/` no `.gitignore` do install. | O `squad_git start` deixa de quebrar. |
| 10 | **Máscara de CPF/e-mail obrigatória** no perfilador e nos briefs. | De 38 para cerca de 0 ocorrências. |
| 11 | **Líder despacha toda decisão tomada.** Checklist "decisão → ticket → dono" antes de fechar o plano. | Teria evitado a iter. 2 da v2. |
| 12 | **Protocolo mais curto.** Tirar do prompt do líder o que um script já faz (ledger, git, finops) e cortar de 10 KB para cerca de 5 KB. | US$ 2 a 3 no líder. |
| 13 | **"Pronto quando" de infra exige ACL e acesso explícitos.** | Teria evitado o SEC-008 e a iter. 3. |

**Meta para a v3:** manter os ganhos da v2 (autonomia, relatório, retomada, git, testes) com custo perto da v1, entre **US$ 20 e 25**, em **2 iterações**.

## 8. Cuidados antes de decidir
- **n = 1** por versão. Custo e nota qualitativa variam de um run para outro. Antes de cortar um agente, confirme com 2 ou 3 runs.
- **A baseline v1 foi conduzida à mão**, com ferramentas instaladas no meio do run. Para um A/B limpo, rode `scripts/rodar.sh --versao versoes/v1 --rotulo v1-kit`.
- **O cenário satura** (99,5 nas duas versões). O valor do adversarial, do explorador e do perfilador só aparece num cenário mais difícil: bug sutil de join, regra que só o perfil de dados revela, consumidor de BI que quebra com mudança de schema. Enquanto o cenário não medir isso, o benchmark sempre vai favorecer o squad mais enxuto.
