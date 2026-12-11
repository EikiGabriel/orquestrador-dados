# Histórico do Data Squad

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
