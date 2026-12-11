# Data Squad v4.1 (plugin do Claude Code)

Um time de 11 agentes especializados para projetos de **pipeline de dados** (infra + SQL + orquestração), feito para gastar menos tokens sem baixar o nível. A stack e os comandos ficam num perfil (`.squad/project.md`), não dentro dos agentes, então serve para qualquer projeto.

O que mudou da v3 para a v4 está no [CHANGELOG](CHANGELOG.md). Em uma frase: **o que é mecânico virou script, cada agente só é chamado quando há motivo, e o modelo é escolhido pela dificuldade.**

```
 você ─► líder (skill squad): triagem P/M/G                    squad.py inicio / triagem
           │
 1. ENTENDER (M/G, paralelo)  regras-negocio (brief) · perfilador* · explorador*
 2. PLANO + CONTRATO          nomes, tipos, arquivos por dono, dificuldade por item
 3. CONSTRUIR (paralelo)      eng-dados · eng-infra · eng-orquestracao (COMPLETO)    squad.py passo --git build
 4. AUDITAR POR DELTA         squad.py delta ─► só quem tem motivo:
                              seguranca · regras (AUDITAR) · orquestração LEVE · testador (escreve 1×)
                              squad.py adversarial ─► testes adversariais e mutações por SCRIPT
 5. REVISAR                   revisor: reexecuta gates, rubrica, veredito, tickets
 6. FIM DA ITERAÇÃO           squad.py fim-iteracao ─► ledger, orçamento, PRÓXIMO
                              (só ALTA/CRÍTICA reabre; MÉDIA/BAIXA vão para o backlog; máx. 2 iterações)
 7. ENCERRAR                  documentador · squad.py final (commit, checklists, custo, scorecard)

 * quando o gatilho se aplica. Antes de cada agente: squad.py modelo ─► haiku | sonnet | opus
 hooks: guard (comandos perigosos) · ownership + LGPD (quem escreve onde, sem CPF/e-mail) · contract (só registra) · telemetry
```

## Instalação

### Como plugin (recomendado)
Se este diretório for a raiz de um repositório GitHub:
```
/plugin marketplace add <owner>/<repo>
/plugin install data-squad@data-squad-marketplace
```
Se estiver numa subpasta ou só na sua máquina:
```
/plugin marketplace add /caminho/para/data-squad
/plugin install data-squad@data-squad-marketplace
```
Depois, em cada projeto:
```
/data-squad:squad-init                 cria .squad/, detecta a stack, preenche project.md
/data-squad:regras <texto|arquivo>
/data-squad:squad <tarefa>
```
Os hooks do plugin valem em todo projeto onde ele está ativo, mas **só agem onde existe `.squad/`**. Nos outros projetos ficam inertes.

### Modo projeto (sem plugin, compatível com o kit de benchmark)
```bash
python3 install.py /caminho/do/projeto     # --dry-run · --force · --atualizar-config
```
Copia agentes, skills e hooks para `.claude/` do projeto; os comandos ficam sem prefixo (`/squad`, `/regras`). É o modo que o `scripts/rodar.sh` do repositório de benchmark usa.

Nos dois modos:
- dados do projeto (`.squad/context`, `quality`, `finops`, `perfis`, `runs`, `project.md`) nunca são sobrescritos;
- `guardrails.json`, `ownership.json` e `roteamento.json` só são trocados com `--atualizar-config` (fica um `.bak`);
- `.claude/settings.json` é mesclado, com backup.

Requisitos: Python 3 (só biblioteca padrão), git (opcional, para os checkpoints) e Claude Code recente.

## Os agentes

| Agente | Papel | Modelo padrão | Quando entra |
|---|---|---|---|
| `lider` | Coordena pela skill `squad`; só escreve em `.squad/runs/` | sessão | sempre |
| `regras-negocio` | Regras, glossário; brief com CA; auditoria | sonnet | M/G; `/regras` |
| `perfilador-dados` | Mede o dado real em dev (nulos, duplicatas, fuso, horário de verão, CPF inválido), mascarado | sonnet (teto) | fonte nova ou perfil vencido |
| `explorador-impacto` | Linhagem e quebras de consumidor | sonnet (teto) | algo existente muda |
| `eng-infra` | IaC com menor privilégio e ACL explícita; nunca apply | sonnet | plano tem infra |
| `eng-dados` | SQL em camadas, código mínimo, um teste por CA | opus | plano tem dados |
| `eng-orquestracao` | COMPLETO: DAGs. LEVE: revisão de operabilidade, 1× por run | sonnet | ver `delta` |
| `testador-adversarial` | Escreve 1× testes de caixa-preta e `mutacoes.json`; a execução é script | opus | iteração 1 (M/G) |
| `seguranca` | IAM, exposição, segredos, injeção, LGPD | opus (piso sonnet) | iteração 1; depois só com SEC aberto ou infra no diff |
| `revisor` | Reexecuta gates, rubrica, veredito, tickets | opus (piso sonnet) | sempre |
| `documentador` | Docs em `docs/squad/` | sonnet (teto) | run aprovado |

`finops` e `qualidade` deixaram de ser agentes: `/finops` roda na sessão principal e `/qualidade` é script.

## Modelo pela dificuldade (`.squad/roteamento.json`)
| Dificuldade | Critério | Efeito |
|---|---|---|
| baixa | 1–2 arquivos em padrão que já existe | sonnet |
| media | o resto | padrão do agente (tabela acima) |
| alta | join ou granularidade nova, fuso/horário de verão, reconciliação de dinheiro, IAM/exposição, QUEBRA | opus |

Regras extras:
- **Retrabalho** sobe um nível.
- **Piso:** revisor e segurança nunca ficam abaixo de sonnet.
- **Teto:** documentador, perfilador e explorador ficam em sonnet.

`squad.py modelo` imprime a escolha e registra no `estado.json`; o `final` lista os modelos usados.

## Onde a v4 economiza (medido no benchmark v1 × v2)
| Desperdício na v2 | Custo aprox. | v4 |
|---|---|---|
| testador EXECUTAR (LLM rodando testes e mutações) | US$ 3,67 | `squad.py adversarial` (sem LLM) |
| agente qualidade | US$ 1,05 | ledger escrito por `squad.py` a partir dos blocos `squad:resumo` |
| orquestração LEVE nas iterações 2–3 | US$ 0,82 | 1× por run, ou com ticket ORQ |
| 3ª iteração aberta por achados MÉDIA/BAIXA | ~US$ 3,19 | só ALTA/CRÍTICA reabre; `max_iteracoes: 2` |
| líder com 102 turnos e 17M de cache lido | US$ 8,76 | o líder carrega 6,1 KB de instruções (antes, skill + protocolo = 18,8 KB); contabilidade e decisões em script; resposta de agente ≤ 5 linhas |
| Opus em todos os agentes | — | roteamento por dificuldade |
| 34 falsos alarmes do hook de contrato | — | hook só registra e entende `SubagentHandback` |
| cada agente lia o protocolo (10 KB) e tinha prompt longo | — | agentes sem protocolo; prompts de 43,5 KB para 22,3 KB no total |

Estimativa para o mesmo cenário: de US$ 37 para **US$ 22–25**, com os mesmos portões de qualidade. É uma simulação a partir dos logs da v2, não uma medição: rode o kit para confirmar.

## Comandos
```
/squad-init · /regras <texto|arquivo> · /squad <tarefa> [modo:P|M|G] · /squad-retomar [run]
/perfilar <objeto> · /impacto <objeto> [mudança] · /documentar [escopo]
/finops estimar|registrar|squad <run>|ver · /qualidade [escape <bug>]
```
No plugin, todos com o prefixo `data-squad:`. Alternativa: `claude --agent lider` (no plugin, `data-squad:lider`).

## Eval
```bash
python3 eval/run_eval.py                          # demo-pipeline (comparável com v1/v2)
python3 eval/run_eval.py --cenario dificil        # cenário difícil: separa versões e modelos
python3 eval/run_eval.py --score-only DIR [--cenario dificil]
python3 eval/run_eval.py --historico
```
O cenário `examples/demo-dificil` existe porque a demo original satura (v1 e v2 tiraram 99,5%). Ele tem armadilhas que só aparecem para quem perfila, mede impacto e testa de forma independente:
- join pedidos × itens que multiplica valor;
- horário de verão de São Paulo em 2018–2019 (abolido em 2019);
- CPF com dígito inválido;
- estornos negativos em dia sem pedido;
- consulta de BI que depende dos nomes e da unidade das colunas.

A versão sem correção tira 12%; uma solução de referência tira 100% nos itens de dados. O gabarito fica em `examples/GABARITO-dificil.md`.

## Adaptando
| Quer mudar… | Edite |
|---|---|
| Stack, gates, pastas, limites, orçamento | `.squad/project.md` (ou `/squad-init`) |
| Modelos por agente e dificuldade | `.squad/roteamento.json` |
| O que é bloqueado / marcadores de produção | `.squad/guardrails.json` |
| Quem escreve onde / pastas com LGPD | `.squad/ownership.json` |
| Preços | `.squad/finops/precos.json` |

## Limites
- Os hooks reduzem acidentes, mas não substituem credenciais de menor privilégio: dê ao Claude Code só credenciais de **dev**. O hook de posse cobre Write/Edit, não escritas via Bash.
- **Segredos:**
  - telemetria, guard e `squad.py` mascaram senhas da configuração, tokens e `chave = valor` antes de gravar;
  - os valores da configuração ficam registrados só por hash em `.git/squad-segredos.json`;
  - o mascaramento não alcança o que um agente imprime no próprio terminal; por isso os prompts proíbem comandos que mostram o valor.
- **Checkpoints git:** nunca commitam banco local, `.env`, state do Terraform nem arquivo de dados novo com CPF/e-mail. O aviso "NÃO COMMITADO" diz o que ficou de fora.
- **Como o guard reconhece produção:**
  - cada comando da linha é avaliado sozinho;
  - variáveis simples (`T=terraform; $T apply`) são expandidas;
  - o corpo de um heredoc gravado em arquivo é ignorado, mas um heredoc entregue a um shell é analisado;
  - o comando é bloqueado quando roda uma ferramenta de dados/infra **e** cita `prod`, `prd`, `production` ou `producao` como palavra inteira.
- O custo medido cobre só os subagentes; a sessão do líder não passa pelo `SubagentStop`.
- Sem ferramentas instaladas (terraform, checkov…), a verificação vira NÃO VERIFICADO.

## Estrutura
```
.claude-plugin/marketplace.json
install.py                      instalação em modo projeto (usa plugin/scripts/setup_projeto.py)
plugin/
├── .claude-plugin/plugin.json
├── agents/                     11 agentes
├── skills/                     squad, squad-init, squad-retomar, regras, perfilar, impacto, finops, documentar, qualidade
├── hooks/hooks.json            guard · ownership/LGPD · contract (log) · telemetry
├── scripts/hooks/              código dos hooks
├── scripts/bin/                squad.py (orquestração determinística), squad_git, squad_ledger, squad_finops, squad_report
├── scripts/setup_projeto.py    cria .squad/ no projeto (plugin e projeto)
└── template/.squad/            project.md, protocol.md, roteamento.json, guardrails.json, ownership.json, context/, quality/, finops/
eval/                           run_eval.py, fixtures/
examples/                       demo-pipeline/ (mesmos problemas da v1/v2), demo-dificil/, gabaritos
```
