# Perfil do projeto

> Preenchido por `/squad-init` e revisado por um humano. Os agentes executam **exatamente** os comandos daqui.
> Troque cada `<PREENCHER>`. Marque com `(inferido)` o que não foi confirmado.

## Visão geral
- Nome do projeto: <PREENCHER>
- Objetivo do pipeline: <PREENCHER: ex.: ingerir pedidos do ERP e publicar vendas diárias para o BI>
- Consumidores dos dados: <PREENCHER>

## Stack
| Camada | Tecnologia | Onde fica no repo |
|--------|------------|-------------------|
| Cloud | <PREENCHER: GCP / AWS / Azure / on-prem> | |
| IaC | <PREENCHER: Terraform / Pulumi / CDK / nenhum> | <ex.: infra/> |
| Armazenamento bruto | <PREENCHER: GCS / S3 / ADLS / banco> | |
| Engine SQL | <PREENCHER: BigQuery / Snowflake / Postgres / Databricks / DuckDB> | |
| Dialeto SQL | <PREENCHER> | |
| Transformação | <PREENCHER: dbt / SQL puro / Spark / SQLMesh> | <ex.: models/ ou sql/> |
| Orquestração | <PREENCHER: Airflow / Dagster / Prefect / cron / nenhum> | |
| CI | <PREENCHER> | |

## Ambientes
| Ambiente | Como apontar para ele | Agentes podem executar? |
|----------|-----------------------|-------------------------|
| dev | <PREENCHER: ex.: --target dev / projeto gcp-dev / arquivo dev.db> | **Sim** |
| prod | <PREENCHER> | **Nunca** |

## Gates de verificação
Cada agente roda os gates da sua área. `obrigatório = sim` reprova a iteração se falhar ou não rodar sem justificativa.

| Gate | Comando | Dono | Obrigatório |
|------|---------|------|-------------|
| infra.format | <PREENCHER: ex.: terraform -chdir=infra fmt -check -recursive> | eng-infra | sim |
| infra.validate | <PREENCHER: ex.: terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate> | eng-infra | sim |
| infra.lint | <PREENCHER: ex.: tflint --chdir=infra> | eng-infra | não |
| infra.plan | <PREENCHER: ex.: terraform -chdir=infra plan -var-file=env/dev.tfvars -input=false> | eng-infra | não |
| data.lint | <PREENCHER: ex.: sqlfluff lint sql/ --dialect bigquery> | eng-dados | não |
| data.build | <PREENCHER: ex.: dbt build --target dev> | eng-dados | sim |
| data.test | <PREENCHER: ex.: dbt test --target dev> | eng-dados | sim |
| sec.iac | <PREENCHER: ex.: checkov -d infra --quiet --compact> | seguranca | não |
| sec.secrets | <PREENCHER: ex.: gitleaks detect --no-banner --redact> | seguranca | não |
| sec.code | <PREENCHER: ex.: semgrep --config auto --error> | seguranca | não |

## Convenções
- Nomes de tabelas/modelos: <PREENCHER: ex.: stg_<fonte>__<entidade>, fct_<processo>, dim_<entidade>>
- Tipos: <PREENCHER: ex.: dinheiro em NUMERIC(18,2); timestamps em UTC na staging>
- Labels/tags obrigatórias em recursos: <PREENCHER: ex.: owner, env, cost_center>
- Padrão de commits/branches: <PREENCHER>

## Limites do squad
- max_iteracoes: 3
- Fora de escopo para agentes: deploy, apply, mudanças em prod, rotação de credenciais.
