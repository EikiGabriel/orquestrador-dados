# Data Squad v5.1 (plugin do Claude Code)

Um time de 11 agentes especializados para projetos de **pipeline de dados** (infra + SQL + orquestração), feito para gastar menos tokens sem baixar o nível. A stack e os comandos ficam num perfil (`.squad/project.md`), não dentro dos agentes, então serve para qualquer projeto.

O histórico está no [CHANGELOG](CHANGELOG.md).
- **v4:** o que é mecânico virou script, cada agente só é chamado quando há motivo, e o modelo é escolhido pela dificuldade.
- **v5:** controles baratos que fecham as falhas medidas no desafio do repasse (v1 × v4.1):
  - varredura do repositório inteiro;
  - modos de falha no plano;
  - conferência do contrato e entrega não vazia antes das auditorias;
  - ingestão de regras "curiosa";
  - risco só com dono e prazo, e risco de negócio só com o seu aceite;
  - menos chamadas de testador, orquestração e documentador.

```
 você ─► líder (skill squad): triagem P/M/G                    squad.py inicio (+ VARREDURA do repo inteiro) / triagem
           │
 1. ENTENDER (M/G, paralelo)  regras-negocio (brief, perguntas A/B) · perfilador* · explorador*
 2. PLANO                     itens com dono · CONTRATO legível por script · MODOS DE FALHA com teste
                              · cada achado ALTA da varredura com dono          squad.py passo 2 valida (exit 4)
 3. CONSTRUIR (paralelo)      eng-dados · eng-infra · eng-orquestracao (só se há DAG)
 4. DEPOIS DO BUILD           squad.py pos-build ─► commit · conferência do contrato · entrega reproduzível e não vazia
                              (divergência ALTA: donos corrigem ANTES das auditorias, 1×) · delta
    AUDITAR POR DELTA         seguranca (confirma a varredura) · regras (AUDITAR, executa) · testador (só G + dinheiro)
                              squad.py adversarial ─► mutações por SCRIPT (geradas do contrato se não há mutacoes.json)
 5. REVISAR                   revisor: reexecuta gates, rubrica, veredito, tickets
 6. FIM DA ITERAÇÃO           squad.py fim-iteracao ─► ledger, orçamento, riscos, PRÓXIMO
                              (só ALTA/CRÍTICA reabre; MÉDIA/BAIXA vão para o backlog; máx. 2 iterações)
 7. ENCERRAR                  documentador (M/G, 1×, só o que mudou) · squad.py final (risco sem dono/prazo não fecha aprovado)

 * quando o gatilho se aplica. Antes de cada agente: squad.py modelo ─► haiku | sonnet | opus
 hooks: guard (comandos perigosos) · ownership + LGPD (quem escreve onde, sem CPF/e-mail) · contract (só registra) · telemetry · atividade (painel ao vivo)
```

## Painel ao vivo (v5.1)
Abre sozinho com `/regras`, `/squad`, `/squad-retomar` e `/painel`, e se encerra depois de 30 minutos sem nenhuma página aberta. Aberto assim, a caixinha "retomar o líder parado" vem desmarcada, porque o terminal do Claude Code está aberto. Para desligar: `- painel_automatico: nao` no `project.md`, ou a variável `SQUAD_PAINEL=nao`. Não abre em `claude -p` pelo kit, em CI nem em sessões na nuvem.

Para abrir à mão, num terminal à parte, na raiz do projeto:
```bash
python3 .squad/bin/squad_painel.py            # http://127.0.0.1:8765, ou a próxima porta livre
python3 .squad/bin/squad_painel.py --demo     # repete o run das multas no Databricks, sem custo
python3 .squad/bin/squad_painel.py --raiz <workspace do kit>   # run já terminado; use ▶ Replay
```
- **Sala do squad:** um cartão por agente, agrupados em Comando, Entender, Construir, Auditar e Fechar. Cada cartão mostra a missão que o líder passou, o que o agente está fazendo agora (lendo, escrevendo, rodando, chamando outro), a última fala dele, o modelo e o custo. Uma linha animada mostra quem chamou quem.
- **Linha do tempo:** falas, ações, delegações (com o prompt completo), respostas do humano e bloqueios dos hooks, com filtro por agente.
- **Missão do run:**
  - objetivo do projeto, tarefa, critérios de aceite e perguntas;
  - tickets da última revisão e relatórios;
  - etapas: Início → Entender → Plano → Build → Auditorias → Revisão → Encerramento.
- **📄 Documentos:** perfil do projeto, regras de negócio, contexto, cada relatório do run, o prompt de cada agente, o protocolo e os docs entregues. O documento aberto se atualiza quando o agente reescreve o arquivo.

- **Perguntas:** com a página visível, as perguntas do squad aparecem no topo, com botões e a opção recomendada. "Responder no terminal" devolve a pergunta; fechar a página também, depois de 3 minutos.
- **Falhas:** execução que falhou e imprimiu um link de um host de "Links do ambiente" vira alerta com o link, até a próxima do mesmo agente passar.
- **✓ Revisar entrega:** no fim do run, o resumo (`99-final.md`), os arquivos com o diff e o botão de PR. Ele pede confirmação, envia o branch com o seu git e cria o PR com o GitHub CLI (`gh`); sem o `gh`, abre a página do GitHub para terminar. Run não aprovado vira rascunho.

Os eventos vêm do hook `squad_atividade`, que grava em `.squad/painel/atividade.jsonl` (fora do git), com segredos e CPF/e-mail mascarados. O painel só escuta em 127.0.0.1. Ele lê `.squad/`, `docs/squad/` e o diff do branch do run; grava só em `.squad/painel/` e, ao criar o PR, no `estado.json` do run. A "fala" é o texto que o agente escreve entre uma ferramenta e outra, tirado do transcript; quando o transcript traz o raciocínio, ele também aparece.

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
| `regras-negocio` | Regras e glossário; ingestão "curiosa" (10 temas, perguntas A/B com opção recomendada); brief com CA; auditoria que executa as verificações | sonnet (INGERIR/BRIEF), opus (AUDITAR) | M/G; `/regras` |
| `perfilador-dados` | Mede o dado real em dev (nulos, duplicatas, fuso, horário de verão, CPF inválido), mascarado | sonnet (teto) | fonte nova ou perfil vencido |
| `explorador-impacto` | Linhagem e quebras de consumidor | sonnet (teto) | algo existente muda |
| `eng-infra` | IaC com menor privilégio e ACL explícita; nunca apply | sonnet | plano tem infra |
| `eng-dados` | SQL em camadas, código mínimo, um teste por CA | opus | plano tem dados |
| `eng-orquestracao` | DAG com data lógica, espera de arquivo, publicação no fim, fuso, retries | sonnet (teto) | só quando a tarefa cria ou altera DAG |
| `testador-adversarial` | Escreve 1× testes de caixa-preta e `mutacoes.json`; a execução é script | opus | só no G com dinheiro (`--dinheiro`) |
| `seguranca` | Confirma ou dispensa a varredura do repo inteiro; IAM, exposição, segredos, injeção, LGPD | opus (piso sonnet) | iteração 1; depois só com SEC aberto ou infra no diff |
| `revisor` | Reexecuta gates, rubrica, veredito, tickets | opus (piso sonnet) | sempre |
| `documentador` | Docs em `docs/squad/`, só o que mudou | sonnet (teto) | 1×, run M/G aprovado |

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
- **Teto:** documentador, perfilador, explorador e orquestração ficam em sonnet.
- **Por modo:** `regras-negocio` em sonnet para ingerir e fazer o brief, opus para auditar.

`squad.py modelo` imprime a escolha e registra no `estado.json`; o `final` lista os modelos usados.

## O que a v5 muda (a partir do desafio do repasse, v1 × v4.1)
Medido: v1 US$ 28,74 e 84,4%; v4.1 US$ 22,06 e 75,6% no avaliador ajustado. As duas acertaram 8/8 repasses.

| Falha medida | Quem teve | Controle da v5 |
|---|---|---|
| View do parceiro vazia ("só os repasses do dia") | v4.1 | `pos-build`: objeto de consumo vazio no dev vira ALTA **antes** das auditorias |
| Pagamento em dobro se a execução quebra no meio (RT-21) | v4.1 (achado só na iter. 2) | Tabela "Modos de falha" obrigatória no plano; publicação por data D com registro de execução; o revisor simula um modo de falha |
| Injeção de SQL e `now()` na DAG em código antigo | as duas | Varredura do repositório inteiro no `inicio`; cada ALTA precisa de dono no plano (`passo 2` barra) |
| "Fica para a segurança" | v1 | "Viu, vira ticket" em todos os agentes; o revisor confere |
| `data.build` não gera a entrega | as duas | `pos-build` roda o `data.build` num dev limpo e consulta cada objeto do contrato |
| eng-dados × eng-infra desalinhados | v1 (pegou cedo), v4.1 | Conferência automática do contrato (`entrega:` de cada engenheiro × contrato do plano) |
| Menos perguntas B | v4.1 | Ingestão com cobertura obrigatória de 10 temas e perguntas com opção recomendada |
| Riscos aceitos sem dono | v1 | `riscos: R-n>dono>prazo`: sem isso, não fecha como aprovado |
| Agente retomado acumulando contexto (US$ 16 em 2 agentes) | v1 | Regra explícita: agente novo a cada etapa |
| Testador, orquestração e documentador com pouco retorno | v4.1 (US$ 4,24) | Testador só no G com dinheiro (mutações-padrão do contrato por script); orquestração só com DAG; documentador 1× com o que mudou |

Estimativa do relatório para o repasse: **US$ 11–15**, com a meta de evitar a iteração 2. Ainda não foi medido: rode o kit, 2 vezes por cenário.

## Onde a v4 economizou (benchmark v1 × v2)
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
/finops estimar|registrar|squad <run>|ver · /qualidade [escape <bug>] · /painel
```
No plugin, todos com o prefixo `data-squad:`. Alternativa: `claude --agent lider` (no plugin, `data-squad:lider`).

## dbt
```bash
python3 .squad/bin/squad_dbt.py mapa                             # modelos, fontes, testes e exposures
python3 .squad/bin/squad_dbt.py impacto stg_vendas --coluna valor  # o que depende, até a página do Power BI
python3 .squad/bin/squad_dbt.py verificar                        # ref() e source() quebrados (gate dbt.check)
echo "SELECT COUNT(*) FROM fct_vendas" | python3 .squad/bin/squad_dbt.py consultar --target dev
```
Só `consultar` precisa do dbt instalado. A linhagem entre modelos vem dos `ref()` e `source()` escritos no código; nomes montados por macro ou variável não aparecem. A de coluna é por texto e serve para dizer o que conferir. Modelos de pacotes (`packages.yml`) não são lidos.

## Power BI
| Formato | O que o squad lê |
|---|---|
| `.pbip` (Power BI Desktop: Arquivo > Salvar como > Projeto do Power BI) | tudo, e pode escrever medidas |
| `.pbit` | tudo, só leitura |
| `.pbix` com `pip install pbixray` | tudo, só leitura |
| `.pbix` sem a biblioteca, ou ligado a um modelo publicado na nuvem | só as páginas e os campos que elas usam |

O `.pbix` leva uma cópia dos dados. O squad nunca abre as linhas nem commita esse arquivo; ainda assim, não o deixe num repositório público.

```bash
python3 .squad/bin/squad_powerbi.py mapa                                  # tabelas, origem e medidas
python3 .squad/bin/squad_powerbi.py impacto gold.fct_vendas --coluna valor  # medidas, páginas e visuais que dependem
python3 .squad/bin/squad_powerbi.py verificar                             # referências quebradas (gate bi.check)
```
Ele confere nomes, não o cálculo nem a sintaxe DAX: quem valida os valores é uma pessoa, no Power BI Desktop. A origem é reconhecida nos conectores com navegação (SQL Server, Databricks, Snowflake, BigQuery…), em consultas SQL nativas simples e em Direct Lake.

## Conferência final e memória de erros
```bash
python3 .squad/bin/squad.py conferencia --run <run> --iter 1   # gates, CA × teste e arquivos do plano, sem LLM
python3 .squad/bin/squad.py erro buscar "<mensagem de erro>"   # o que já deu errado aqui e o que resolveu
```
A conferência não julga a ideia nem compara valores: roda o que foi escrito para aquela tarefa. Teste fraco passa; quem avalia isso são as mutações e o revisor. Detalhes em `.squad/protocol.md` §2d e §2e.

## Aprovação do plano
Nos modos M e G, o squad mostra o plano com uma faixa de custo e espera o ok. O mínimo supõe aprovação de primeira; o máximo, uma 2ª rodada. A base é o histórico do projeto, quando a maioria dos agentes já rodou 2 vezes, ou o que o benchmark mediu por chamada na v4 e na v4.1. `aprovar_plano: nao` no `project.md` desliga; `sempre` inclui as tarefas pequenas.

## Testes
```bash
python3 -m unittest discover -s tests
```

## Eval
```bash
python3 eval/run_eval.py                          # demo-pipeline (comparável com v1/v2)
python3 eval/run_eval.py --cenario dificil        # cenário difícil: separa versões e modelos
python3 eval/run_eval.py --score-only DIR [--cenario dificil]
python3 eval/run_eval.py --historico
python3 eval/avaliar_repasse.py <projeto executado>   # desafio do repasse (examples/demo-repasse)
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
| Stack, gates (inclusive `data.build`, que reproduz toda a entrega, e `data.query`), pastas, limites, orçamento | `.squad/project.md` (ou `/squad-init`) |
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
- O gasto do run soma os agentes, os que foram interrompidos e a conversa do líder. Ficam fora a etapa `/regras`, que acontece antes do run, e a última mensagem do líder.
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
eval/                           run_eval.py, avaliar_repasse.py, fixtures/
examples/                       demo-pipeline/ (mesmos problemas da v1/v2), demo-dificil/, demo-repasse/ (ambiguidade + todos os agentes), gabaritos e respostas
```

## Desafio Databricks com o painel ao vivo
Prepara `examples/demo-databricks` numa pasta isolada, sem o gabarito, e abre o squad com o painel:

```
databricks auth login --host https://<workspace>.cloud.databricks.com --profile DEFAULT
python scripts/rodar_desafio_databricks.py --host https://<workspace>.cloud.databricks.com
```

Só nessa pasta, os agentes podem rodar `databricks bundle deploy` e `bundle run` sem pedir. Apagar, compartilhar e mexer em segredo continuam bloqueados.
