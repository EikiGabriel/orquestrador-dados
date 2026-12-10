# Data Squad para Claude Code

Um time de 13 agentes especializados para projetos de **pipeline de dados** (infra + SQL + orquestração), que serve para qualquer projeto: a stack e os comandos ficam num perfil (`.squad/project.md`), não dentro dos agentes.

```
 você ─► lider: triagem P/M/G, decide quem entra, plano + contrato        (skill /squad, estado.json retomável)
           │
 1. ENTENDER (paralelo)   regras-negocio (brief) · perfilador-dados · explorador-impacto
           │
 2. PLANO + CONTRATO      nomes, schemas, tipos, arquivos por dono, paralelo/sequencial
           │
 3. CONSTRUIR (paralelo)  eng-infra · eng-dados · eng-orquestracao (COMPLETO) · testador-adversarial (ESCREVER)
           │                                                         ──► commit por iteração (branch squad/<run>)
 4. AUDITAR (paralelo)    seguranca · regras-negocio (auditar) · testador-adversarial (EXECUTAR + mutação)
           │              eng-orquestracao (LEVE) · finops (só se pedido)
 5. REVISAR               revisor: reexecuta gates, rubrica, contestações, veredito + tickets
           │  MUDANÇAS_SOLICITADAS ─► volta ao 3 (máx. N iterações)
 8. ENCERRAR              documentador (docs/squad/) · finops registrar (se pedido) · qualidade (métricas)

 hooks: guard (comandos perigosos) · ownership (quem escreve onde) · contract (relatório obrigatório) · telemetry (tokens)
```

## Os agentes

| Agente | Papel | Escreve em | Quando entra |
|--------|-------|------------|--------------|
| `lider` | Triagem, plano, contrato, delega, decide, escala | `.squad/runs/` | Sempre (orquestra) |
| `regras-negocio` | Regras, glossário, contexto; brief de critérios; auditoria | `.squad/context/` | M/G; `/regras` |
| `perfilador-dados` | Mede os dados reais em dev (nulos, duplicatas, domínios, fuso), com PII mascarada | `.squad/perfis/` | M/G quando a tarefa toca dados e o perfil está vencido; `/perfilar` |
| `explorador-impacto` | Linhagem e quebras para consumidores (somente leitura) | — | Quando algo existente é alterado/renomeado/removido; `/impacto` |
| `eng-infra` | IaC com menor privilégio; fmt/validate/lint/plan, nunca apply | código da infra | Quando o plano tem infra |
| `eng-dados` | SQL em camadas, deduplicação, fuso, dinheiro exato, idempotência, testes | código de dados | Quando o plano tem dados |
| `eng-orquestracao` | COMPLETO: DAGs/jobs. LEVE: revisão de operabilidade | `dags/**` (COMPLETO) | Ver plano abaixo |
| `testador-adversarial` | Testes de caixa-preta a partir dos CA, sem ler a implementação; sondagem de mutação | `tests/adversarial/` | M/G |
| `seguranca` | IAM, exposição, segredos, injeção, LGPD. Só reporta | — | M/G |
| `finops` | Estima custo (dry-run, EXPLAIN, infracost) e registra custos | `.squad/finops/` | **Só quando pedido** (`finops:sim` na tarefa, texto pedindo custo, ou `/finops`) |
| `revisor` | Reexecuta gates, rubrica por dimensão, julga contestações, veredito | — | Sempre |
| `documentador` | Dicionário de dados, infra, runbooks, ADRs, changelog | **`docs/squad/`** (pasta própria) | Fim do run (P: só changelog; M/G: completo); `/documentar` |
| `qualidade` | Métricas, erros de produto e de processo, checklists, scorecard | `.squad/quality/` | Fim de cada iteração e do run |

A coluna "Escreve em" é garantida pelo hook `squad_ownership.py`. Os engenheiros não podem editar os testes adversariais, as docs nem as DAGs (dono: `eng-orquestracao`).

## Triagem: quem entra em cada modo

| | P | M | G |
|---|---|---|---|
| Quando | Uma área, poucos arquivos, sem IAM/rede/PII, sem regra nova | Até duas áreas, regras conhecidas, sem IAM/rede/PII | IAM, rede, exposição, PII, regra/fonte nova, schema consumido por outros, ou dúvida |
| Agentes | engenheiro → revisor → documentador (changelog) → qualidade | + brief, perfil*, impacto*, contrato, testador, segurança | + auditoria de regras, orquestração LEVE* |

\* quando o gatilho se aplica. `finops` nunca entra por padrão. Force o modo com `modo:P|M|G`; o revisor pode pedir `ESCALAR-MODO`.

## Plano de ação do `eng-orquestracao`

O modo vem de `.squad/project.md` → Orquestração, preenchido pelo `/squad-init` ao detectar o orquestrador.

| | **COMPLETO** (Airflow, Composer, MWAA, Dagster, Prefect, Step Functions, Databricks Workflows, dbt Cloud) | **LEVE** (cron, CI agendado, manual, nenhum) |
|---|---|---|
| Por que | Agendamento, dependências, retries e backfill vivem em código que pode quebrar o pipeline | Não há camada de orquestração para manter; o risco é operacional (reprocesso, falha silenciosa) |
| Quando entra | M/G sempre que a tarefa toca DAG, agendamento, nova tabela que uma DAG roda, SLA ou backfill | Só G, ou quando a tarefa fala em agendar, reprocessar, alertar ou SLA; uma vez por run |
| O que faz | Constrói no passo 3, em paralelo: dependências, idempotência por data lógica, backfill seguro, retries/timeout, alertas, SLAs, pools, segredos via connections, fuso | Revisão de 5 perguntas no passo 4 (disparo, reprocesso por data, falha visível, runbook, já precisa de orquestrador?). Sem código, salvo pedido explícito (cron/CI mínimo) |
| Verificação | Gates `orq.validate` (import de DAGs sem erro) e `orq.test` | Nenhum gate; achados `ORQ-` MÉDIA/BAIXA |
| Nunca | Disparar, despausar, limpar ou fazer backfill (o guard bloqueia Airflow, Dagster, Prefect, Step Functions, Databricks e crontab) | Alterar o crontab da máquina |
| Evolução | — | A pergunta 5 registra quando vale migrar para COMPLETO; o `documentador` grava a decisão como ADR |

## O que garante que funciona

- **Verificação por ferramenta real.** O revisor reexecuta lint, validate, build e testes; o testador adversarial adultera o mart em dev e confere se a suíte pega.
- **Entender antes de construir.** Perfil dos dados e mapa de impacto antes do plano; surpresas viram regra, premissa ou teste.
- **Escritas coordenadas.** Contrato de interface antes do build; paralelo só com arquivos disjuntos; cada agente com sua pasta.
- **Regras garantidas por código:** `squad_guard.py` (comandos), `squad_ownership.py` (pastas), `squad_contract.py` (relatório obrigatório por agente).
- **Revisão menos enviesada.** Rubrica de 5 dimensões (nota 0 impede aprovar), testes escritos por quem não implementou, opção de revisor em outro modelo.
- **Retomável e auditável.** `estado.json` por run, branch `squad/<run>` com commit por iteração, trilha em `.squad/runs/<run_id>/`.
- **Aprendizado e custo visível.** Erros de produto e de processo (taxonomia MAST) viram checklists; tokens e modelo por agente no scorecard; custo do próprio squad registrável via `/finops squad <run>`.

## Custos

- **Medição:** o scorecard (`/qualidade`) mostra tokens, modelo e **custo em US$ por agente**, com os preços de lista em `.squad/finops/precos.json` (fonte e data da conferência no arquivo; ajuste ao seu contrato). Em planos de assinatura, o valor é uma referência equivalente de API.
- **Teto por run:** `orcamento_run_usd` (padrão 25) e `alerta_orcamento` (padrão 0,7) em `.squad/project.md`. Antes de cada nova iteração o líder roda `squad_finops.py orcamento`: acima de 70% avisa; acima de 100% para e pergunta. O gasto entra sempre no relatório final.
- **O que já reduz custo:** triagem P/M/G; agentes auxiliares em Sonnet (perfilador, explorador, finops, documentador, qualidade); perfis reaproveitados; a partir da 2ª iteração, revisor, segurança e testador olham só o diff e os tickets abertos.
- **Para onde vai o dinheiro:** num subagente típico, escrita e leitura de cache (o contexto que cada agente monta do zero) pesam tanto quanto a saída. Menos agentes por run e modelos menores nas tarefas simples são as maiores alavancas.
- **Próxima alavanca:** escolher o modelo pela dificuldade da tarefa (parte 3 do roadmap). Hoje engenheiros, revisor, testador, segurança e regras herdam o modelo da sessão.
- O custo medido cobre só os subagentes; a sessão do líder não passa pelo `SubagentStop`.

## Instalação

```bash
python3 install.py /caminho/do/seu/projeto      # --dry-run para ver antes; --force para atualizar agentes/skills/hooks
```
- Não sobrescreve arquivos existentes. Dados e configuração do projeto (`.squad/context`, `.squad/quality`, `.squad/finops`, `.squad/perfis`, `project.md`, `guardrails.json`, `ownership.json`) nunca são sobrescritos.
- `.claude/settings.json` existente é **mesclado** (backup em `settings.json.bak`).
- **Atualizar um projeto que já tem o squad:** `python3 install.py <projeto> --force --atualizar-config`. `--force` atualiza agentes, skills, hooks e scripts. `--atualizar-config` atualiza `guardrails.json` e `ownership.json` (backup `.bak`; reaplique suas personalizações, como marcadores de produção próprios).
- Requer Python 3 (só biblioteca padrão), git (opcional, para checkpoints) e Claude Code recente (subagentes com `skills`/`effort`/`maxTurns`; hooks `SubagentStart`/`SubagentStop`/`PostToolUseFailure`).

## Comandos

```
/squad-init                      detecta stack e orquestrador, preenche .squad/project.md (rode numa sessão normal; revise!)
/regras <texto|arquivo>          ensina regras de negócio · /regras listar
/squad <tarefa> [modo:P|M|G] [finops:sim]
/squad-retomar [run_id]          continua um run interrompido
/perfilar <tabela|arquivo>       perfil de dados avulso
/impacto <objeto> [mudança]      linhagem e quebras
/finops estimar|registrar|squad <run>|ver
/documentar [tudo|<modelo>|runbook <pipeline>|run <id>]
/qualidade · /qualidade escape <bug>
```
Alternativa: `claude --agent lider` e descreva a tarefa.

## Eval do squad

Mede o squad de ponta a ponta na demo pelo **estado final**: dados corretos, testes que pegam bugs (mutação no mart), infra segura e processo (triagem, contrato, rubrica, testes adversariais, docs sem PII).

```bash
python3 eval/run_eval.py --orcamento 15          # copia a demo, instala, roda `claude -p --agent lider`, pontua
python3 eval/run_eval.py --modelo sonnet
python3 eval/run_eval.py --score-only ~/demo-squad
python3 eval/run_eval.py --historico
```
Referência: a demo original tira **7,9%**. Rode **antes e depois** de mudar prompts ou adicionar agentes.

## Adaptando para outro projeto

| Quer mudar… | Edite |
|-------------|-------|
| Stack, gates, orquestração, pastas, modos, modelo do revisor, git | `.squad/project.md` (ou `/squad-init`) |
| O que é bloqueado / marcadores de produção | `.squad/guardrails.json` |
| Quem escreve onde | `.squad/ownership.json` |
| Preços para o finops | `.squad/finops/precos.json` |
| Severidades, rubrica, categorias, quem entra em cada modo | `.squad/protocol.md` |
| Modelo/esforço/turnos por agente | frontmatter de `.claude/agents/*.md` |
| Novo especialista | `.claude/agents/<nome>.md` + `tools: Agent(...)` do `lider.md` + passo na skill `squad` + tabela de modos do protocolo + `ownership.json` + `SQUAD_AGENTS` em `squad_common.py` (+ campos obrigatórios em `squad_contract.py`) |

## Limites (seja realista)
- Um run G pode chamar mais de 15 subagentes. A triagem existe para isso: deixe as tarefas pequenas caírem em P.
- Sem ferramentas instaladas (terraform, checkov, infracost…), a verificação vira leitura e NÃO VERIFICADO.
- Os hooks reduzem acidentes, mas não substituem credenciais de menor privilégio: dê ao Claude Code só credenciais de **dev**. O hook de posse cobre Write/Edit, não escritas via Bash.
- **Como o guard reconhece produção:** cada comando da linha (`&&`, `;`, `|`) é avaliado sozinho, sem comentários `#`. Ele bloqueia quando o comando roda uma ferramenta de dados/infra **e** cita `prod`, `prd`, `production` ou `producao` como palavra inteira (`acme-prd`, `vendas_prod`, `--target prod`; não `produto`). "produção" com acento não é marcador: nome de recurso não aceita acento, então ela só aparece em texto livre. Os scripts do squad (`.squad/bin/`) são ignorados, porque seus argumentos são notas. Continua bloqueando, por segurança, texto livre que junte ferramenta e marcador (ex.: `echo "dbt em prod"`).
- O custo do squad registrado pelo finops cobre só os subagentes (a sessão do líder não passa pelo SubagentStop).

## Estrutura

```
install.py
eval/                run_eval.py, fixtures/regras.md, results.jsonl (histórico)
examples/            demo-pipeline/ (18 problemas plantados) e GABARITO-demo.md
template/
├── .claude/
│   ├── agents/      13 agentes
│   ├── skills/      squad, squad-init, squad-retomar, regras, perfilar, impacto, finops, documentar, qualidade
│   ├── hooks/       squad_guard, squad_ownership, squad_contract, squad_telemetry, squad_common
│   └── settings.json
└── .squad/
    ├── project.md · protocol.md · guardrails.json · ownership.json
    ├── context/     regras.md, glossario.md, contexto.md
    ├── perfis/      perfis de dados reutilizáveis
    ├── finops/      precos.json, custos.jsonl, custos.md
    ├── quality/     ledger, eventos, erros, checklists, scorecard
    ├── runs/        <run_id>/estado.json + trilha de cada execução
    └── bin/         squad_ledger.py, squad_git.py, squad_report.py, squad_finops.py
```
No projeto, o documentador cria `docs/squad/` e o testador cria `tests/adversarial/`.
