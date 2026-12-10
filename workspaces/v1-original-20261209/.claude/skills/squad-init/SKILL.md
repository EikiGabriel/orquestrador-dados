---
name: squad-init
description: Configura o squad para o projeto atual. Inspeciona o repositório, detecta stack (IaC, engine SQL, dialeto, orquestrador, transformação), checa ferramentas instaladas e preenche .squad/project.md com os comandos de verificação. Use quando o usuário pedir /squad-init ou ao instalar o squad num projeto novo.
argument-hint: "[observações sobre o projeto]"
disable-model-invocation: true
---

# Inicializar o squad neste projeto

Observações do usuário: $ARGUMENTS

1. **Mapeie o repositório** (Glob/Grep/Read, sem alterar nada):
   - IaC: `*.tf`, `terragrunt.hcl`, `Pulumi.*`, `cdk.json`, `serverless.yml`, Helm/K8s.
   - Cloud: providers no Terraform, SDKs no código.
   - Transformação: `dbt_project.yml`, `sqlmesh`, pastas `sql/`, `models/`, notebooks.
   - Engine/dialeto: `profiles.yml`, connection strings, imports (`bigquery`, `snowflake`, `psycopg`, `duckdb`, `pyspark`, `databricks`).
   - Orquestração: Airflow (`dags/`), Dagster, Prefect, Step Functions, cron, CI (`.github/workflows`, `.gitlab-ci.yml`).
   - Testes existentes e convenções de nomes.
2. **Cheque as ferramentas** com `command -v` para cada uma relevante: terraform, tflint, checkov, tfsec, trivy, gitleaks, semgrep, sqlfluff, dbt, psql, bq, snowsql, duckdb, python3. Anote versões das presentes.
3. **Preencha `.squad/project.md`**, substituindo os `<PREENCHER>`:
   - stack detectada (marque o que foi **inferido** com `(inferido)`);
   - ambientes, com o comando/alvo exato de **dev** e os marcadores de prod;
   - tabela de gates com **comandos reais que rodam neste repo**. Teste cada um uma vez quando for seguro (read-only/dev). Para ferramenta ausente, deixe o comando e marque `(ferramenta ausente: instalar com ...)`;
   - convenções observadas no código.
4. Se `.squad/guardrails.json` precisar de marcadores de prod específicos deste projeto (nomes de projeto/conta/banco de produção), adicione-os em `protected_env_markers`.
5. Devolva ao usuário:
   - resumo da stack;
   - gates prontos × gates sem ferramenta (com o comando de instalação);
   - perguntas que só ele responde (ex.: qual é o alvo de dev? existe sandbox de cloud?);
   - sugestão: "passe as regras de negócio com `/regras <texto ou arquivo>`".
