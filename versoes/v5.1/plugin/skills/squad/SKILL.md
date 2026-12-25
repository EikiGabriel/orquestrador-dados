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

**Perguntas:** junte numa interação só, cada uma com a opção recomendada:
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

## Passo 5: revisão
`revisor` com run, iteração e modo. Em iteração > 1, peça revisão incremental e repasse as contestações.

## Passo 6: fim da iteração
`python3 .squad/bin/squad.py fim-iteracao --run <run> --iter <N>` e siga `PROXIMO`:

| PROXIMO | O que fazer |
|---|---|
| `ENCERRAR` / `ENCERRAR_COM_BACKLOG` | Passo 7 |
| `NOVA_ITERACAO` | Passo 3 com N+1. Só os donos listados, com os tickets e o modelo impressos |
| `PERGUNTAR_HUMANO` | Leia só a seção de decisões ou riscos e pergunte |
| `ESCALAR_LIMITE` / `ESCALAR_ORCAMENTO` | Mostre os tickets abertos e pergunte. Não abra iteração sozinho |
| `SEM_REVISAO` | Peça ao revisor o bloco `squad:resumo` |

- Só ALTA/CRÍTICA reabre iteração.
- Passar de `max_iteracoes` exige pedido explícito para aumentar o limite. "MÉDIA/BAIXA liberadas" vai para o backlog.

## Passo 7: encerramento
1. M/G aprovado: `documentador` uma vez, só com o que mudou. No P não há documentador: o resumo final basta.
2. `python3 .squad/bin/squad.py final --run <run>`. Risco aceito sem dono ou prazo impede fechar como aprovado.
3. Responda ao usuário em até 12 linhas:
   - entrega e veredito;
   - backlog com dono;
   - riscos com dono e prazo;
   - **ações humanas** com o comando pronto;
   - custo e modelos.

## Retomar
`python3 .squad/bin/squad_ledger.py estado show --run <run>`. Continue do passo seguinte, na mesma iteração. Nunca refaça build já commitado: rode `pos-build`.

## Limites
- Nunca: produção, apply, destroy, disparo de DAG ou push. Entregue como ação humana.
- Você só escreve em `.squad/runs/<run>/`.
- `/finops` e `/qualidade` são sob demanda.
