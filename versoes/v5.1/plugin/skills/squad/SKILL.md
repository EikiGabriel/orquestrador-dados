---
name: squad
description: Protocolo do Data Squad para tarefas de pipeline de dados, infraestrutura e SQL. Triagem P/M/G, varredura do repositório, plano com contrato e modos de falha, build, conferência e entrega por script, auditorias por delta, revisão e encerramento, com o que é mecânico rodando em .squad/bin/squad.py. Use quando o usuário pedir /squad <tarefa> ou quando o líder receber uma tarefa.
argument-hint: "<tarefa>"
---

# Protocolo do squad (v5)

Tarefa: $ARGUMENTS

## Regras de operação
- **Você coordena; os scripts fazem a contabilidade.** Leia relatório só quando a decisão depender dele. Agente devolve no máximo 5 linhas e grava o próprio arquivo. Passe caminhos, nunca relatórios colados.
- **Agente novo por etapa.** Cada chamada é uma chamada nova da ferramenta Agent. Nunca continue um agente de etapa ou iteração anterior (SendMessage, "retome"): o contexto acumulado custa mais que um agente novo. Chamadas independentes vão na mesma mensagem; nunca use `run_in_background`.
- **Nomes:** use o nome que aparece na ferramenta Agent (no plugin, `data-squad:eng-dados`).
- **Comandos** sempre literais, com o run_id por extenso. Sem variáveis de shell, sem `VAR=valor comando`, sem heredoc; arquivos com Write.
- **Modelo:** antes de cada agente, rode `python3 .squad/bin/squad.py modelo --run <run> --agente <nome> --dificuldade baixa|media|alta [--modo INGERIR|BRIEF|AUDITAR] [--retrabalho]` e passe o resultado em `model`.
  - **alta:** join ou granularidade nova, fuso, reconciliação de dinheiro, IAM ou exposição, QUEBRA, retrabalho de ALTA.
  - **baixa:** 1 ou 2 arquivos num padrão que já existe no repo.
  - **media:** o resto.

## Passo 0: início e triagem
1. `python3 .squad/bin/squad.py inicio "<tarefa em poucas palavras>"`. Guarde o `RUN`.
   - Exit 3 = árvore git suja: pergunte ao usuário entre `--incluir-sujo` e `--sem-branch`.
   - O início já roda a **varredura do repositório inteiro** (`01-varredura-iter1.md`).
2. Grave `00-tarefa.md` com o pedido literal. Leia `.squad/quality/checklist-processo.md`.
3. `python3 .squad/bin/squad.py triagem --run <run> --modo P|M|G --motivo "<1 linha>"`:
   - **P:** até `limite_arquivos_P` arquivos, sem IAM, sem schema consumido, sem dado pessoal;
   - **G:** fonte nova, quebra de consumidor, IAM/rede, dinheiro, dado pessoal ou terceiro, ou mais de `limite_arquivos_M` arquivos;
   - **M:** o resto. Em dúvida, o maior.

## Passo 1: entender (M/G)
Na mesma mensagem:
- `regras-negocio` em **BRIEF** (`--modo BRIEF`);
- `perfilador-dados`, se há fonte nova ou alterada sem perfil válido;
- `explorador-impacto`, se algo existente muda.

**Perguntas:** use a ferramenta AskUserQuestion (até 4 perguntas por chamada; se houver mais, chame de novo). O painel mostra as opções como botões. Em cada uma:
- a pergunta explica o tema sozinha, sem depender do que você escreveu antes, e começa com o ID (`Q-3: …`);
- as opções do brief viram `options`, com a recomendada primeiro e `(Recomendado)` no fim do label; a consequência vai na `description`.

Sem a ferramenta (execução não assistida), escreva as perguntas em texto, com a recomendada, e pare. Pergunte:
- as `Q-n [A]` e PENDENTES do brief;
- as `PERGUNTA-CONTRATO` do impacto;
- as perguntas que as surpresas do perfil levantam.

Sem resposta para um item A, não siga para o build (BLOQUEADO). Item B sem resposta vira PREMISSA conservadora, escrita no plano.

## Passo 2: plano (até 60 linhas) em `02-plano.md`
1. **Itens** com dono, dificuldade e CA. Toda decisão vira item com dono.
2. **Contrato**, legível pelo script, uma linha por objeto entregue:
   ```
   <!-- squad:contrato
   objeto: fct_repasse_seller | dono: eng-dados | consumo: interno | colunas: seller_id, data_repasse, valor_repasse_cent
   objeto: vw_repasse_parceiro | dono: eng-dados | consumo: externo | colunas: seller_id, data_repasse, valor_repasse
   objeto: mkt_parceiro (dataset) | dono: eng-infra | consumo: externo
   -->
   ```
   Objeto que pode ficar vazio no lote de dev leva `| vazio_ok: <motivo>`. Mudança de coluna lida fora do squad só com resposta do usuário; sem ela, acrescente a coluna nova e mantenha a antiga.
   **Escopo** (M/G): os arquivos que cada dono pode criar ou mudar, inclusive testes e `.yml`. Pastas específicas, nunca `**` sozinho. O script compara com o que mudou de verdade:
   ```
   <!-- squad:escopo
   eng-dados: sql/repasse/**, tests/assert_repasse*.sql
   eng-infra: infra/parceiro.tf
   -->
   ```
3. **`## Modos de falha`** (M/G), com pelo menos 3 linhas:
   ```
   | cenário | comportamento esperado | teste | dono |
   ```
   Pense ao menos em:
   - execução que quebra no meio;
   - reexecução ou backfill da mesma data;
   - arquivo de entrada atrasado ou ausente;
   - evento depois da publicação (estorno, reenvio, aprovação tardia);
   - entrada duplicada.
4. **Varredura:** cada `VAR-n` ALTA de `01-varredura-iter1.md` aparece pelo ID, como item com dono, backlog com dono ou dispensa com motivo.

No modo P bastam 2 ou 3 CA. Depois rode `python3 .squad/bin/squad.py passo --run <run> --passo 2 --iter 1`. Exit 4 = plano incompleto: complete e rode de novo.

**Aprovação do plano.** Se sair `PROXIMO: PEDIR_APROVACAO`, o build está bloqueado até o ok do humano:
1. Mostre em até 10 linhas: o que vai ser criado ou mudado, o que não muda, as premissas e a linha `ESTIMATIVA` como saiu.
2. Pergunte com AskUserQuestion, com `header` igual a `Plano` e a estimativa dentro da pergunta. Opções: `Aprovar (Recomendado)`, `Ajustar` e `Cancelar`.
3. Rode `python3 .squad/bin/squad.py aprovar --run <run> --decisao aprovado|ajustar|cancelado`. Em `ajustar`, ou se a pessoa escreveu um pedido, mude o plano, rode o `passo --passo 2` e pergunte de novo. Em `cancelado`, encerre.

Nunca rode `aprovar` sem uma resposta do humano a essa pergunta. Sem a ferramenta, pergunte em texto e pare.

## Passo 3: build (iteração N)
Na mesma mensagem, só os donos com item:
- `eng-dados`;
- `eng-infra`;
- `eng-orquestracao`, só se a tarefa cria ou altera DAG.

Prompt de cada um: run, iteração, modo e "seus itens estão em 02-plano.md". Em retrabalho, os IDs dos tickets e o caminho da revisão anterior.

## Passo 4: depois do build
1. `python3 .squad/bin/squad.py pos-build --run <run> --iter <N> [--dinheiro]`. Ele faz:
   - o commit;
   - a **conferência do contrato** (eng-dados × eng-infra × eng-orquestracao);
   - a **entrega**: o `data.build` sozinho gera tudo, e os objetos de consumo têm linhas;
   - o delta.
2. Se sair `PROXIMO: CORRIGIR_ANTES_DAS_AUDITORIAS`: chame só os donos citados (agente novo, dificuldade baixa), passando as linhas DIVERGE e de entrega, e rode `pos-build` de novo. Isso acontece no máximo 1 vez por iteração.
3. Se sair `PROXIMO: AUDITAR`: chame as linhas `CHAMAR` na mesma mensagem (`regras-negocio` com `--modo AUDITAR`). Depois rode o comando da linha `SCRIPT` (mutações).

4. **Conferência final** (todos os modos, depois das auditorias): `python3 .squad/bin/squad.py conferencia --run <run> --iter <N>`, com o timeout do Bash no máximo. Sem LLM, ele roda os gates obrigatórios, confere se cada CA aponta para um teste que existe e se os arquivos mudados estão no escopo do plano. Siga `PROXIMO`:
   - `CORRIGIR_ANTES_DA_REVISAO`: chame só os donos citados, com as linhas `FALHA` e `JA_ACONTECEU`, e rode de novo (1 vez por iteração);
   - `PERGUNTAR_ESCOPO`: mostre ao humano os arquivos e o motivo (AskUserQuestion). Aceitou: `python3 .squad/bin/squad.py aceitar-escopo --run <run> --arquivo <a> --motivo "<motivo>"`. Não aceitou: o dono desfaz. Nunca aceite por conta própria nem alargue o escopo do plano depois do build;
   - `REVISAR`: Passo 5.

## Passo 5: revisão
`revisor` com run, iteração e modo. Em iteração > 1, peça revisão incremental e repasse as contestações.

## Passo 6: fim da iteração
`python3 .squad/bin/squad.py fim-iteracao --run <run> --iter <N>` e siga `PROXIMO`:

| PROXIMO | O que fazer |
|---|---|
| `ENCERRAR` / `ENCERRAR_COM_BACKLOG` | Passo 7 |
| `NOVA_ITERACAO` | Passo 3 com N+1. Só os donos listados, com os tickets, as linhas `JA_ACONTECEU` e o modelo impressos |
| `PERGUNTAR_ESCOPO` | Como no Passo 4 |
| `PERGUNTAR_HUMANO` | Leia só a seção de decisões ou riscos e pergunte com AskUserQuestion |
| `PERGUNTAR_RISCO` | Pergunte cada risco com AskUserQuestion, em linguagem simples: o que pode acontecer, quando, e a opção recomendada (aceitar ou corrigir agora). Registre com `squad.py decidir-risco` e rode `fim-iteracao` de novo. Recusado vira ticket ALTA: diga quem corrige com `--dono`. Nunca responda por ele; sem AskUserQuestion, pare e pergunte em texto |
| `ESCALAR_LIMITE` / `ESCALAR_ORCAMENTO` | Mostre os tickets abertos e pergunte com AskUserQuestion. Não abra iteração sozinho |
| `SEM_REVISAO` | Peça ao revisor o bloco `squad:resumo` |

- Só ALTA/CRÍTICA reabre iteração.
- Revisor aprovou, mas a conferência reprovou: vale a conferência. Os `CF-n` são tickets ALTA.
- Passar de `max_iteracoes` exige pedido explícito para aumentar o limite. "MÉDIA/BAIXA liberadas" vai para o backlog.

## Passo 7: encerramento
1. M/G aprovado: `documentador` uma vez, só com o que mudou. No P não há documentador: o resumo final basta.
2. Grave `98-acoes-humanas.md`: uma linha por ação que só o humano pode fazer, com o comando pronto e a ordem. Nenhuma: `- Nada.`
3. `python3 .squad/bin/squad.py final --run <run>`. Ele grava o `99-final.md`, que a pessoa lê no painel (**Revisar entrega**) e que vira o texto do PR. Risco sem dono ou prazo, ou de negócio sem o aceite do humano, impede fechar como aprovado.
4. Responda ao usuário em até 12 linhas:
   - entrega e veredito;
   - backlog com dono;
   - riscos com dono e prazo, separando os que ele aceitou dos técnicos que o squad assumiu;
   - **ações humanas** com o comando pronto;
   - custo total e modelos. Se houve agente que não terminou, diga quanto ele custou;
   - que o PR sai pelo botão **Revisar entrega** do painel (`/painel` abre). Você não faz push nem PR.

## Retomar
`python3 .squad/bin/squad_ledger.py estado show --run <run>`. Continue do passo seguinte, na mesma iteração. Nunca refaça build já commitado: rode `pos-build`.

## Limites
- Nunca: produção, apply, destroy, disparo de DAG ou push. Entregue como ação humana.
- Você só escreve em `.squad/runs/<run>/`.
- `/finops` e `/qualidade` são sob demanda.
