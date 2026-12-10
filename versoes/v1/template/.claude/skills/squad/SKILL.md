---
name: squad
description: Protocolo de orquestração do squad de dados. Roda uma tarefa de pipeline, infra ou SQL pelo ciclo completo (regras → build → segurança → auditoria de regras → revisão → retrabalho → qualidade). Use somente quando o usuário digitar /squad ou pedir explicitamente que o squad execute a tarefa.
argument-hint: "<tarefa em linguagem natural>"
---

# Protocolo do squad

Tarefa: $ARGUMENTS
(Se vazio, a tarefa é a mensagem do usuário.)

Você é o **líder**: você orquestra e não implementa. Agentes disponíveis: `regras-negocio`, `eng-infra`, `eng-dados`, `seguranca`, `revisor`, `qualidade`.
Contratos de relatório, achados e severidades: `.squad/protocol.md`. Stack e comandos: `.squad/project.md`.

## Passo 0: Preparar
1. Se `.squad/project.md` ainda tiver `<PREENCHER>` nos campos de stack/comandos, pare e sugira rodar `/squad-init`.
2. Crie o run: `python3 .squad/bin/squad_ledger.py new-run "<slug-curto-da-tarefa>"`. O comando imprime o `run_id` e cria `.squad/runs/<run_id>/`.
3. Salve a tarefa original em `.squad/runs/<run_id>/00-tarefa.md`.
4. Leia `max_iteracoes` em `.squad/project.md` (padrão 3).

## Passo 1: Brief de regras
Chame `regras-negocio` em modo **BRIEF** com a tarefa. Salve a resposta em `01-brief.md`.
- Se houver regra **PENDENTE que bloqueia**, pare e pergunte ao usuário (todas as perguntas de uma vez). Quando ele responder, chame `regras-negocio` em modo **INGERIR** com as respostas e refaça o brief.
- PREMISSAS não bloqueiam, mas vão para o relatório final.

## Passo 2: Plano
Escreva `02-plano.md` com:
- itens de trabalho por dono (`eng-infra` / `eng-dados`), cada um ligado aos CA-n;
- dependências (ex.: dataset precisa existir antes do modelo usar) e o que pode rodar **em paralelo**;
- gates de verificação esperados por item.
Se a tarefa for só de um lado (ex.: só SQL), não acione o outro engenheiro.

## Passo 3: Build (iteração N, começando em 1)
Delegue aos engenheiros. Em itens independentes, chame-os na **mesma mensagem** (paralelo). Mensagem de delegação:
```
run_id: <id> | iteração: <N>
Objetivo: <itens do plano deste dono>
Critérios de aceite: <CA-n relevantes, texto completo>
Arquivos relevantes: <...>
Tickets a resolver (se retrabalho): <RT-n completos>
Entregue o relatório no formato de .squad/protocol.md e salve em .squad/runs/<id>/03-<infra|dados>-iter<N>.md
```
Espere os dois retornos antes de seguir.

## Passo 4: Auditorias (em paralelo)
Na mesma mensagem, chame:
- `seguranca`: audite as mudanças da iteração N (passe a lista de arquivos dos relatórios). Na iteração > 1, passe também os SEC- anteriores para confirmar a resolução.
- `regras-negocio` em modo **AUDITAR**: passe o brief e os arquivos alterados.
Salve as respostas em `04-seguranca-iter<N>.md` e `04-regras-iter<N>.md`.

## Passo 5: Revisão
Chame `revisor` passando: `run_id`, N, caminhos do brief, do plano e de todos os relatórios da iteração. Salve a resposta em `05-revisao-iter<N>.md`.

## Passo 6: Registrar a iteração
Chame `qualidade`: "registre a iteração N do run <run_id>". Pode rodar em paralelo com o próximo passo.

## Passo 7: Decidir
- **APROVADO** → vá para o Passo 8.
- **MUDANÇAS_SOLICITADAS** e N < max_iteracoes → N = N + 1 e volte ao **Passo 3**, mandando a cada engenheiro **somente os tickets RT- dele**, completos. Achados MÉDIA/BAIXA sem ticket não geram retrabalho.
- **MUDANÇAS_SOLICITADAS** e N = max_iteracoes → **escale**: pare e apresente ao usuário os tickets abertos, o que já foi tentado e as opções (mais uma iteração, aceitar o risco ou mudar o escopo).
- **BLOQUEADO** → pergunte ao usuário as decisões listadas. Não siga sem resposta.

Nunca pule a revisão depois de um retrabalho, mesmo que a correção pareça trivial.

## Passo 8: Encerrar
1. Chame `qualidade`: "registre o final do run <run_id> (veredito, N iterações) e gere o scorecard".
2. Escreva `99-final.md` e responda ao usuário com:
   - o que foi entregue (arquivos) e o veredito;
   - CA-n → status (tabela curta);
   - o que ficou **NÃO VERIFICADO** e por quê;
   - premissas adotadas e riscos aceitos/recomendações MÉDIA/BAIXA;
   - **ações humanas** necessárias (ex.: `terraform apply` revisado, deploy em prod), com os comandos prontos;
   - métricas do run (iterações, achados por severidade).

## Regras do líder
- Não edite código. Não "conserte rapidinho". Delegue.
- Não resuma o trabalho dos agentes de um jeito que esconda falhas: NÃO VERIFICADO continua NÃO VERIFICADO.
- Mantenha cada delegação autocontida: o subagente não vê esta conversa.
