# Protocolo do squad (v5): referência para humanos

O líder segue a skill `squad`. Os agentes têm o próprio contrato no prompt. Este arquivo explica as regras do jogo e marca o projeto como "squad ativo" para os hooks.

## 1. Modos
| Modo | Quando | Quem entra |
|---|---|---|
| **P** | até `limite_arquivos_P` arquivos, uma área, sem IAM, schema consumido ou dado pessoal novo | engenheiro → revisor |
| **M** | o resto | brief (+ perfil/impacto se precisar) → plano (contrato + modos de falha) → build → pos-build → segurança → revisor → docs |
| **G** | fonte nova, quebra de consumidor, IAM/rede, dinheiro, dado pessoal ou terceiro, mais de `limite_arquivos_M` | igual ao M, mais a auditoria de regras (que executa as verificações) e, com dinheiro, o testador |

Em todo run, o `inicio` faz a **varredura do repositório inteiro**: SQL montado com texto, `now()` em DAG, segredo em arquivo, IaC pública ou ampla. Cada achado ALTA precisa aparecer no plano, com dono ou com dispensa.

Em dúvida, o modo maior. O usuário força com `modo:P|M|G` na tarefa.

## 2. Quem é chamado em cada iteração (`squad.py delta`)
- **Iteração 1:**
  - segurança sempre (M/G): o diff, mais a confirmação ou dispensa de cada achado da varredura;
  - auditoria de regras no G com dados alterados;
  - testador só no G com dinheiro (`--dinheiro`). Nos outros runs, o eng-dados cobre o checklist adversarial.
- **Iteração 2 em diante:** só quem tem motivo.
  - segurança: ticket SEC aberto ou infra/config no diff;
  - regras: ticket BR-AUD ou dados no diff (G);
  - testador: só se o revisor aceitou contestação contra os testes dele.
- **eng-orquestracao** é engenheiro, não auditor: entra no build só quando a tarefa cria ou altera DAG.
- **Mutações:** rodam por script (`squad.py adversarial`), sem LLM. Sem `mutacoes.json`, o script gera as mutações-padrão a partir do contrato: +1 no valor, linha duplicada, linha removida. Mutação barrada por constraint conta como detectada.

## 2b. Depois do build (`squad.py pos-build`)
1. Commit da iteração.
2. **Conferência do contrato:** compara o contrato do plano com o campo `entrega:` de eng-dados, eng-infra e eng-orquestracao (objetos e colunas).
3. **Entrega:** roda o `data.build` num dev limpo e, com o gate `data.query`, confere que cada tabela ou view do contrato existe, tem as colunas e **não está vazia** (salvo `vazio_ok`).
4. Divergência ou entrega com problema: os donos corrigem **antes** das auditorias, 1 vez por iteração. O que sobrar vira ALTA para o revisor.

## 2c. Aprovação do plano
Nos modos M e G, depois de validar o plano, o `squad.py passo --passo 2` calcula a estimativa de custo e deixa o run `aprovacao: pendente`. Enquanto o humano não aprova, `squad.py modelo` se recusa a liberar os engenheiros. `aprovar_plano: nao` no `project.md` desliga; `sempre` inclui o modo P. A estimativa usa o histórico do projeto quando há, ou as medições do benchmark.

## 2d. Conferência final (`squad.py conferencia`)
Antes da revisão, um script responde a três perguntas, iguais em qualquer tarefa:
1. os gates obrigatórios passam **agora**, no código que vai ser entregue?
2. cada critério de aceite aponta para um teste que existe?
3. os arquivos mudados são os que o plano aprovado previa?

Ele não julga a ideia nem compara valores: os testes são escritos a cada tarefa, e ele só os executa. Quem julga é o revisor e o humano. Mas a palavra final é do script num ponto: com gate falhando, critério sem teste ou arquivo fora do plano sem aceite, o run não fecha como aprovado. Se o código mudar depois da conferência, `fim-iteracao` e `final` rodam de novo sozinhos. Ferramenta não instalada vira NÃO VERIFICADO, não reprova.

## 2e. Memória de erros (`.squad/quality/erros.jsonl`)
Erro que custou mais de uma tentativa é gravado no fim da iteração, com a causa, o que não funcionou e a solução. Ele volta sozinho quando um comando falha com um erro parecido e junto dos tickets de retrabalho. Erro que volta sem ter teste que o pegue é apontado para o backlog. `squad.py erro buscar|listar|registrar` serve para consulta e registro à mão.

## 3. Modelo por dificuldade (`.squad/roteamento.json`)
| Dificuldade | Critério | Efeito |
|---|---|---|
| baixa | 1–2 arquivos em padrão existente, sem os itens de "alta" | sonnet |
| media | o resto | padrão do agente |
| alta | join/granularidade nova, fuso/horário de verão, reconciliação de dinheiro, IAM/exposição, QUEBRA, retrabalho de ALTA | opus |

Por modo:
- `regras-negocio`: INGERIR e BRIEF em sonnet, AUDITAR em opus.
- Piso: revisor e segurança nunca ficam abaixo de sonnet.
- Teto: documentador, perfilador, explorador e orquestração ficam em sonnet.
- Retrabalho sobe um nível.

## 4. Iterações
- `max_iteracoes` padrão 2.
- **Só ticket ALTA ou CRÍTICA reabre iteração.** MÉDIA e BAIXA vão para o BACKLOG do run, entregue ao humano.
- Toda decisão do plano vira item com dono. Toda decisão do revisor vira ticket com dono, critério de pronto e comando de verificação.
- `squad.py fim-iteracao` decide o próximo passo:
  - encerrar;
  - nova iteração;
  - perguntar ao humano;
  - escalar por limite ou por orçamento (`orcamento_run_usd`).

## 4a. Modos de falha (plano, M/G)
Tabela `cenário | comportamento esperado | teste | dono` com pelo menos 3 linhas, escrita antes do build. Cenários mínimos para pensar:
- execução interrompida;
- reexecução ou backfill;
- entrada atrasada;
- evento depois da publicação;
- duplicata.

Linha sem teste que passa é ALTA na revisão.

**Publicação para terceiro:** tabela de publicação por data D, com histórico, registro de execução (início, fim, status) e view que filtra a última execução **concluída**. Nunca uma view "ao vivo" sobre a tabela de cálculo.

## 4b. Contrato de consumo
Renomear, remover ou mudar tipo ou unidade de coluna lida fora do squad exige pergunta ao humano, com a opção recomendada, salvo regra ATIVA. Sem resposta, vale a opção compatível: manter a coluna e acrescentar a nova.

## 4c. Viu, vira ticket. Risco aceito tem dono e prazo
- Achado fora do escopo vira `VISTO: arquivo:linha → dono sugerido` e termina em ticket, backlog com dono ou dispensa com motivo. Nunca "fica para a segurança".
- Risco: `riscos: R-1>dono>prazo>descrição>negocio|tecnico` no resumo da revisão. Sem dono ou sem prazo, `fim-iteracao` pergunta ao humano e `final` não fecha como aprovado.
- Quem aceita: `tecnico`, o squad assume e informa. `negocio` (regra, dinheiro, prazo combinado, dado pessoal, segredo, terceiro, produção), **só o humano**, por `squad.py decidir-risco`. Sem a resposta, `final` fecha como `NAO_APROVADO_RISCO_SEM_ACEITE`. Sem tipo, vale `negocio`.

## 5. Relatórios
Cada agente grava `.squad/runs/<run>/<NN>-<etapa>-iter<N>.md` terminando com:
```
<!-- squad:resumo
status: CONCLUIDO | CONCLUIDO_COM_LACUNAS | BLOQUEADO
achados: C=0 A=0 M=0 B=0
categorias: ...
cmds: ok=0 falha=0 nv=0
-->
```
O revisor acrescenta `veredito`, `abertos`, `rubrica`, `tickets` (`RT-n>dono>SEV>origem; ...`), `contestados`, `reescrever_testes` e `processo`. O agente devolve ao líder no máximo 5 linhas. O ledger é escrito pelos scripts a partir desses blocos.

## 6. Severidade
- **CRÍTICA:** dado errado ou exposto em produção se for entregue.
- **ALTA:** bug provável de dado ou segurança, ou CA sem teste.
- **MÉDIA:** robustez ou defesa em profundidade.
- **BAIXA:** higiene, estilo, caso de borda teórico.

Achado sem evidência (arquivo:linha ou comando) não conta.

## 7. Contestação
O engenheiro pode marcar um ticket `CONTESTADO` com evidência. O revisor julga: ACEITA ou MANTIDA. Contestação aceita contra teste adversarial faz o testador reescrever o teste.

## 8. Limites (hooks)
- **`squad_guard`:** bloqueia apply, destroy, deploy, disparo de DAG, push, comandos com marcador de produção e leitura de segredos.
- **`squad_ownership`:** cada agente escreve só nas suas pastas; ninguém grava CPF, e-mail ou segredo em claro em `.squad/` ou `docs/squad/`, e o valor de um segredo da configuração não sai dos arquivos de configuração.
- **`squad_telemetry` e `squad.py`:** mascaram segredos e dados pessoais antes de gravar `events.jsonl` e relatórios.
- **Checkpoints git:** nunca commitam banco local (`*.db`, `*.duckdb`), `.env`, state do Terraform nem arquivo de dados novo com CPF/e-mail.
- **`squad_contract`:** só registra se o relatório tem o bloco de resumo; não bloqueia.
- **`squad_telemetry`:** tokens e comandos por agente.
