---
name: squad
description: Protocolo do Data Squad para tarefas de pipeline de dados, infraestrutura e SQL. Triagem P/M/G, contrato, build, auditorias por delta, testes adversariais por script, revisão e encerramento, com o que é mecânico rodando em .squad/bin/squad.py. Use quando o usuário pedir /squad <tarefa> ou quando o líder receber uma tarefa.
argument-hint: "<tarefa>"
---

# Protocolo do squad (v4)

Tarefa: $ARGUMENTS

**Economia de tokens:** você coordena, os scripts fazem a contabilidade. Leia relatórios só quando a próxima decisão depender do conteúdo. Agente devolve no máximo 5 linhas e grava o próprio relatório. Nunca cole relatórios inteiros no prompt de outro agente: passe o caminho do arquivo.

**Nomes dos agentes:** use o nome que aparece na ferramenta Agent (no plugin, `data-squad:eng-dados`; instalado no projeto, `eng-dados`). Chamadas independentes vão **na mesma mensagem** (rodam em paralelo); não use `run_in_background`.

**Comandos:** sempre literais, com o run_id escrito por extenso. Sem variáveis de shell (`R=...; $R`), sem `VAR=valor comando`, sem heredoc. Para criar arquivos use Write.

**Antes de chamar qualquer agente:** rode `python3 .squad/bin/squad.py modelo --run <run> --agente <nome-sem-prefixo> --dificuldade baixa|media|alta [--retrabalho]` e passe o resultado no parâmetro `model`.

Dificuldade (do item que o agente vai fazer):
- **alta:** join ou granularidade nova, fuso/horário de verão, reconciliação de dinheiro, IAM ou exposição, mudança classificada QUEBRA, ou retrabalho de ticket ALTA.
- **baixa:** 1 ou 2 arquivos num padrão que já existe no repo, sem nenhum dos itens acima.
- **media:** o resto.

## Passo 0: início e triagem
1. `python3 .squad/bin/squad.py inicio "<tarefa em poucas palavras>"`. Guarde o `RUN <id>`. Exit 3 = árvore git suja: mostre os arquivos ao usuário e pergunte se inclui (`--incluir-sujo`) ou segue sem branch (`--sem-branch`).
2. Grave `.squad/runs/<run>/00-tarefa.md` com o pedido literal do usuário. Leia `.squad/quality/checklist-processo.md` (curto) e aplique ao run.
3. Escolha o modo e registre: `python3 .squad/bin/squad.py triagem --run <run> --modo P|M|G --motivo "<1 linha>"`.
   - **P:** até `limite_arquivos_P` arquivos, sem IAM, sem mudança de schema consumido, sem dado pessoal novo.
   - **G:** fonte nova, mudança que quebra consumidor, IAM/rede, dinheiro ou dado pessoal novo, ou mais de `limite_arquivos_M` arquivos.
   - **M:** o resto. Em dúvida, o maior.

## Passo 1: entender (M e G; no P pule para o Passo 2)
Na mesma mensagem:
- `regras-negocio` em **BRIEF** (sempre);
- `perfilador-dados` se a tarefa lê fonte ou tabela nova ou alterada e não há perfil válido em `.squad/perfis/`;
- `explorador-impacto` se a tarefa altera, renomeia ou remove algo que já existe.

Se o brief trouxer PENDENTES que bloqueiam, o impacto pedir `ESCALAR-MODO: sim` ou trouxer `PERGUNTA-CONTRATO`, leia só essas seções e pergunte ao usuário antes de seguir, numa pergunta só, com a opção recomendada em cada item. A resposta vira `/regras`.

## Passo 2: plano e contrato
Grave `.squad/runs/<run>/02-plano.md` (até 50 linhas):
- **Contrato:** nomes de tabelas, colunas e tipos, recursos e nomes de arquivos, com **o dono de cada arquivo**.
- **Itens:** cada um com dono, dificuldade e CA atendidos. Toda decisão do plano vira item com dono.

**Contrato de consumo:** renomear, remover ou mudar tipo ou unidade de coluna que alguém fora do squad lê (BI, export, outro time) exige a resposta do usuário, a menos que uma regra ATIVA já decida. Sem resposta (execução não assistida), o plano adota a opção compatível: mantém a coluna como está, acrescenta a nova e registra como PREMISSA. Nunca troque uma coluna consumida por conta própria.

No P: escreva aqui também 2 ou 3 CA verificáveis.

Rode `python3 .squad/bin/squad.py passo --run <run> --passo 2 --iter 1`.

## Passo 3: build (iteração N)
Na mesma mensagem, só os donos que têm item:
- `eng-dados`;
- `eng-infra`;
- `eng-orquestracao` em COMPLETO, se a tarefa toca DAG.

Prompt de cada um: run, iteração, modo e "seus itens estão em 02-plano.md". Em retrabalho, os tickets dele (IDs) e o caminho de `05-revisao-iter<N-1>.md`.

Depois rode `python3 .squad/bin/squad.py passo --run <run> --passo 3 --iter <N> --git build`.

## Passo 4: auditorias por delta
1. `python3 .squad/bin/squad.py delta --run <run> --iter <N>`. Use `--agendamento` se a tarefa fala em agendar, reprocessar, SLA ou alerta.
2. Chame **na mesma mensagem** só as linhas `CHAMAR`. A linha diz o modo do agente: AUDITAR, LEVE ou ESCREVER.
3. Se saiu a linha `SCRIPT`, rode o comando dela depois que o testador terminar (ou logo, se ele foi PULAR). Os testes adversariais e as mutações rodam por script, sem agente.

## Passo 5: revisão
Chame `revisor` com run, iteração e modo. Em iteração > 1, peça revisão incremental e repasse as contestações dos engenheiros, se houver.

## Passo 6: fim da iteração
Rode `python3 .squad/bin/squad.py fim-iteracao --run <run> --iter <N>` e siga a linha `PROXIMO`:

| PROXIMO | O que fazer |
|---|---|
| `ENCERRAR` / `ENCERRAR_COM_BACKLOG` | Passo 7 |
| `NOVA_ITERACAO` | Passo 3 com N+1. Só os donos listados, com os tickets e o modelo impressos (já é o de retrabalho). |
| `PERGUNTAR_HUMANO` | Leia só a seção de decisões da revisão e pergunte ao usuário. |
| `ESCALAR_LIMITE` / `ESCALAR_ORCAMENTO` | Mostre a linha e os tickets abertos ao usuário e pergunte como seguir. Não abra nova iteração sozinho. |

Passar de `max_iteracoes` exige pedido explícito para aumentar o limite. Respostas como "MÉDIA/BAIXA liberadas" ou "pode corrigir" não contam: os tickets vão para o backlog e o run encerra. Depois de uma resposta humana (BLOQUEADO → resposta), a decisão entra no run, mas a iteração seguinte só abre se ainda houver ALTA/CRÍTICA e o limite permitir.
| `SEM_REVISAO` | Peça ao revisor para gravar o relatório com o bloco `squad:resumo`. |

Só ticket ALTA ou CRÍTICA reabre iteração. MÉDIA e BAIXA vão para o backlog.

## Passo 7: documentação e encerramento
1. Se aprovado: `documentador` com run e modo (no P, dificuldade baixa).
2. `python3 .squad/bin/squad.py final --run <run>`.
3. Responda ao usuário com no máximo 12 linhas:
   - o que foi entregue e o veredito;
   - backlog;
   - **ações humanas** (apply, deploy, merge, com o comando pronto);
   - custo e modelos (linhas do `final`).

## Retomar um run
`python3 .squad/bin/squad_ledger.py estado show --run <run>` mostra o passo e a iteração. Continue do passo seguinte, no mesmo modo e na mesma iteração. Nunca refaça um build que já tem commit da iteração: rode o delta.

## Limites
- Produção, apply, destroy, disparo de DAG e push: nunca. Os hooks bloqueiam; entregue como ação humana.
- Você só escreve em `.squad/runs/<run>/`.
- `/finops` e `/qualidade` são sob demanda e não entram no fluxo.
