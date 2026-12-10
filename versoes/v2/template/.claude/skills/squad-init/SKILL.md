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
   - Orquestração: Airflow/Composer/MWAA (`dags/`, `airflow.cfg`, imports `airflow`), Dagster (`definitions.py`, `dagster.yaml`), Prefect (`prefect.yaml`, `@flow`), Step Functions (`*.asl.json`), Databricks Workflows (`databricks.yml`), dbt Cloud; ou só cron (`crontab`, `*.cron`), CI agendado (`schedule:` em `.github/workflows`, `.gitlab-ci.yml`) ou execução manual.
     → Defina `modo_eng_orquestracao`: **COMPLETO** se houver orquestrador de verdade; **LEVE** para cron, CI agendado, manual ou nenhum. Preencha `pasta_dags` e os gates `orq.*` só em COMPLETO.
   - Runner de testes: confirme que ele inclui a pasta `pasta_testes_adversariais` (glob recursivo). Se não incluir, registre como pendência para o `eng-dados` na primeira tarefa.
   - FinOps: engine com dry-run de custo (BigQuery) ou EXPLAIN; `infracost` instalado? Preencha `finops.estimate` se houver.
   - Testes existentes e convenções de nomes.
2. **Cheque as ferramentas** com `command -v` para cada uma relevante: terraform, tflint, checkov, tfsec, trivy, gitleaks, semgrep, sqlfluff, dbt, psql, bq, snowsql, duckdb, airflow, dagster, prefect, infracost, python3. Anote versões das presentes.
3. **Preencha `.squad/project.md`**, substituindo os `<PREENCHER>`:
   - stack detectada (marque o que foi **inferido** com `(inferido)`);
   - ambientes, com o comando/alvo exato de **dev** e os marcadores de prod;
   - tabela de gates com **comandos reais que rodam neste repo**. Teste cada um uma vez quando for seguro (read-only/dev). Para ferramenta ausente, deixe o comando e marque `(ferramenta ausente: instalar com ...)`;
   - convenções observadas no código.
4. Se `.squad/guardrails.json` precisar de marcadores de prod específicos deste projeto (nomes de projeto/conta/banco de produção), **proponha** a lista ao usuário. O arquivo é protegido pelo hook de posse, então só é alterado na sessão principal, com o ok dele.
5. **Posse de arquivos**: proponha ajustar `.squad/ownership.json` às pastas reais e aplique só com o ok do usuário:
   - estreitar `eng-infra` e `eng-dados` (ex.: `["infra/**", ".squad/runs/**"]` e `["sql/**", "models/**", "tests/**", "scripts/**", ".squad/runs/**"]`);
   - `eng-orquestracao` = `pasta_dags` (e tirar essa pasta dos engenheiros);
   - `documentador` = `pasta_docs`; `testador-adversarial` = `pasta_testes_adversariais` (e mantê-las em `nao_escrever` dos engenheiros).
6. **Git**: se o projeto não for um repositório git, ou não tiver commits, avise que os checkpoints por iteração ficam desligados até haver um commit inicial.
7. Devolva ao usuário:
   - resumo da stack;
   - gates prontos × gates sem ferramenta (com o comando de instalação);
   - perguntas que só ele responde (ex.: qual é o alvo de dev? existe sandbox de cloud?);
   - sugestão: "passe as regras de negócio com `/regras <texto ou arquivo>`".
