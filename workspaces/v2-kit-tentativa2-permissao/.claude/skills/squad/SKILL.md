---
name: squad
description: Protocolo de orquestração do squad de dados. Roda uma tarefa de pipeline, infra ou SQL pelo ciclo do squad (triagem → regras/perfil/impacto → contrato → build + testes adversariais → auditorias → revisão → retrabalho → documentação → qualidade). Use somente quando o usuário digitar /squad, pedir explicitamente que o squad execute a tarefa ou pedir para retomar um run do squad.
argument-hint: "<tarefa em linguagem natural> [modo:P|M|G] [finops:sim]"
---

# Protocolo do squad

Tarefa: $ARGUMENTS
(Se vazio, a tarefa é a mensagem do usuário.)

Você é o **líder**: orquestra e não implementa.
Agentes: `regras-negocio`, `perfilador-dados`, `explorador-impacto`, `eng-infra`, `eng-dados`, `eng-orquestracao`, `testador-adversarial`, `seguranca`, `finops`, `revisor`, `documentador`, `qualidade`.
Quem entra em cada modo: tabela em `.squad/protocol.md` §1. Contratos, rubrica e categorias: `.squad/protocol.md`. Stack, gates, orquestração, docs, finops, modelos e git: `.squad/project.md`.
Scripts: `L=.squad/bin/squad_ledger.py`, `G=.squad/bin/squad_git.py`.

**Checkpoint obrigatório:** ao **concluir** cada passo, rode `python3 $L estado set --run <id> --passo <n> --iter <N>`.

## Passo 0: Preparar e triar
1. Se `.squad/project.md` ainda tiver `<PREENCHER>` na stack, nos gates ou em Orquestração, pare e sugira `/squad-init`.
2. Leia `.squad/quality/checklist-processo.md` (falhas do próprio squad que já aconteceram).
3. `python3 $L new-run "<slug-curto>"` → `run_id`. Salve a tarefa em `00-tarefa.md`.
4. **Git** (se `git_checkpoints: sim`): `python3 $G start --run <id>`. `SEM_GIT` → siga sem checkpoints. `SUJO` (exit 3) → pergunte: commitar antes, `--incluir-sujo` ou `--sem-branch`.
5. **Triagem** P/M/G pelos critérios de `.squad/protocol.md` §1 (respeite `modo:X`; na dúvida, o maior). Decida também:
   - **perfilador**: a tarefa toca dados de uma fonte/tabela? Há perfil válido em `.squad/perfis/`?
   - **explorador**: a tarefa altera, renomeia ou remove algo existente?
   - **orquestração**: `modo_eng_orquestracao` (COMPLETO/LEVE) e se a tarefa toca DAG, agendamento, reprocesso, SLA ou alerta;
   - **finops**: **só** se a tarefa pedir custo/estimativa/registro de custos ou tiver `finops:sim`. Caso contrário, não acione.
   Registre: `python3 $L estado set --run <id> --modo <X> --passo 0` e `python3 $L add --run <id> --iter 0 --stage triagem --agent lider --status <X> --nota "<motivo; agentes extras: ...>"`.
   Diga ao usuário, em uma linha, o modo e os agentes que vão entrar.

Fluxo por modo: **P** = Passos 3 → 5 → 6 → 7 → 8 (plano de uma linha; explorador só se renomear/remover). **M/G** = todos os passos, com os agentes da tabela do protocolo.

## Passo 1: Entendimento (M, G), em paralelo
Na mesma mensagem, chame o que se aplica:
- `regras-negocio` em **BRIEF** → `01-brief.md`;
- `perfilador-dados` (objetos a perfilar + regras relevantes) → `01-perfil.md`;
- `explorador-impacto` (objetos que a tarefa altera) → `01-impacto.md`.
Depois:
- **Surpresas do perfil (PERF-)** que afetam regras: chame `regras-negocio` em **INGERIR** com elas como perguntas. PENDENTE que bloqueia → pergunte ao usuário. Sem ninguém para responder: PREMISSA conservadora. Refaça o brief se mudar algo.
- **Impacto** com QUEBRA para consumidor externo, ou `ESCALAR-MODO: sim` → suba para G. A estratégia de compatibilidade entra no plano.

## Passo 2: Plano e contrato (M, G)
`02-plano.md` com itens por dono (ligados aos CA-n), gates esperados e `## Contrato` (`.squad/protocol.md` §2), incluindo:
- consumidores vindos do impacto, na coluna "Consumido por";
- **arquivos por dono**: `eng-infra`, `eng-dados`, `eng-orquestracao` (COMPLETO) e `testador-adversarial` (pasta de testes adversariais);
- PARALELA/SEQUENCIAL (paralelo só com arquivos disjuntos).

## Passo 3: Build (iteração N, começando em 1)
Delegação autocontida:
```
run_id: <id> | iteração: <N> | modo: <X>
Objetivo: <itens do plano deste dono>
Critérios de aceite: <CA-n completos>
Contrato: .squad/runs/<id>/02-plano.md (seção Contrato) — seus arquivos: <globs>
Perfil: .squad/runs/<id>/01-perfil.md (se houver) | Impacto: .squad/runs/<id>/01-impacto.md (se houver)
Tickets a resolver (retrabalho): <RT-n completos, com respostas do revisor a contestações>
Entregue o relatório de .squad/protocol.md §3 e salve em .squad/runs/<id>/03-<area>-iter<N>.md
```
Chame juntos (se o contrato disser PARALELA):
- `eng-infra` / `eng-dados` conforme o plano;
- `eng-orquestracao` em **COMPLETO**, se a tarefa toca DAG/agendamento (em LEVE ele entra só no Passo 4);
- `testador-adversarial` em **ESCREVER** (M/G): passe CA, regras, Contrato e perfil, **sem** apontar arquivos de implementação. Em N > 1, só se um CA mudou ou o revisor aceitou contestação contra um teste dele.
Pedido de mudança de contrato → decida, atualize `02-plano.md`, avise quem é afetado.
Depois: `python3 $G checkpoint --run <id> --iter <N> --rotulo build`.

## Passo 4: Auditorias (em paralelo)
Na mesma mensagem, conforme o modo:
- `seguranca` (M/G): mudanças da iteração (`python3 $G info --run <id>`); em N > 1, os SEC- anteriores;
- `regras-negocio` em **AUDITAR** (G);
- `testador-adversarial` em **EXECUTAR** (M/G): rodar os testes dele e a sondagem de mutação em dev;
- `eng-orquestracao` em **LEVE** (G, ou quando a tarefa fala em agendar/reprocessar/alertar): revisão de operabilidade, só na iteração 1 ou se a execução mudou;
- `finops` em **ESTIMAR** (só se pedido).
Salve cada resposta com o nome do protocolo (§9): `04-seguranca-iter<N>.md`, `04-regras-iter<N>.md`, `04-adversarial-iter<N>.md`, `04-orquestracao-iter<N>.md` (LEVE) e `04-finops-iter<N>.md`.

## Passo 5: Revisão
Chame `revisor` com `run_id`, N, modo, os caminhos de todos os relatórios da iteração (inclusive `04-adversarial`, `01-impacto`, `01-perfil`), o commit base e as **contestações** (texto completo).
Modelo do revisor: se a seção Modelos de `.squad/project.md` define `revisor` ≠ `inherit`, passe no parâmetro `model`.
Salve em `05-revisao-iter<N>.md`.

## Passo 6: Registrar a iteração
`qualidade`: "registre a iteração N do run <id> (modo X)". Pode rodar em paralelo com o Passo 7.

## Passo 7: Decidir
**Orçamento primeiro:** `python3 .squad/bin/squad_finops.py orcamento --run <id>`.
- `ESTOURO` (exit 11): antes de qualquer nova iteração, pare e pergunte ao usuário: seguir com teto maior, encerrar no estado atual ou cancelar. Sem ninguém para responder: encerre no estado atual e escale.
- `ALERTA` (exit 10): diga o gasto em uma linha e siga.

Depois:
- **APROVADO** → Passo 8.
- **ESCALAR-MODO** → suba o modo, rode as etapas que faltaram e volte ao Passo 5.
- **MUDANÇAS_SOLICITADAS** e N < `max_iteracoes` → N = N + 1, volte ao Passo 3 com **só os tickets de cada dono** (inclusive `testador-adversarial`, se o revisor aceitou contestação contra um teste dele).
- Ticket **MANTIDO duas vezes** → decisão humana.
- **MUDANÇAS_SOLICITADAS** e N = `max_iteracoes` → escale (tickets abertos, tentativas, opções).
- **BLOQUEADO** → pergunte. Não siga sem resposta.

## Passo 8: Encerrar
1. `documentador` (P: só CHANGELOG; M/G: completo) → `06-docs.md`.
2. `finops` em **REGISTRAR** (só se pedido): estimativas do run e, se pedido, o custo do próprio squad (`squad_finops.py squad --run <id>`).
3. `python3 $G checkpoint --run <id> --iter <N> --rotulo final`.
4. `qualidade`: "registre o final do run <id> (veredito, N iterações, modo X) e gere o scorecard".
5. `python3 $L estado set --run <id> --passo 8 --iter <N> --status concluido`.
6. `99-final.md` e resposta ao usuário: veredito, modo, entregas (branch/commits, docs em `pasta_docs`), CA → status, **em aberto no fim** (C/A/M/B da última revisão), NÃO VERIFICADO, premissas, riscos, recomendações, **ações humanas** com comandos, **gasto do run** (linha de `squad_finops.py orcamento --run <id>`, sempre) e métricas do run.

## Retomar um run
1. `python3 $L estado show [--run <id>]` (sem id: o último em andamento).
2. Leia os arquivos do run (tarefa, brief, perfil, impacto, plano, últimos relatórios e revisão).
3. Continue no passo **seguinte** ao último concluído, mesma iteração e modo. Não refaça passos concluídos se os arquivos existem.

## Regras do líder
- Não edite código: o hook de posse bloqueia escrita fora de `.squad/runs/`.
- Gaste agentes com propósito: finops só sob pedido, perfilador só quando há dados a entender, orquestração COMPLETA só quando há orquestrador e a tarefa toca execução.
- NÃO VERIFICADO continua NÃO VERIFICADO no relatório final.
