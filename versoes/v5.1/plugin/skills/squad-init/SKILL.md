---
name: squad-init
description: Configura o squad no projeto atual. Cria .squad/ (no plugin), inspeciona o repositório, detecta a stack (IaC, engine SQL, dialeto, orquestrador, transformação), checa as ferramentas instaladas e preenche .squad/project.md com os comandos de verificação. Use quando o usuário pedir /squad-init ou ao instalar o squad num projeto novo.
argument-hint: "[observações sobre o projeto]"
disable-model-invocation: true
---

# Inicializar o squad neste projeto

Observações do usuário: $ARGUMENTS

Rode numa sessão normal, não como `lider`: o líder só escreve em `.squad/runs/`.

## 0. Estrutura
Plugin: rode `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/setup_projeto.py" .`. Ele:
- cria `.squad/` sem sobrescrever contexto, regras, perfis, runs ou `project.md`;
- copia os scripts para `.squad/bin/`;
- grava as permissões de negação em `.claude/settings.json`, com backup.

Se o projeto já tem `.squad/` de uma versão antiga, acrescente `--atualizar-config` só com o ok do usuário: isso troca `guardrails.json`, `ownership.json` e `roteamento.json` e guarda um `.bak` de cada.

Instalado por `install.py` (modo projeto): pule este passo.

## 1. Mapeie o repositório
Use Glob, Grep e Read, sem alterar nada.

- **IaC:** `*.tf`, `terragrunt.hcl`, `Pulumi.*`, `cdk.json`, Helm/K8s.
- **Engine e dialeto:** `profiles.yml`, connection strings, imports (`bigquery`, `snowflake`, `psycopg`, `duckdb`, `sqlite3`, `pyspark`).
- **Transformação:** `dbt_project.yml`, `sqlmesh`, `sql/`, `models/`. Com dbt, rode `python3 .squad/bin/squad_dbt.py mapa` e `verificar`, e veja os **nomes** dos targets (`grep -nE "^\s+(target|type|schema|dataset):" profiles.yml`; nunca imprima o arquivo inteiro, que pode ter senha). O `profiles.yml` pode estar em `~/.dbt/`: aí pergunte o nome do target de dev.
- **Orquestração:** `dags/`/`airflow`, `definitions.py` (Dagster), `@flow` (Prefect), `*.asl.json`, `databricks.yml`, cron, `schedule:` em CI.
  - Há orquestrador de verdade: `modo_eng_orquestracao: COMPLETO`.
  - Só cron, CI, manual ou nenhum: `LEVE` (o agente não entra; a varredura e a segurança cobrem).
- **Runner de testes:** precisa incluir `pasta_testes_adversariais`. Se não incluir, anote como pendência para o `eng-dados`.
- **BI:** `*.SemanticModel`, `*.Dataset`, `*.Report` ou `*.pbip` (Power BI em texto), `*.pbix` (binário), `*.lkml`, `*.lvdash.json`, pastas `bi/`, `powerbi/`, `dashboards/`. Com projeto do Power BI, rode `python3 .squad/bin/squad_powerbi.py mapa`.

## 2. Pergunte o que o repositório não diz
Uma chamada só da ferramenta AskUserQuestion, com até 4 perguntas. O que você achou no passo 1 vira a opção recomendada, primeira da lista e com `(Recomendado)` no label. **Não pergunte o que já está claro no repositório.**

1. **Ferramentas** (`multiSelect`): quais o projeto usa além das que você achou. Ex.: Airflow, Databricks, dbt, Power BI.
2. **Consumidores:** quem lê os dados e não pode quebrar. Ex.: relatório do Power BI, outro time, sistema externo, ninguém ainda.
3. **Produção:** existe ambiente de produção? Como ele se chama (projeto, conta, banco, catálogo)?
4. **Links:** endereço do Airflow, do Databricks ou do Power BI para virar botão no painel. A pergunta diz para colar os endereços em "Outra resposta". Opções: `Só o repositório` (se o `origin` do git for uma página web) e `Coloco depois` (na seção "Links do ambiente" do `project.md`); sem `origin`, `Coloco depois` e `Não uso ferramenta web`.

Só pergunte pelo que se aplica: sem orquestrador nem ferramenta web, não há link para pedir. Nunca peça senha, token ou string de conexão com senha. Sem a ferramenta (execução não assistida), siga com o que achou, marque `(inferido)` e liste as perguntas no fim.

O que cada resposta muda:
- **Airflow e parecidos:** `orquestrador`, `modo_eng_orquestracao: COMPLETO`, `pasta_dags` e o gate `orq.validate`. Se não há DAG no repositório, pergunte onde elas ficam.
- **dbt:** `Transformação: dbt` e os gates abaixo, com o target de **dev** explícito em todos (troque `dev` pelo nome real; em subpasta, acrescente `--project-dir <pasta>` aos comandos do dbt):
  - `data.build`: `dbt build --target dev`; com seeds ou incrementais, `dbt build --full-refresh --target dev`;
  - `data.test`: `dbt test --target dev`; `data.test.adv`: `dbt test --select path:tests/adversarial --target dev`;
  - `data.query`: `python3 .squad/bin/squad_dbt.py consultar --target dev`;
  - `dbt.check`: `python3 .squad/bin/squad_dbt.py verificar`;
  - `adv.exec_sql`: o dbt não executa SQL avulso de escrita. Use o cliente do banco (`duckdb`, `psql`, `bq query`…), se houver, ou deixe sem o gate: as mutações ficam NÃO VERIFICADO.

  O dbt costuma ficar num ambiente virtual: se `dbt` não está no PATH, a pessoa precisa ativar o ambiente antes de abrir o Claude Code. Os marcadores de produção incluem os outros targets do `profiles.yml`.
- **Power BI:** `ferramenta_bi: powerbi`, `pasta_bi` e, se há algum desses arquivos, o gate `bi.check`. `.pbix`: o squad lê as páginas; para ler também as medidas e a origem, falta a biblioteca `python3 -m pip install pbixray` (proponha, com o ok do usuário). Avise que o `.pbix` leva os dados junto: sugira `*.pbix` no `.gitignore` se o repositório for compartilhado. Para o squad **escrever** medidas, o relatório precisa ser salvo como projeto (Power BI Desktop: Arquivo > Salvar como > `.pbip`). Nada no repositório: registre como consumidor que o squad não enxerga.
- **Consumidores:** `Consumidores dos dados` no `project.md`.
- **Produção:** linha `prod` da tabela de ambientes e proposta de marcador no passo 5.
- **Links:** seção "Links do ambiente", uma linha `- Rótulo: https://…` por link. Apague as linhas de exemplo que sobrarem.

## 3. Cheque as ferramentas instaladas
Rode `command -v` para: terraform, tflint, checkov, trivy, gitleaks, semgrep, sqlfluff, dbt, psql, bq, duckdb, sqlite3, airflow, dagster, infracost e python3.

## 4. Preencha `.squad/project.md`
Troque cada `<PREENCHER>`. Marque `(inferido)` no que não foi confirmado.

Gates com **comandos reais deste repo**, testados uma vez quando for seguro (leitura ou dev). Inclua:
- `data.test.adv`: só a suíte adversarial, ex.: `python3 -m pytest tests/adversarial -q`;
- `adv.exec_sql`: comando que executa em **dev** o SQL recebido pela entrada padrão, ex.: `sqlite3 dev.db`, `psql "$DEV_URL" -v ON_ERROR_STOP=1`, `duckdb dev.duckdb`. É o que aplica as mutações. Nunca aponte para produção: o script recusa comandos com marcador de produção.
- `data.query`: o mesmo, mas imprimindo o resultado (uma linha por registro), ex.: `sqlite3 dev.db`, `duckdb dev.duckdb -csv -noheader`. O `pos-build` usa para conferir que a entrega existe e não está vazia.
- `data.build`: **um** comando que reproduz toda a entrega num dev limpo.

Ferramenta ausente: deixe o comando e anote `(ferramenta ausente: instalar com ...)`.

Comandos sem variáveis de shell nem `VAR=valor comando` no começo: a permissão do Claude Code trata isso como comando novo a cada vez.

## 5. Proponha e aplique só com o ok do usuário
- **Marcadores de produção** específicos (projeto, conta, banco) em `.squad/guardrails.json`.
- **Posse:** estreitar `eng-infra` e `eng-dados` às pastas reais em `.squad/ownership.json`; `eng-orquestracao` = `pasta_dags`; `documentador` = `pasta_docs`; `testador-adversarial` = `pasta_testes_adversariais`.
- **Roteamento de modelos** (`.squad/roteamento.json`): mostre o padrão (opus para engenharia de dados, revisor, segurança e testador; sonnet para o resto) e pergunte se quer mudar.

## 6. Git
Sem repositório ou sem commit inicial: os checkpoints ficam desligados até haver um.

## 7. Devolva ao usuário
- resumo da stack;
- gates prontos × gates sem ferramenta;
- o que as respostas dele mudaram e o que ainda falta responder;
- que, nas tarefas médias e grandes, o squad mostra o plano com o custo estimado e espera o ok (`aprovar_plano` no `project.md`);
- próximo passo: guarde a configuração (`git add .claude .squad .gitignore` e `git commit`) e "passe as regras de negócio com `/regras <texto ou arquivo>`". No plugin, os comandos são `/data-squad:regras` e `/data-squad:squad`.
