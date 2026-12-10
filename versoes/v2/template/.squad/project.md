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
| orq.validate | <PREENCHER se modo COMPLETO: ex.: python -c "from airflow.models import DagBag; d=DagBag('dags', include_examples=False); assert not d.import_errors, d.import_errors" · dagster definitions validate> | eng-orquestracao | sim (COMPLETO) |
| orq.test | <PREENCHER se houver: ex.: pytest tests/dags -q> | eng-orquestracao | não |
| finops.estimate | <PREENCHER se houver: ex.: bq query --dry_run --use_legacy_sql=false --format=json "<sql>" · infracost breakdown --path infra> | finops | não (sob demanda) |

## Convenções
- Nomes de tabelas/modelos: <PREENCHER: ex.: stg_<fonte>__<entidade>, fct_<processo>, dim_<entidade>>
- Tipos: <PREENCHER: ex.: dinheiro em NUMERIC(18,2); timestamps em UTC na staging>
- Labels/tags obrigatórias em recursos: <PREENCHER: ex.: owner, env, cost_center>
- Padrão de commits/branches: <PREENCHER>

## Limites do squad
- max_iteracoes: 3
- Fora de escopo para agentes: deploy, apply, mudanças em prod, rotação de credenciais.

## Orquestração
- orquestrador: <PREENCHER: airflow | composer | mwaa | dagster | prefect | step-functions | databricks-workflows | dbt-cloud | cron | ci-agendado | manual | nenhum>
- modo_eng_orquestracao: <PREENCHER: COMPLETO se houver orquestrador de verdade; LEVE para cron/CI/manual/nenhum>
- pasta_dags: <PREENCHER: ex.: dags/ (só em COMPLETO)>
- alertas: <PREENCHER: canal/e-mail do dono do pipeline>

## Perfil de dados
- amostra_max_linhas: 100000
- validade_perfil_dias: 30

## Testes adversariais
- pasta_testes_adversariais: tests/adversarial/
- O runner de testes do projeto deve incluir essa pasta (ex.: glob recursivo em tests/).

## Documentação
- pasta_docs: docs/squad/

## FinOps (sob demanda)
- Registro: `.squad/finops/custos.md` e `custos.jsonl` (via `squad_finops.py`)
- Preços: `.squad/finops/precos.json` (vem com a tabela de lista da Anthropic e a data da conferência; ajuste ao seu contrato)

## Orçamento do squad (vale sempre, independente do finops)
- orcamento_run_usd: 25
- alerta_orcamento: 0.7
- Antes de cada nova iteração o líder confere o gasto dos subagentes no run: acima de 70% avisa; acima de 100% para e pergunta.

## Modos (triagem, ver .squad/protocol.md §1)
- limite_arquivos_P: 3
- limite_arquivos_M: 10
- em_duvida: modo maior

## Modelos
Valores: `inherit` (o modelo da sessão), `opus`, `sonnet`, `haiku`. O líder passa o valor ao chamar o agente.
| Papel | Modelo | Observação |
|-------|--------|------------|
| revisor | inherit | Um modelo diferente do usado no build reduz um pouco o viés de autoavaliação; os gates executáveis continuam sendo a defesa principal |

## Git
- git_checkpoints: sim
- branch_prefixo: squad/
