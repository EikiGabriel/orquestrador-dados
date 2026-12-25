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
- **Transformação:** `dbt_project.yml`, `sqlmesh`, `sql/`, `models/`.
- **Orquestração:** `dags/`/`airflow`, `definitions.py` (Dagster), `@flow` (Prefect), `*.asl.json`, `databricks.yml`, cron, `schedule:` em CI.
  - Há orquestrador de verdade: `modo_eng_orquestracao: COMPLETO`.
  - Só cron, CI, manual ou nenhum: `LEVE` (o agente não entra; a varredura e a segurança cobrem).
- **Runner de testes:** precisa incluir `pasta_testes_adversariais`. Se não incluir, anote como pendência para o `eng-dados`.

## 2. Cheque as ferramentas
Rode `command -v` para: terraform, tflint, checkov, trivy, gitleaks, semgrep, sqlfluff, dbt, psql, bq, duckdb, sqlite3, airflow, dagster, infracost e python3.

## 3. Preencha `.squad/project.md`
Troque cada `<PREENCHER>`. Marque `(inferido)` no que não foi confirmado.

Gates com **comandos reais deste repo**, testados uma vez quando for seguro (leitura ou dev). Inclua:
- `data.test.adv`: só a suíte adversarial, ex.: `python3 -m pytest tests/adversarial -q`;
- `adv.exec_sql`: comando que executa em **dev** o SQL recebido pela entrada padrão, ex.: `sqlite3 dev.db`, `psql "$DEV_URL" -v ON_ERROR_STOP=1`, `duckdb dev.duckdb`. É o que aplica as mutações. Nunca aponte para produção: o script recusa comandos com marcador de produção.
- `data.query`: o mesmo, mas imprimindo o resultado (uma linha por registro), ex.: `sqlite3 dev.db`, `duckdb dev.duckdb -csv -noheader`. O `pos-build` usa para conferir que a entrega existe e não está vazia.
- `data.build`: **um** comando que reproduz toda a entrega num dev limpo.

Ferramenta ausente: deixe o comando e anote `(ferramenta ausente: instalar com ...)`.

Comandos sem variáveis de shell nem `VAR=valor comando` no começo: a permissão do Claude Code trata isso como comando novo a cada vez.

## 4. Proponha e aplique só com o ok do usuário
- **Marcadores de produção** específicos (projeto, conta, banco) em `.squad/guardrails.json`.
- **Posse:** estreitar `eng-infra` e `eng-dados` às pastas reais em `.squad/ownership.json`; `eng-orquestracao` = `pasta_dags`; `documentador` = `pasta_docs`; `testador-adversarial` = `pasta_testes_adversariais`.
- **Roteamento de modelos** (`.squad/roteamento.json`): mostre o padrão (opus para engenharia de dados, revisor, segurança e testador; sonnet para o resto) e pergunte se quer mudar.

## 5. Git
Sem repositório ou sem commit inicial: os checkpoints ficam desligados até haver um.

## 6. Devolva ao usuário
- resumo da stack;
- gates prontos × gates sem ferramenta;
- perguntas que só ele responde;
- próximo passo: "passe as regras de negócio com `/regras <texto ou arquivo>`". No plugin, os comandos são `/data-squad:regras` e `/data-squad:squad`.
