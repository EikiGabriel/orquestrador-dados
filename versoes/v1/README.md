# Data Squad para Claude Code

Um time de agentes especializados para projetos de **pipeline de dados** (infra + SQL), que serve para qualquer projeto: a stack e os comandos ficam num perfil (`.squad/project.md`), não dentro dos agentes.

```
                    ┌─────────────────────────┐
   você ──────────► │  lider  (orquestrador)  │ ◄── protocolo: skill /squad
                    └──┬──────────┬───────────┘
        1. brief       │          │  3. build (paralelo)
   ┌───────────────────▼──┐   ┌───▼────────┐  ┌────────────┐
   │ regras-negocio       │   │ eng-infra  │  │ eng-dados  │
   │ (guarda regras e     │   └─────┬──────┘  └─────┬──────┘
   │  contexto; audita)   │         └──────┬────────┘
   └──────────▲───────────┘   4. auditorias│(paralelo)
              │  BR-AUD      ┌─────────────▼───┐
              └──────────────┤   seguranca     │  SEC-
                             └────────┬────────┘
                             ┌────────▼────────┐  reexecuta gates,
                             │    revisor      │  veredito + tickets RT-
                             └────────┬────────┘
            MUDANÇAS_SOLICITADAS ─────┘ volta ao passo 3 (máx. N iterações)
                             ┌────────▼────────┐
                             │   qualidade     │  ledger, erros, checklist, scorecard
                             └─────────────────┘
   hooks: squad_guard (bloqueia apply/destroy/prod/segredos) · squad_telemetry (eventos por agente)
```

## Os agentes

| Agente | Papel | Pode editar código? | Executa comandos? |
|--------|-------|---------------------|-------------------|
| `lider` | Orquestra o ciclo, delega, decide o próximo passo, escala para você | Não (só arquivos do run) | Só scripts do squad |
| `regras-negocio` | Guarda regras, glossário e contexto; gera critérios de aceite; audita entregas | Só `.squad/context/` | Não |
| `eng-infra` | IaC (Terraform etc.): menor privilégio, criptografia, labels; valida com fmt/validate/lint/plan | Sim | Sim, nunca `apply` |
| `eng-dados` | Ingestão, SQL em camadas, deduplicação, fuso, dinheiro exato, idempotência, **testes de dados** | Sim | Sim, só em dev |
| `seguranca` | IAM, exposição pública, segredos, injeção de SQL, LGPD, GRANTs. Só reporta (separação de funções) | Não | Só scanners/leitura |
| `revisor` | Portão final: **reexecuta** os gates, confere CA × teste, emite veredito e tickets de retrabalho | Não | Sim (verificação) |
| `qualidade` | Ledger de métricas, catálogo de erros com causa raiz, promove erros recorrentes ao checklist, scorecard | Só `.squad/quality/` | Scripts do squad |

O que faz o loop funcionar:
- **Verificador com ferramenta real.** O revisor não confia no relato: roda lint, validate, build e test de novo. Divergência entre o relatado e o real vira achado ALTA.
- **Contratos fixos** (`.squad/protocol.md`): relatório com evidência (comando + exit code), achados com severidade, tickets de retrabalho autocontidos.
- **Aprendizado.** Erro que aparece 2 vezes vira item do `checklist.md`, que engenheiros e revisor leem em toda tarefa.
- **Guardrails em duas camadas.** `permissions.deny` no `settings.json` e o hook `squad_guard.py` (regex configurável em `.squad/guardrails.json`).

## Instalação

```bash
python3 install.py /caminho/do/seu/projeto      # --dry-run para ver antes; --force para atualizar agentes/skills
```
- Não sobrescreve arquivos existentes (e nunca sobrescreve `.squad/context`, `.squad/quality` e `.squad/project.md`).
- Se o projeto já tiver `.claude/settings.json`, ele é **mesclado** (backup em `settings.json.bak`).
- Requer Python 3 (só biblioteca padrão) e Claude Code recente (subagentes com `skills`/`effort`, hooks `SubagentStart/Stop` e `PostToolUseFailure`).

## Uso

```
/squad-init                      detecta a stack e preenche .squad/project.md   ← revise o resultado
/regras <texto ou arquivo>       ensina regras de negócio (o agente pergunta o que estiver ambíguo)
/regras listar
/squad <tarefa>                  roda o ciclo completo na sessão atual
/qualidade                       scorecard
/qualidade escape <bug>          registra um bug que passou pelo squad (vira prevenção)
```
Alternativa: rode a sessão inteira como líder, com `claude --agent lider`, e descreva a tarefa. Nesse modo, o líder só consegue chamar os 6 agentes do squad.

Cada run gera uma trilha auditável em `.squad/runs/<run_id>/` (tarefa, brief, plano, relatórios por iteração, revisão, final).

## Adaptando para outro projeto

| Quer mudar… | Edite |
|-------------|-------|
| Stack, ambientes, comandos de verificação | `.squad/project.md` (ou rode `/squad-init`) |
| O que é bloqueado / marcadores de produção | `.squad/guardrails.json` |
| Severidades, formato de relatório | `.squad/protocol.md` |
| Número máximo de iterações | `max_iteracoes` em `.squad/project.md` |
| Modelo/esforço de cada agente | frontmatter `model` / `effort` em `.claude/agents/*.md` |
| Novo especialista (ex.: `eng-streaming`, `finops`) | crie `.claude/agents/<nome>.md` e adicione o nome em `tools: Agent(...)` do `lider.md` e no passo correspondente da skill `squad` |

## Custos e limites (seja realista)
- Um run completo chama de 6 a 15 subagentes; cada um consome tokens como uma conversa própria. Para tarefas pequenas, chame um agente direto (`@agent-eng-dados ...`) em vez do `/squad`.
- Os agentes só são tão bons quanto os gates: sem `terraform`, `checkov` e afins instalados, a verificação de infra cai para análise de leitura e vira NÃO VERIFICADO.
- Os guardrails reduzem o risco, mas não substituem credenciais de menor privilégio. Dê ao Claude Code apenas credenciais de **dev**.

## Experimente com a demo
`examples/demo-pipeline/` é um pipeline de vendas com 18 problemas plantados (regras, SQL, infra, segurança). Siga o README da demo e compare com `examples/GABARITO-demo.md`.

## Estrutura

```
template/
├── .claude/
│   ├── agents/      lider, regras-negocio, eng-infra, eng-dados, seguranca, revisor, qualidade
│   ├── skills/      squad (protocolo), squad-init, regras, qualidade
│   ├── hooks/       squad_guard.py, squad_telemetry.py
│   └── settings.json
└── .squad/
    ├── project.md   perfil do projeto (stack + gates)
    ├── protocol.md  contratos comuns
    ├── guardrails.json
    ├── context/     regras.md, glossario.md, contexto.md
    ├── quality/     ledger.jsonl, events.jsonl, errors.md, checklist.md, scorecard.md
    ├── runs/        trilha de cada execução
    └── bin/         squad_ledger.py, squad_report.py
```
