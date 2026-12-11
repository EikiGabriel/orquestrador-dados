# Protocolo do squad (v4): referência para humanos

O líder segue a skill `squad`. Os agentes têm o próprio contrato no prompt. Este arquivo explica as regras do jogo e marca o projeto como "squad ativo" para os hooks.

## 1. Modos
| Modo | Quando | Quem entra |
|---|---|---|
| **P** | até `limite_arquivos_P` arquivos, uma área, sem IAM, schema consumido ou dado pessoal novo | engenheiro → revisor → documentador (CHANGELOG) |
| **M** | o resto | brief (+ perfil/impacto se precisar) → contrato → build → delta → revisor → docs |
| **G** | fonte nova, quebra de consumidor, IAM/rede, dinheiro ou dado pessoal novo, mais de `limite_arquivos_M` | igual ao M, mais a auditoria de regras e a orquestração LEVE |

Em dúvida, o modo maior. O usuário força com `modo:P|M|G` na tarefa.

## 2. Quem é chamado em cada iteração (`squad.py delta`)
- **Iteração 1:**
  - segurança sempre (M/G);
  - auditoria de regras no G com dados alterados;
  - orquestração LEVE uma vez (G ou tarefa de agendamento);
  - testador escreve testes e `mutacoes.json`.
- **Iteração 2 em diante:** só quem tem motivo.
  - segurança: ticket SEC aberto ou infra/config no diff;
  - regras: ticket BR-AUD ou dados no diff (G);
  - orquestração: ticket ORQ ou agendamento no diff;
  - testador: só se o revisor aceitou contestação contra os testes dele.
- **Testes adversariais e mutações:** rodam por script (`squad.py adversarial`), sem LLM.

## 3. Modelo por dificuldade (`.squad/roteamento.json`)
| Dificuldade | Critério | Efeito |
|---|---|---|
| baixa | 1–2 arquivos em padrão existente, sem os itens de "alta" | sonnet |
| media | o resto | padrão do agente |
| alta | join/granularidade nova, fuso/horário de verão, reconciliação de dinheiro, IAM/exposição, QUEBRA, retrabalho de ALTA | opus |

Piso: revisor e segurança nunca abaixo de sonnet. Teto: documentador, perfilador e explorador ficam em sonnet. Retrabalho sobe um nível.

## 4. Iterações
- `max_iteracoes` padrão 2.
- **Só ticket ALTA ou CRÍTICA reabre iteração.** MÉDIA e BAIXA vão para o BACKLOG do run, entregue ao humano.
- Toda decisão do plano vira item com dono. Toda decisão do revisor vira ticket com dono, critério de pronto e comando de verificação.
- `squad.py fim-iteracao` decide o próximo passo:
  - encerrar;
  - nova iteração;
  - perguntar ao humano;
  - escalar por limite ou por orçamento (`orcamento_run_usd`).

## 4b. Contrato de consumo
Renomear, remover ou mudar tipo ou unidade de coluna lida fora do squad exige pergunta ao humano, com a opção recomendada, salvo regra ATIVA. Sem resposta, vale a opção compatível: manter a coluna e acrescentar a nova.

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
