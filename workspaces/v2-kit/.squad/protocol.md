# Protocolo comum do squad

Todo agente segue este contrato. Ele existe para que o trabalho de um agente seja verificável pelo próximo sem conversa extra.
Partes do contrato são **checadas por hooks** (posse de arquivos, formato do relatório). Um bloqueio de hook é informação: corrija e siga, não contorne.

## 1. Modos de execução (triagem)

O líder classifica cada tarefa no passo 0. Na dúvida, escolha o modo **maior**.

| Modo | Quando | Fluxo |
|------|--------|-------|
| **P** pequena | Uma área só (só SQL **ou** só infra), até `limite_arquivos_P` arquivos, sem recurso novo, sem IAM/rede/exposição/dados pessoais, nenhuma regra nova | engenheiro → revisor → qualidade (final) |
| **M** média | Até duas áreas, até `limite_arquivos_M` arquivos, sem IAM/rede/exposição/dados pessoais, só regras já registradas | brief → plano+contrato → build → seguranca → revisor → qualidade |
| **G** grande | Qualquer um: IAM, rede, exposição pública, dados pessoais, fonte nova, regra nova/alterada, mudança de schema que outro time consome, acima do limite de M, ou incerteza | fluxo completo (brief, contrato, build, seguranca + auditoria de regras, revisor, qualidade) |

### Quem entra em cada modo

| Agente | P | M | G | Gatilho extra |
|--------|---|---|---|---------------|
| regras-negocio (BRIEF) | — | ✔ | ✔ | |
| perfilador-dados | — | se tocar dados | ✔ se tocar dados | fonte nova ou perfil vencido (`validade_perfil_dias`) |
| explorador-impacto | se renomear/remover | se alterar objeto existente | ✔ | qualquer mudança de schema existente |
| eng-infra / eng-dados | conforme a área | conforme a área | conforme a área | |
| eng-orquestracao | — | COMPLETO: se tocar DAG/agendamento | COMPLETO: ✔ · LEVE: revisão de operabilidade | tarefa fala em agendar, reprocessar, backfill, SLA, alerta |
| testador-adversarial | — | ✔ (ESCREVER + EXECUTAR) | ✔ | |
| seguranca | — | ✔ | ✔ | |
| regras-negocio (AUDITAR) | — | — | ✔ | |
| revisor | ✔ | ✔ | ✔ | |
| finops | **só sob pedido** | **só sob pedido** | **só sob pedido** | usuário pede estimativa ou registro de custo (`finops:sim` ou texto da tarefa) |
| documentador | CHANGELOG | ✔ | ✔ | `/documentar` avulso |
| qualidade | final | ✔ | ✔ | |

- O usuário pode forçar o modo escrevendo `modo:P`, `modo:M` ou `modo:G` na tarefa.
- O **revisor** pode pedir escalonamento com o ticket especial `ESCALAR-MODO` quando a mudança tocar um critério de modo maior. O líder então sobe o modo e roda as etapas que faltaram.

## 2. Contrato de interface (modos M e G)

Antes do build, o líder grava em `02-plano.md` uma seção `## Contrato` com tudo que dois agentes precisam combinar:

```
## Contrato
| Item | Valor | Dono | Consumido por |
|------|-------|------|---------------|
| dataset/schema | vendas | eng-infra | eng-dados |
| tabela | fct_vendas_diarias(dia DATE, qtd_pedidos INT, valor_total_centavos INT) | eng-dados | BI |
| conta de serviço | pipeline-vendas@... | eng-infra | eng-dados |
Arquivos por dono:
- eng-infra: infra/**
- eng-dados: sql/**, tests/**, scripts/**
Execução: PARALELA (conjuntos de arquivos disjuntos) | SEQUENCIAL (<quem primeiro e por quê>)
```

- **Paralelo só se os conjuntos de arquivos forem disjuntos** e o contrato cobrir todos os nomes compartilhados. Caso contrário, sequencial.
- Engenheiro **não muda o contrato sozinho**. Se precisar, entrega `PEDIDO DE MUDANÇA DE CONTRATO: <item> de <valor> para <valor>, motivo` no relatório. O líder decide, atualiza o contrato e avisa o outro dono.

## 3. Bloco de relatório (todo agente, exceto o revisor, termina com ele)

```
## RELATÓRIO <agente> | run <run_id> | iteração <N>
STATUS: CONCLUIDO | CONCLUIDO_COM_LACUNAS | BLOQUEADO
RESUMO: <2-3 linhas>

ARQUIVOS:
- <caminho> (criado|alterado|removido): <por quê>

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-<n> / BR-<nnn>: <como> (arquivo:linha) | teste: <qual>

TICKETS TRATADOS (retrabalho):
- <RT-id>: RESOLVIDO | <o que foi feito> | prova: <comando/resultado>
- <RT-id>: CONTESTADO | <justificativa> | evidência: <arquivo:linha, comando, regra ou trecho da tarefa>

PEDIDO DE MUDANÇA DE CONTRATO: (se houver)

NÃO VERIFICADO:
- <o que não pôde ser executado/checado e por quê>

PENDÊNCIAS / RISCOS:
- <...>
```

Regras:
- **Sem evidência, não aconteceu.** Sucesso sem comando + exit code vai para NÃO VERIFICADO.
- Nunca omita uma falha: gate que falhou aparece com o exit real.
- `BLOQUEADO` exige dizer **o que** desbloqueia e **quem** decide.
- O hook `squad_contract.py` impede o agente de encerrar sem `RELATÓRIO` e `STATUS:` (engenheiros: também a seção `EXECUÇÃO`).

## 4. Achados (seguranca, regras-negocio em AUDITAR, revisor)

```
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
```

- Prefixos: `SEC-` (segurança), `BR-AUD-` (auditoria de regras), `REV-` (revisor), `ADV-` (testador adversarial), `IMP-` (explorador de impacto), `ORQ-` (orquestração), `PERF-` (surpresas do perfilador). Um achado mantém o ID entre iterações.
- Categoria: use a lista da seção 8.
- Dono: `eng-infra` | `eng-dados` | `eng-orquestracao` | `testador-adversarial` (quando o teste dele estiver errado) | `humano`.

## 5. Severidades

| Sev | Significado | Efeito no veredito |
|-----|-------------|--------------------|
| CRÍTICA | Explorável agora ou dado/resultado errado chegando ao consumidor | Bloqueia aprovação |
| ALTA | Exposição/privilégio excessivo provável, regra violada, CA sem teste, gate falhando, relato divergente do real | Bloqueia aprovação |
| MÉDIA | Defesa em profundidade faltando, risco de manutenção relevante | Recomendação; vira ticket só se o revisor decidir |
| BAIXA | Higiene | Recomendação |
| INFO | Observação | Nenhum |

## 6. Tickets de retrabalho e contestação

```
- RT-<n> → <eng-infra|eng-dados|eng-orquestracao|testador-adversarial>: <o que corrigir> | origem: <ID do achado> | pronto quando: <critério verificável> | verificar com: <comando>
```

**Contestação.** O engenheiro pode responder `CONTESTADO` quando o ticket contraria a tarefa, uma regra registrada ou o contrato, ou quando o problema não existe. É obrigatório dar evidência.
1. O líder repassa a contestação ao revisor na revisão seguinte.
2. O revisor responde `ACEITA` (o ticket é fechado) ou `MANTIDA` (com a razão).
3. Um ticket mantido **duas vezes** vira decisão humana: o líder escala.
Contestar sem evidência é tratado como ticket não resolvido.

## 7. Rubrica do revisor

O revisor pontua cada dimensão **separadamente**, citando evidência antes da nota. Trate o código como se fosse de outra pessoa.

| Dimensão | 0 | 1 | 2 |
|----------|---|---|---|
| correcao | Resultado errado ou não executa | Executa, com caso de borda aberto | Correto e provado por execução |
| regras | Alguma regra aplicável violada | Atendida sem teste específico | Toda regra aplicável atendida **e** testada |
| seguranca | Achado CRÍTICA/ALTA aberto | Só MÉDIA/BAIXA abertos | Nada relevante aberto |
| testes | CA sem teste ou gate obrigatório falhando | Testes passam, mas algum é fraco | Cada CA com teste que falharia se o código quebrasse |
| escopo | Mudança fora do pedido com risco | Pequenos desvios | Exatamente o pedido |

**Qualquer dimensão com nota 0 impede `APROVADO`.**

## 8. Categorias (usadas em achados, ledger e catálogo de erros)

**Produto** (erros no que foi entregue): `iam-privilegio`, `exposicao-publica`, `segredo-hardcoded`, `sql-injecao`, `lgpd-dado-pessoal`, `dinheiro-float`, `fuso-horario`, `deduplicacao`, `join-multiplica`, `idempotencia`, `teste-ausente`, `teste-fraco`, `regra-violada`, `custo-excessivo`, `fora-de-escopo`, `infra-destrutiva`, `quebra-de-consumidor`, `orquestracao-fragil`, `doc-desatualizada`, `dado-inesperado`.

**Processo** (falhas do próprio squad), nos 3 grupos da taxonomia MAST:
- `especificacao/`: `brief-ambiguo`, `ca-nao-verificavel`, `tarefa-mal-entendida`, `triagem-subestimada`
- `desalinhamento/`: `ticket-ignorado`, `contrato-violado`, `relato-divergente`, `retrabalho-fora-do-ticket`, `delegacao-sem-contexto`, `contestacao-sem-evidencia`, `perfil-ignorado`, `impacto-ignorado`
- `verificacao/`: `gate-nao-executado`, `teste-que-nao-testa`, `aprovado-com-falha`, `escape-producao`

Crie uma categoria nova só se nenhuma servir, sempre em kebab-case.

## 9. Arquivos de um run (`.squad/runs/<run_id>/`)

| Arquivo | Quem escreve |
|---------|--------------|
| `estado.json` | líder, via `squad_ledger.py estado` |
| `00-tarefa.md` | líder |
| `01-brief.md` | líder (resposta do regras-negocio) |
| `01-perfil.md`, `01-impacto.md` | líder (respostas do perfilador e do explorador) |
| `02-plano.md` (com `## Contrato`) | líder |
| `03-infra-iter<N>.md`, `03-dados-iter<N>.md`, `03-orquestracao-iter<N>.md` | engenheiros |
| `03-testes-adv-iter<N>.md` | líder (testador, modo ESCREVER) |
| `04-seguranca-iter<N>.md`, `04-regras-iter<N>.md`, `04-adversarial-iter<N>.md`, `04-orquestracao-iter<N>.md` (LEVE), `04-finops-iter<N>.md` | líder (respostas das auditorias) |
| `05-revisao-iter<N>.md` | líder (resposta do revisor) |
| `06-docs.md` | líder (resposta do documentador) |
| `99-final.md` | líder |

Fora dos runs, cada agente tem sua pasta persistente: `.squad/perfis/` (perfilador), `.squad/finops/` (finops), `pasta_docs` (documentador, padrão `docs/squad/`), `tests/adversarial/` (testador).

## 10. Limites de segurança (valem para todos)
- Só o ambiente **dev** definido em `.squad/project.md` pode ser executado.
- Proibido: aplicar/destruir infra, executar em prod, apagar dados ou recursos, `git push`, ler segredos (`.env`, `*.tfstate`).
- Cada agente só escreve nos caminhos de `.squad/ownership.json` (o hook `squad_ownership.py` bloqueia o resto).
