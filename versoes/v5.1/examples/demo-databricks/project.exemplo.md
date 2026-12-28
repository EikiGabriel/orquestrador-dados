# Perfil do projeto

## Visão geral
- Nome do projeto: entregas-transportadoras
- Objetivo do pipeline: ingerir pedidos, eventos de rastreio, contratos e feriados; publicar entregas por transportadora e, a partir deste projeto, as multas por atraso
- Consumidores dos dados: painel "Entregas" (AI/BI), exportação mensal do Financeiro (notebooks/90_exportar_financeiro.py), transportadoras (externas, novo)

## Stack
| Camada | Tecnologia | Onde fica no repo |
|--------|------------|-------------------|
| Plataforma | Databricks Free Edition (só serverless) | databricks.yml |
| IaC | Databricks Asset Bundles | databricks.yml, resources/ |
| Armazenamento bruto | Volume do Unity Catalog `workspace.entregas_bronze.landing` | dados/landing/ |
| Engine e dialeto SQL | Databricks SQL / Spark, tabelas Delta | notebooks/ |
| Orquestração | Databricks Jobs (Lakeflow Jobs) | resources/jobs.yml |
| BI | Painel AI/BI | dashboards/ |
| CI | nenhum | |

## Ambientes
| Ambiente | Como apontar para ele | Agentes podem executar? |
|----------|-----------------------|-------------------------|
| dev | target `dev` do bundle; `DATABRICKS_HOST` no ambiente e login com `databricks auth login` (ou `DATABRICKS_TOKEN`) | **Sim**, só nos schemas `entregas_*` e na pasta do bundle |
| prod | não existe | **Nunca** |

## Links do ambiente
- Databricks: <PREENCHER com o endereço do workspace>

## Gates de verificação
| Gate | Comando | Dono | Obrigatório |
|------|---------|------|-------------|
| infra.validate | databricks bundle validate | eng-infra | sim |
| data.build | databricks bundle deploy && databricks bundle run entregas_diario | eng-dados | sim |
| data.test | python3 scripts/testar.py | eng-dados | sim |
| data.export | databricks bundle run exportacao_financeiro | eng-dados | sim |
| data.query | python3 scripts/consulta.py | script de entrega | sim (M/G) |
| data.test.adv | python3 scripts/testar.py adversarial | script adversarial | sim (M/G) |
| orq.validate | databricks bundle validate | eng-orquestracao | sim |

## Convenções
- Nomes: stg_<entidade>, fct_<processo>, vw_<consumo>
- Tipos: dinheiro em DECIMAL, nunca DOUBLE; timestamps em UTC na silver
- Fuso de negócio: America/Sao_Paulo
- Testes: um arquivo testes/assert_<o_que_garante>.sql por regra, com `${catalogo}`, que deve retornar 0 linhas
- No contrato do plano, cite as tabelas com o schema: `entregas_gold.<tabela>`

## Limites do squad
- max_iteracoes: 2
- Só ticket ALTA/CRÍTICA reabre iteração; MÉDIA/BAIXA vão para o backlog do run.
- Fora de escopo para agentes: ativar agendamentos (jobs ficam PAUSED), publicar painel, compartilhar com pessoas de fora, rotação de credenciais, qualquer objeto fora dos schemas `entregas_*`.
- A cota do Free Edition é diária: evite execuções repetidas sem mudança e rode uma por vez.

## Orquestração
- orquestrador: databricks-workflows
- modo_eng_orquestracao: COMPLETO
- pasta_dags: resources/
- alertas: e-mail dados-oncall@entregas.example

## Perfil de dados
- amostra_max_linhas: 100000
- validade_perfil_dias: 30

## Testes adversariais
- pasta_testes_adversariais: testes/adversarial/
- Mutações automáticas desligadas (sem o gate adv.exec_sql): cada uma exigiria refazer o build e gastaria a cota diária.

## Documentação
- pasta_docs: docs/squad/

## FinOps (sob demanda)
- Registro: `.squad/finops/custos.md` e `custos.jsonl` (via `squad_finops.py`)
- Preços: `.squad/finops/precos.json`

## Aprovação do plano
- aprovar_plano: sim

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
