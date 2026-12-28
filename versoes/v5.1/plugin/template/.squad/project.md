# Perfil do projeto

> Preenchido por `/squad-init` e revisado por um humano. Os agentes executam **exatamente** os comandos daqui.
> Troque cada `<PREENCHER>`. Marque com `(inferido)` o que não foi confirmado.
> Comandos sem variáveis de shell (`$X`) e sem `VAR=valor` no começo.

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
| data.build | <PREENCHER: UM comando que reproduz TODA a entrega em dev (todas as tabelas e views do contrato), ex.: dbt build --target dev> | eng-dados | sim |
| data.test | <PREENCHER: ex.: dbt test --target dev> | eng-dados | sim |
| data.test.adv | <PREENCHER: só a suíte adversarial, ex.: python3 -m pytest tests/adversarial -q> | script adversarial | sim (M/G) |
| adv.exec_sql | <PREENCHER: executa em DEV o SQL da entrada padrão, ex.: sqlite3 dev.db · duckdb dev.duckdb> | script adversarial | sim (M/G) |
| data.query | <PREENCHER: executa em DEV a consulta da entrada padrão e imprime as linhas, ex.: sqlite3 dev.db · duckdb dev.duckdb -csv · com dbt: python3 .squad/bin/squad_dbt.py consultar --target dev. Sem o caractere barra vertical no comando> | script de entrega | sim (M/G) |
| sec.iac | <PREENCHER: ex.: checkov -d infra --quiet --compact> | seguranca | não |
| sec.secrets | <PREENCHER: ex.: gitleaks detect --no-banner --redact> | seguranca | não |
| sec.code | <PREENCHER: ex.: semgrep --config auto --error> | seguranca | não |
| dbt.check | <PREENCHER se houver projeto dbt: python3 .squad/bin/squad_dbt.py verificar> | eng-dados | sim (se houver dbt) |
| bi.check | <PREENCHER se houver Power BI no repositório (.pbip, .pbit ou .pbix): python3 .squad/bin/squad_powerbi.py verificar> | eng-dados | sim (se houver Power BI) |
| orq.validate | <PREENCHER se modo COMPLETO: ex.: python -c "from airflow.models import DagBag; d=DagBag('dags', include_examples=False); assert not d.import_errors, d.import_errors" · dagster definitions validate> | eng-orquestracao | sim (COMPLETO) |
| orq.test | <PREENCHER se houver: ex.: pytest tests/dags -q> | eng-orquestracao | não |
| finops.estimate | <PREENCHER se houver: ex.: bq query --dry_run --use_legacy_sql=false --format=json "<sql>" · infracost breakdown --path infra> | /finops | não (sob demanda) |

## Convenções
- Nomes de tabelas/modelos: <PREENCHER: ex.: stg_<fonte>__<entidade>, fct_<processo>, dim_<entidade>>
- Tipos: <PREENCHER: ex.: dinheiro em NUMERIC(18,2); timestamps em UTC na staging>
- Labels/tags obrigatórias em recursos: <PREENCHER: ex.: owner, env, cost_center>
- Padrão de commits/branches: <PREENCHER>

## Limites do squad
- max_iteracoes: 2
- Só ticket ALTA/CRÍTICA reabre iteração; MÉDIA/BAIXA vão para o backlog do run.
- Fora de escopo para agentes: deploy, apply, mudanças em prod, rotação de credenciais.

## Links do ambiente
<!-- Viram botões no topo do painel (python3 .squad/bin/squad_painel.py). Uma linha por link: "- Rótulo: https://...".
Ex.: Airflow, Cloud Composer, Databricks, console da nuvem, repositório, BI. Só http(s).
O painel também captura links de execução que os comandos imprimirem, mas só destes hosts. -->
- Airflow: <PREENCHER ou apague a linha>
- Databricks: <PREENCHER ou apague a linha>

## BI
- ferramenta_bi: <PREENCHER: powerbi | tableau | looker | metabase | nenhum>
- pasta_bi: <PREENCHER: pasta com o projeto .pbip ou as consultas do BI; nenhuma se o BI fica fora do repositório>

## Orquestração
- orquestrador: <PREENCHER: airflow | composer | mwaa | dagster | prefect | step-functions | databricks-workflows | dbt-cloud | cron | ci-agendado | manual | nenhum>
- modo_eng_orquestracao: <PREENCHER: COMPLETO se houver orquestrador de verdade (o eng-orquestracao constrói DAGs quando a tarefa toca agendamento); LEVE para cron/CI/manual/nenhum (o agente não entra; a varredura e a segurança cobrem)>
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

## Aprovação do plano
- aprovar_plano: sim
- `sim` = nas tarefas M e G, o squad mostra o plano com a estimativa de custo e espera o seu ok antes de construir; `sempre` = também nas pequenas (P); `nao` = segue direto

## Painel
- painel_automatico: sim
- `nao` = o painel deixa de abrir sozinho com /regras, /squad e /squad-retomar

## Orçamento do squad (vale sempre, independente do finops)
- orcamento_run_usd: 25
- alerta_orcamento: 0.7
- `squad.py fim-iteracao` confere o gasto dos subagentes no run: acima de 70% avisa; acima de 100% para e pergunta.

## Modos (triagem, ver .squad/protocol.md §1)
- limite_arquivos_P: 3
- limite_arquivos_M: 10
- em_duvida: modo maior

## Modelos
O modelo de cada chamada sai de `.squad/roteamento.json` (padrão por agente, ajuste por dificuldade, piso, teto e +1 nível no retrabalho). `squad.py modelo` imprime o valor; o líder passa no parâmetro `model`.

## Git
- git_checkpoints: sim
- branch_prefixo: squad/
