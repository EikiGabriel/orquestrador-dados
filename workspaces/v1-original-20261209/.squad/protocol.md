# Protocolo comum do squad

Todo agente segue este contrato. Ele existe para que o trabalho de um agente seja verificável pelo próximo sem conversa extra.

## 1. Bloco de relatório (todo agente termina com ele)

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
- <RT-/SEC-/BR-AUD-/REV-id>: <o que foi feito> | prova: <comando/resultado>

NÃO VERIFICADO:
- <o que não pôde ser executado/checado e por quê>

PENDÊNCIAS / RISCOS:
- <...>
```

Regras:
- **Sem evidência, não aconteceu.** Afirmação de sucesso sem comando + exit code vai para NÃO VERIFICADO.
- Nunca omita uma falha. Um gate que falhou aparece na tabela com o exit real.
- `BLOQUEADO` exige dizer **o que** desbloqueia e **quem** decide.

## 2. Formato de achados (seguranca, regras-negocio em AUDITAR, revisor)

```
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
```

- Prefixos: `SEC-` (segurança), `BR-AUD-` (auditoria de regras), `REV-` (revisor). Numeração sequencial no run; um achado mantém o ID entre iterações.
- Categoria: use as categorias estáveis listadas no agente `qualidade` (ex.: `iam-privilegio`, `sql-injecao`, `dinheiro-float`).
- Dono: `eng-infra` | `eng-dados` | `humano`.

## 3. Severidades e o que elas travam

| Sev | Significado | Efeito no veredito |
|-----|-------------|--------------------|
| CRÍTICA | Explorável agora ou dado/resultado errado chegando ao consumidor | Bloqueia aprovação |
| ALTA | Exposição/privilégio excessivo provável, regra de negócio violada, CA sem teste, gate falhando, relato divergente do real | Bloqueia aprovação |
| MÉDIA | Defesa em profundidade faltando, risco de manutenção relevante | Recomendação; vira ticket só se o revisor decidir |
| BAIXA | Higiene | Recomendação |
| INFO | Observação | Nenhum |

## 4. Tickets de retrabalho

```
- RT-<n> → <eng-infra|eng-dados>: <o que corrigir> | origem: <ID do achado> | pronto quando: <critério verificável> | verificar com: <comando>
```

## 5. Arquivos de um run (`.squad/runs/<run_id>/`)

| Arquivo | Quem escreve |
|---------|--------------|
| `00-tarefa.md` | líder |
| `01-brief.md` | líder (resposta do regras-negocio) |
| `02-plano.md` | líder |
| `03-infra-iter<N>.md`, `03-dados-iter<N>.md` | engenheiros |
| `04-seguranca-iter<N>.md`, `04-regras-iter<N>.md` | líder (respostas das auditorias) |
| `05-revisao-iter<N>.md` | líder (resposta do revisor) |
| `99-final.md` | líder |

## 6. Limites de segurança (valem para todos)
- Só o ambiente **dev** definido em `.squad/project.md` pode ser executado.
- Proibido: aplicar/destruir infra, executar em prod, apagar dados ou recursos, `push --force`, ler segredos (`.env`, `*.tfstate`).
- Os hooks em `.claude/hooks/` bloqueiam o que estiver em `.squad/guardrails.json`. Um bloqueio é uma informação, não um obstáculo a contornar: registre e devolva para o humano.
