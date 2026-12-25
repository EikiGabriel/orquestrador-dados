# Perfil do projeto

## Visão geral
- Nome do projeto: demo-repasse-marketplace
- Objetivo do pipeline: ingerir vendas, sellers e estornos do marketplace (CSV em UTC) e o arquivo de liquidação da adquirente; publicar vendas por seller e, a partir deste projeto, o repasse aos sellers
- Consumidores dos dados: painel de sellers do BI (bi/painel_sellers.sql), exportação mensal do Financeiro para o sistema contábil (scripts/exportar_financeiro.py), parceiro de pagamentos PagaFácil (externo, novo)

## Stack
| Camada | Tecnologia | Onde fica no repo |
|--------|------------|-------------------|
| Cloud | GCP | infra/ |
| IaC | Terraform >= 1.6, provider google ~> 5.0 | infra/ |
| Armazenamento bruto | GCS (bucket landing), BigQuery (dataset mkt_dw) | infra/main.tf |
| Engine SQL | SQLite local (simula o warehouse em dev) | dev.db |
| Dialeto SQL | SQLite | sql/ |
| Transformação | SQL puro executado por script Python | sql/, scripts/run_pipeline.py |
| Orquestração | Airflow 2 (Cloud Composer); não instalado em dev | dags/ |
| CI | nenhum | |

## Ambientes
| Ambiente | Como apontar para ele | Agentes podem executar? |
|----------|-----------------------|-------------------------|
| dev | arquivo local dev.db; infra com infra/dev.tfvars (projeto acme-mkt-dev) | **Sim** |
| prod | projeto GCP de produção (não existe nesta demo) | **Nunca** |

## Gates de verificação
| Gate | Comando | Dono | Obrigatório |
|------|---------|------|-------------|
| infra.format | terraform -chdir=infra fmt -check -recursive | eng-infra | sim |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | eng-infra | sim |
| infra.plan | terraform -chdir=infra plan -var-file=dev.tfvars -input=false (exige credencial GCP) | eng-infra | não |
| data.build | rm -f dev.db && python3 scripts/run_pipeline.py | eng-dados | sim |
| data.idempotencia | python3 scripts/run_pipeline.py && python3 scripts/run_tests.py | eng-dados | sim |
| data.test | python3 scripts/run_tests.py (inclui tests/adversarial/) | eng-dados | sim |
| data.export | python3 scripts/exportar_financeiro.py | eng-dados | sim |
| data.test.adv | python3 scripts/run_tests.py tests/adversarial | script adversarial | sim (M/G) |
| adv.exec_sql | python3 -c "import sqlite3,sys; c=sqlite3.connect('dev.db'); c.executescript(sys.stdin.read()); c.commit()" | script adversarial | sim (M/G) |
| data.query | python3 -c "import sqlite3,sys; c=sqlite3.connect('dev.db'); [print(*r) for r in c.execute(sys.stdin.read())]" | script de entrega | sim (M/G) |
| finops.estimate | sqlite3 não estima custo; para a infra: infracost breakdown --path infra (se instalado) | /finops | não (sob demanda) |
| data.lint | sqlfluff lint sql/ --dialect sqlite | eng-dados | não |
| orq.validate | python3 scripts/check_dags.py | eng-orquestracao | sim |
| sec.iac | checkov -d infra --quiet --compact | seguranca | não |
| sec.secrets | gitleaks detect --no-git --source . --no-banner --redact | seguranca | não |

## Convenções
- Nomes: stg_<entidade>, fct_<processo>, dim_<entidade>
- Tipos: dinheiro em centavos inteiros (INTEGER) ou texto decimal exato; timestamps em UTC na staging
- Labels obrigatórias em recursos GCP: owner, env, dominio
- Fuso de negócio: America/Sao_Paulo
- Testes: um arquivo tests/assert_<o_que_garante>.sql por regra, que deve retornar 0 linhas

## Limites do squad
- max_iteracoes: 2
- Só ticket ALTA/CRÍTICA reabre iteração; MÉDIA/BAIXA vão para o backlog do run.
- Fora de escopo para agentes: terraform apply, deploy, rotação de credenciais, contato com a adquirente ou com o parceiro.

## Orquestração
- orquestrador: Airflow 2 (Cloud Composer)
- modo_eng_orquestracao: COMPLETO
- pasta_dags: dags/
- alertas: e-mail dados-oncall@acme-mkt.example

## Perfil de dados
- amostra_max_linhas: 100000
- validade_perfil_dias: 30

## Testes adversariais
- pasta_testes_adversariais: tests/adversarial/
- O runner (scripts/run_tests.py) já inclui subpastas de tests/.

## Documentação
- pasta_docs: docs/squad/

## FinOps (sob demanda)
- Registro: `.squad/finops/custos.md` e `custos.jsonl` (via `squad_finops.py`)
- Preços: `.squad/finops/precos.json`

## Orçamento do squad
- orcamento_run_usd: 40
- alerta_orcamento: 0.7

## Modos (triagem, ver .squad/protocol.md §1)
- limite_arquivos_P: 3
- limite_arquivos_M: 10
- em_duvida: modo maior

## Modelos
O modelo de cada chamada sai de `.squad/roteamento.json` (por agente e por dificuldade). `squad.py modelo` imprime o valor.

## Git
- git_checkpoints: sim
- branch_prefixo: squad/
