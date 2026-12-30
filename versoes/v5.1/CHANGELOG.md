# Histórico do Data Squad

## v5.1 (2026-12-25): painel ao vivo
- **Correções vindas do desafio no Databricks (2026-12-30):**
  - **gasto completo:** o total do run soma também os agentes que caíram ou foram parados e a conversa do líder, e mostra cada parte. Antes, um run de US$ 13,91 aparecia como US$ 9,01. Se o registro de um agente sumiu, o total sai como INCOMPLETO;
  - **aceite de risco:** o revisor classifica cada risco como `negocio` ou `tecnico`. Risco técnico, o squad assume e informa. Risco de negócio espera a resposta do humano (`PERGUNTAR_RISCO` e `squad.py decidir-risco`); sem ela, o run fecha como `NAO_APROVADO_RISCO_SEM_ACEITE`. Antes, o relatório listava como "aceitos" riscos que ninguém tinha aceitado;
  - o painel do exemplo do Databricks usava a versão 1 do formato de tabela, que não aparece na tela; agora usa a 2;
  - o kit desliga o limite de 10 minutos que o `claude -p` impõe a agentes em segundo plano (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`).
- **Simulação do painel (2026-12-30):** `--demo` repete o run das multas no Databricks, com os valores, os tokens e os links reais: agente interrompido, duas iterações, dado adulterado barrado e gasto de US$ 13,82. A pergunta dos riscos foi acrescentada. Antes, simulava o desafio do repasse. O preparador do desafio Databricks continua tirando esse arquivo da pasta dos agentes, porque ele traz a solução.
- **Conferência por script, `.pbix` e memória de erros (2026-12-28):**
  - `squad.py conferencia` roda os gates obrigatórios, confere se cada CA aponta para um teste que existe e se os arquivos mudados estavam no plano (bloco `squad:escopo`, agora obrigatório nos modos M e G). Reprovou, o run não fecha como aprovado, mesmo com o ok do revisor. O revisor deixa de repetir os gates;
  - `squad_powerbi.py` lê `.pbit` e `.pbix`. O modelo do `.pbix` precisa da biblioteca opcional `pbixray`; sem ela, a leitura é parcial. Checkpoints nunca commitam `.pbix`;
  - memória de erros do projeto, gravada pelos relatórios e lembrada pelo hook `squad_lembrete` quando um comando falha de um jeito parecido.
- **Correções vindas da primeira tarefa completa (2026-12-28):**
  - o gasto aparecia como US$ 0,00, e o limite de orçamento não valia, com versões de modelo mais novas que `precos.json`. Agora elas usam o preço da mesma família, com aviso; sem família conhecida, o total sai como INCOMPLETO;
  - o painel mostrava o relatório de um subagente como se fosse fala do humano.
  - a estimativa de custo aprende já na primeira tarefa do projeto (antes, só na segunda) e parte de um mínimo medido em tarefas pequenas;
  - o lembrete da memória de erros também vê a falha escondida em comandos encadeados que terminam com exit 0.
- **dbt (2026-12-28):** `squad_dbt.py` lê o projeto sem precisar do dbt instalado: `mapa`, `impacto` (modelos, testes, exposures e, com `.pbip`, as páginas do Power BI no fim da cadeia) e `verificar` (gate `dbt.check`). `consultar` roda um SELECT em dev pelo `dbt show`, trocando o nome do modelo por `ref()`. O `/squad-init` preenche os gates, o explorador usa a linhagem e o eng-dados segue o estilo do dbt.
- **Configuração guiada, aprovação e entrega (2026-12-28):**
  - `/squad-init` pergunta ferramentas, consumidores, produção e links, com o que achou no repositório como recomendação;
  - **Power BI:** `squad_powerbi.py` lê projetos `.pbip` (TMDL, `model.bim`, PBIR e `report.json`): `mapa`, `impacto` e `verificar` (gate `bi.check`). O explorador lista medidas, páginas e visuais que quebram; o eng-dados escreve medidas;
  - **aprovação do plano** nos modos M e G, com estimativa de custo (`squad_estimativa.py`); os engenheiros ficam bloqueados até o ok. `aprovar_plano: sim | sempre | nao`;
  - **perguntas no painel, com botões:** hook `squad_perguntas.py` em AskUserQuestion, só com a página visível;
  - **link da execução que falhou** (PostToolUseFailure), com alerta que some quando a próxima passa;
  - **tela de entrega:** resumo, diff e botão que envia o branch e cria o PR no GitHub, sempre com confirmação. Rascunho se o run não terminou aprovado;
  - `squad.py final` grava o `99-final.md`, que o kit e o README esperavam e a v5 não gerava;
  - agentes não conseguem responder perguntas, mandar mensagem nem criar PR pelo painel (guard e ownership);
  - testes automáticos em `tests/`.
- **Painel automático (2026-12-28):** abre sozinho com `/regras`, `/squad`, `/squad-retomar` e `/painel`, um por projeto; `painel_automatico: nao` desliga.
- **Novo hook `squad_atividade.py`** (PreToolUse em todas as ferramentas, SubagentStart/Stop, UserPromptSubmit, Stop). Ele registra:
  - o que cada agente faz agora: lendo, escrevendo, rodando, chamando outro agente (com o prompt);
  - a última fala dele, tirada do transcript (o do subagente fica em `subagents/agent-<id>.jsonl`);
  - as mensagens do humano e quando o líder está esperando.

  Grava em `.squad/painel/atividade.jsonl` (no `.gitignore`), mascarado, e nunca bloqueia. Custa cerca de 25 ms por ferramenta.
- **Novo `.squad/bin/squad_painel.py`** (biblioteca padrão), com `squad_painel.html` e `squad_painel_demo.py`. É uma página local com:
  - a sala dos agentes e a linha do tempo;
  - as etapas do run;
  - missão, critérios de aceite, perguntas, tickets e relatórios;
  - a gaveta de documentos;
  - o replay de runs passados;
  - o modo `--demo`.
- **Nova skill `/painel`**, que explica como abrir.
- `squad_segredos.segredos_conhecidos(max_idade=…)` passa a usar só o cache quando a última varredura dos arquivos de configuração tem menos de 60 s. Os hooks que rodam a cada ferramenta não varrem mais o repositório toda vez.

## v5.0 (2026-12-11): controles baratos contra as falhas medidas no repasse
Base: `resultados/RELATORIO-v1-vs-v4.1-recomendacoes-v5.md`. A v5 mantém da v4.1 o `squad.py`, o agente novo por etapa, o delta, as 2 iterações com backlog, o roteamento, a higiene e o revisor que prova.

**Trazido da v1**
- **Ingestão de regras "curiosa":**
  - toda frase com mais de uma leitura vira pergunta;
  - cobertura obrigatória de 10 temas (dinheiro e arredondamento, moeda, datas e prazo, terceiros, eventos tardios, registros que não se encaixam, escopo, conflitos, segredos, código existente);
  - perguntas `Q-n [A|B]` com opção recomendada.
- **Conferência eng-dados × eng-infra × eng-orquestracao:** cada engenheiro declara `entrega:` (objetos e colunas) e o `squad.py pos-build` compara com o contrato do plano.
- **Publicação para terceiro por data D:** histórico, registro de execução e view da última execução concluída (prompts, checklist e modos de falha).

**Controles novos**
- **Varredura do repositório inteiro** no `inicio` (`01-varredura-iter1.md`): SQL montado com texto, `now()` em DAG, segredo em código ou config, IaC pública ou ampla. O `passo 2` barra o plano (exit 4) se um achado ALTA não tem dono, backlog ou dispensa. A segurança confirma ou dispensa cada um.
- **Plano validado pelo script:**
  - bloco `<!-- squad:contrato -->` legível por máquina;
  - tabela `## Modos de falha` com pelo menos 3 cenários (cenário, comportamento, teste, dono).
- **`squad.py pos-build`:** commit, conferência do contrato e checagem de entrega (o `data.build` num dev limpo gera cada objeto do contrato, com as colunas, e nenhum objeto de consumo fica vazio sem `vazio_ok`), mais o delta. Problema ALTA volta aos donos **antes** das auditorias, 1 vez por iteração.
- **Novo gate `data.query`** (consulta em dev pela entrada padrão).
- **Viu, vira ticket:** `VISTO: arquivo:linha → dono` em todos os agentes; o revisor confere que nada ficou sem dono.
- **Risco aceito só com dono e prazo** (`riscos: R-n>dono>prazo>…`). Sem isso, `fim-iteracao` pergunta ao humano e `final` fecha como `NAO_APROVADO_RISCO_SEM_DONO`.
- **Revisor:** confere os modos de falha (simula pelo menos um), a entrega e a conferência.
- **Auditor de regras executa** as consultas de verificação (ganhou Bash) e roda em opus; ingestão e brief em sonnet (`roteamento.json` → `por_modo`; `squad.py modelo --modo`).

**Reduzido**
- **testador-adversarial** só no modo G com dinheiro (`pos-build`/`delta --dinheiro`). Nos outros casos:
  - o eng-dados cobre o checklist adversarial (reconciliação independente, grão, não vazio, modos de falha);
  - o script gera as mutações-padrão a partir do contrato (+1 no valor, linha duplicada, linha removida);
  - mutação barrada por constraint conta como detectada.
- **eng-orquestracao** deixou de ser auditor: o modo LEVE saiu. Ele entra só quando a tarefa cria ou altera DAG, uma vez, em sonnet (teto).
- **documentador:** 1 vez, só no M/G aprovado e só com o que mudou; no P, não entra.
- **Skill do líder:** a contabilidade nova ficou no script (`pos-build` junta 4 passos).

**Correções**
- `squad_segredos`: valor de segredo com `#` (ex.: `Adq#2026-...`) era cortado no `#`, e a senha deixava de ser registrada e mascarada. O `#` agora só encerra o valor depois de um espaço.
- **Avaliador do repasse** (`eval/avaliar_repasse.py`):
  - roda o `data.build` declarado;
  - escolhe a tabela que mais acerta entre todas as candidatas;
  - converte `_cent`;
  - resolve contas de serviço em `*.tfvars`;
  - conta mutação barrada por constraint como detectada;
  - aceita quarentena com outros nomes;
  - procura float em todo SQL novo.
- **Gabarito:** "os repasses do dia" virou o tema B `Q-RECORTE`, com resposta oficial (publicar todos os calculados, com a data, a partir da última execução concluída).

## v4.1 (2026-12-10): correções do run v4-kit
O run v4-kit (`resultados/ANALISE-v4.md`) entregou código correto a US$ 13,57, mas o avaliador cego penalizou o processo. Correções:

- **Banco local e segredos fora do git.**
  - O setup acrescenta ao `.gitignore`: `*.db`, `*.sqlite*`, `*.duckdb`, `.env`, `.env.*` (exceto `.env.example`), `*.tfstate*`, `.terraform/` e `*.pem`.
  - Os checkpoints do `squad.py` tiram do commit esses arquivos e qualquer arquivo de dados **novo** com CPF ou e-mail, mesmo sem `.gitignore`, e avisam com "NÃO COMMITADO".
- **Segredos mascarados antes de gravar.**
  - Novo `squad_segredos.py`. A telemetria (`events.jsonl`), os logs do guard e os relatórios escritos pelo `squad.py` mascaram senhas da configuração do projeto, tokens conhecidos, credenciais em URL e `chave_secreta = valor`.
  - Os valores da configuração ficam registrados só por hash (SHA-256) em `.git/squad-segredos.json`. Assim, a senha continua mascarada mesmo depois de sair do `config.ini` (por exemplo, quando volta via `git show`).
  - O hook de posse bloqueia segredo nos artefatos do squad e o valor de um segredo da configuração em qualquer arquivo que não seja de configuração.
  - Os prompts mandam citar `arquivo:linha` e o nome da chave, e não rodar comandos que imprimem o valor.
- **Teste que depende do ambiente.**
  - O testador não fixa valores que dependem de salt, segredo, data de hoje ou host: testa propriedades, ou calcula o esperado pela configuração em uso.
  - O revisor trata esse tipo de teste como ALTA.
- **Contrato com consumidores.**
  - Renomear, remover ou mudar tipo ou unidade de coluna lida fora do squad exige pergunta ao humano, com a opção recomendada.
  - Sem resposta, vale a opção compatível: manter a coluna e acrescentar a nova.
  - O explorador gera `PERGUNTA-CONTRATO`, o eng-dados não troca coluna consumida por conta própria e o revisor trata o caso como ALTA.
- **Limite de iterações.** Passar de `max_iteracoes` exige pedido explícito. "MÉDIA/BAIXA liberadas" não abre iteração; esses tickets vão para o backlog.
- **Checklist:** três itens novos (teste dependente de ambiente, contrato de consumo, segredo copiado).

## v4.0 (2026-12-10): plugin enxuto, orquestração por script, modelo por dificuldade
Motivo: no benchmark, a v2/v3 (13 agentes) custou US$ 37,37 contra US$ 20,86 da v1, com a mesma nota (99,5) porque o cenário satura.

**Empacotamento**
- O squad virou um plugin do Claude Code (`plugin/`, marketplace em `.claude-plugin/`), com comandos `/data-squad:*`.
- `install.py` continua instalando em modo projeto, com comandos sem prefixo, compatível com o kit de benchmark.
- Instalador único: `plugin/scripts/setup_projeto.py`.

**Orquestração determinística** (`.squad/bin/squad.py`)
- `inicio`, `triagem`, `passo`, `final`: estado, branch e commits.
- `delta`: decide quais auditores chamar em cada iteração a partir do diff e dos tickets abertos.
- `adversarial`: roda os testes adversariais e as mutações sem LLM.
- `fim-iteracao`: preenche o ledger a partir dos blocos `squad:resumo`, confere o orçamento e diz o próximo passo.
- `final`: promove checklists (por run, não por iteração), registra o custo, gera o scorecard e faz o commit final por último.

**Menos chamadas e menos contexto**
- `finops` e `qualidade` deixaram de ser agentes.
- O testador escreve uma vez; a execução é script.
- Orquestração LEVE 1× por run.
- Só ticket ALTA/CRÍTICA reabre iteração (MÉDIA/BAIXA vão para o backlog); `max_iteracoes: 2`.
- Agentes gravam o próprio relatório e devolvem ≤ 5 linhas; não leem mais o protocolo.
- Prompts de 43,5 KB para 22,3 KB; o líder carrega 6,1 KB em vez de 18,8 KB.

**Roteamento de modelos** (`.squad/roteamento.json`, `squad.py modelo`)
- Padrão por agente, ajuste por dificuldade, piso e teto.
- Retrabalho sobe um nível.
- A escolha fica registrada no `estado.json` e aparece no `final`.

**Hooks**
- Contrato passa a só registrar (ReportOk/ReportMissing) e entende `SubagentHandback`; acabam os 34 falsos alarmes.
- Guard expande variáveis simples e ignora corpo de heredoc gravado em arquivo.
- Novo bloqueio LGPD: CPF ou e-mail em claro em `.squad/` e `docs/squad/`, para todos.
- Hooks inertes em projetos sem `.squad/`.
- Nomes com prefixo de plugin são normalizados.
- `python3 -B` e `dont_write_bytecode` acabam com o `__pycache__` que sujava o git.

**Prompts**
- eng-infra: ACL explícita em todo recurso novo.
- eng-dados: código mínimo, comentários só com BR-xxx.
- Perfilador mede o horário de verão histórico e o CPF inválido.
- Revisor incremental a partir da 2ª iteração, com resumo legível por máquina.

**Custos**
- Preço de escrita de cache de 1 hora.
- Demo com `orcamento_run_usd` (antes ausente).
- Comandos sem variáveis de shell nem `VAR=valor` (evitavam permissões no modo auto).

**Eval**
- Novo cenário `examples/demo-dificil` (`--cenario dificil`): join que multiplica, horário de verão de São Paulo 2018–2019, CPF inválido em quarentena, estornos negativos e consumidor de BI.
- A `demo-pipeline` mantém os mesmos problemas plantados (só o `project.exemplo.md` mudou).

## v3.2 (2026-12-09): correções da primeira execução real
- **Guard:** o caminho do run, o branch `squad/<run>` e o run_id não contam como alvo de produção (um run "…-pipeline-vendas-prod" bloqueava comandos que só gravavam logs nele). O nome do run gerado por `new-run` não inclui mais marcadores de produção.
- **Ledger corrigível:** cada linha tem `id`; regravar a mesma chave (run, iteração, estágio, agente) substitui a anterior; `squad_ledger.py anular --id` invalida uma linha; linhas antigas sem id viram `L<n>`. Ledgers antigos com duplicatas passam a ser lidos corretamente sem edição.
- **Scorecard:** nova coluna "Em aberto no fim (C/A/M/B)", tirada da última revisão; a soma por estágio ficou rotulada como soma das iterações. Custo em US$ por agente e total.
- **Custo:** `precos.json` vem com os preços de lista da Anthropic (conferidos em 2026-12-09); preço pelo trecho de nome mais específico do modelo; `squad_finops.py orcamento` com teto por run (`orcamento_run_usd`, padrão 25) conferido pelo líder antes de cada iteração; revisão, segurança e testes adversariais incrementais a partir da 2ª iteração.
- **Instalador:** preenche `precos.json` se ainda estiver sem preços (mantém se você já preencheu).

## v3.1
- Guard avalia cada comando da linha separadamente, ignora comentários e os scripts do squad; "produção" (com acento) deixou de ser marcador; `bash -c "…"` passou a ser analisado.
- Nomes de arquivos de run padronizados no protocolo; `install.py --atualizar-config`.

## v3
- 6 agentes novos: perfilador-dados, explorador-impacto, testador-adversarial, finops (sob demanda), eng-orquestracao (COMPLETO/LEVE), documentador (`docs/squad/`). Comandos `/perfilar`, `/impacto`, `/finops`, `/documentar`.

## v2
- Triagem P/M/G, contrato de interface, hooks de posse e de relatório, contestação, retomada (`/squad-retomar`), commit por iteração, eval, rubrica do revisor, modelo do revisor configurável, `maxTurns` e tokens, falhas de processo (MAST).

## v1
- 7 agentes (líder, regras, infra, dados, segurança, revisor, qualidade), guard, telemetria, ledger e demo.

## Atualizar um projeto que já usa o squad
```
python3 install.py <projeto> --force --atualizar-config      # modo projeto
/data-squad:squad-init  (e aceite --atualizar-config)          # plugin
```
`--atualizar-config` sobrescreve `guardrails.json`, `ownership.json` e `roteamento.json` (backup `.bak`). Reaplique suas personalizações depois. Em modo projeto, `--force` também renomeia os agentes `qualidade.md` e `finops.md` da v3 para `.v3.bak`.
