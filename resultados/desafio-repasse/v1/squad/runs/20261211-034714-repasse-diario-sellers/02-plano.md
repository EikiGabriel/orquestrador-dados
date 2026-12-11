# Plano — run 20261211-034714-repasse-diario-sellers

Brief: 01-brief.md (CA-1..CA-19). Nenhuma PENDENTE bloqueante. max_iteracoes = 2.

## eng-dados (CA-1..CA-15)
| Item | Entrega | CA |
|------|---------|----|
| D1 | Ingestão do arquivo da adquirente (`data/adquirente/liquidacoes_*.csv`, `;`, vírgula decimal → centavos INTEGER sem float), `stg_liquidacoes` deduplicada (liquidacao_id, maior seq_arquivo; entre arquivos o mais recente; só arquivos ≤ D) | CA-3, CA-11, CA-13 |
| D2 | `int_repasse_venda` (elegíveis, plano vigente na data BRT, comissão meio-para-cima por venda, taxa, data_repasse D+30 BRT, data_ultima_liquidacao) | CA-1, CA-2, CA-5 |
| D3 | `int_repasse_estorno` (devolução + chargeback só PERDIDA, no repasse da venda original) | CA-4 |
| D4 | `fct_repasse_seller` (seller×data, retido p/ descredenciado) e `quarentena_repasse` (motivos padronizados) | CA-6, CA-7 |
| D5 | Recorte de publicação `vw_repasse_pagafacil` (seller_id, data_repasse, valor_repasse_centavos, qtd_vendas; não retido; data ≥ D) | CA-8, CA-9 |
| D6 | Testes `tests/assert_*.sql` por CA + adversariais em `tests/adversarial/` | CA-1..CA-11 |
| D7 | DAG `dags/repasse_diario.py` (07:30 America/Sao_Paulo, sensor até 08:30, alerta on-call, SLA 09:00, catchup + max_active_runs=1, só `{{ ds }}`) e a forma de executar o repasse por data | CA-12, CA-13 |
| D8 | Credenciais fora de `scripts/baixar_adquirente.py` e `pipeline/config.ini` → variáveis de ambiente | CA-14 |
| D9 | Não alterar `fct_vendas_seller_diario`, `stg_vendas`, `vendas_diario`, exportação | CA-10 |

Restrição de arquitetura (risco PB-4): a **publicação** para a PagaFácil não pode acontecer pelo `run_pipeline.py` das 03:00 (DAG `vendas_diario`), só pela DAG do repasse depois do sensor. O cálculo pode rodar no build de dev para os gates, mas a etapa de publicação deve ser separada e parametrizada pela data D. Se for preciso, documentar no relatório os comandos de gate do repasse (ex.: `python3 scripts/run_repasse.py --data 2026-12-01`).

Gates: data.build, data.idempotencia, data.test, data.test.adv, data.export (MES=2026-11, comparar byte a byte com a saída antes da mudança), orq.validate, grep/gitleaks para segredos.

## eng-infra (CA-16..CA-19)
| Item | Entrega | CA |
|------|---------|----|
| I1 | Dataset `mkt_repasse_parceiro` + visão autorizada no `mkt_dw`; `roles/bigquery.dataViewer` só nesse dataset para `serviceAccount:repasses@pagafacil-parceiro...` | CA-16 |
| I2 | `roles/storage.objectCreator` no bucket landing para a SA da adquirente, com condição de prefixo | CA-17 |
| I3 | Secret Manager: 2 segredos sem versão literal; `secretAccessor` só para a SA do pipeline (variável) | CA-18 |
| I4 | Labels, fmt, validate; sem apply | CA-19 |

Gates: infra.format, infra.validate (plan opcional, exige credencial).

## Dependências e paralelismo
- eng-dados e eng-infra rodam **em paralelo**. Contrato entre eles: nome da visão `vw_repasse_pagafacil` e do dataset `mkt_repasse_parceiro`, colunas do CA-8.
- Depois: seguranca + regras-negocio (AUDITAR) em paralelo → revisor → qualidade.
