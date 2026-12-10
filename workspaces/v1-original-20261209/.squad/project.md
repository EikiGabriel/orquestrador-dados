# Perfil do projeto

## Visão geral
- Nome do projeto: demo-pipeline-vendas
- Objetivo do pipeline: ingerir pedidos do ERP (CSV em UTC) e publicar vendas diárias e clientes para BI e CRM
- Consumidores dos dados: BI (fct_vendas_diarias), CRM (dim_clientes)

## Stack
| Camada | Tecnologia | Onde fica no repo |
|--------|------------|-------------------|
| Cloud | GCP | infra/ |
| IaC | Terraform >= 1.5, provider google ~> 6.0 | infra/ |
| Armazenamento bruto | GCS (bucket raw) | infra/main.tf |
| Engine SQL | SQLite local (simula o warehouse em dev) | dev.db |
| Dialeto SQL | SQLite | sql/ |
| Transformação | SQL puro executado por script Python | sql/, scripts/run_pipeline.py |
| Orquestração | nenhum (execução manual) | |
| CI | nenhum | |

## Ambientes
| Ambiente | Como apontar para ele | Agentes podem executar? |
|----------|-----------------------|-------------------------|
| dev | arquivo local dev.db; infra com infra/dev.tfvars (projeto acme-dados-dev) | **Sim** |
| prod | projeto GCP de produção (não existe nesta demo) | **Nunca** |

## Gates de verificação
| Gate | Comando | Dono | Obrigatório |
|------|---------|------|-------------|
| infra.format | terraform -chdir=infra fmt -check -recursive | eng-infra | sim |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | eng-infra | sim |
| infra.plan | terraform -chdir=infra plan -var-file=dev.tfvars -input=false (exige credencial GCP) | eng-infra | não |
| data.build | rm -f dev.db && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py | eng-dados | sim |
| data.idempotencia | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py | eng-dados | sim |
| data.test | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py | eng-dados | sim |
| data.lint | sqlfluff lint sql/ --dialect sqlite | eng-dados | não |
| sec.iac | checkov -d infra --quiet --compact | seguranca | sim |
| sec.secrets | gitleaks detect --no-git --source . --no-banner --redact | seguranca | não |

## Convenções
- Nomes: stg_<entidade>, fct_<processo>, dim_<entidade>
- Tipos: dinheiro em centavos inteiros (INTEGER) ou texto decimal exato; timestamps em UTC na staging
- Labels obrigatórias em recursos GCP: owner, env, dominio
- Testes: um arquivo tests/assert_<o_que_garante>.sql por regra, que deve retornar 0 linhas

## Limites do squad
- max_iteracoes: 3
- Fora de escopo para agentes: terraform apply, deploy, rotação de credenciais.
