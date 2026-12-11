# Revisão — run 20261211-034714-repasse-diario-sellers — iteração 1

(Resposta do agente `revisor`, salva pelo líder.)

VEREDITO: MUDANÇAS_SOLICITADAS

Motivos: 2 ALTA abertos e corrigíveis por agente — SEC-01/BR-AUD-01 (eng-infra) e BR-AUD-02 (eng-dados), reproduzidos por execução — e orq.validate exit 1 (CA-15). Nenhum relato divergente do real.

- SEC-03: ALTA, aberto, dono humano; sem ticket; **condição bloqueante de deploy** (rotação por Operações antes do Secret Manager e de qualquer deploy).
- BR-AUD-03: sem ticket (corrigir vendas_diario viola CA-10/BR-023); exige decisão humana de aceitar a exceção. Sem ela a iteração 2 só pode sair BLOQUEADO.

## Verificações reexecutadas (dev)
| gate | comando | exit | bate? |
|---|---|---|---|
| data.build (repasse) | rm -f dev.db && run_pipeline → run_repasse calcular → publicar (D=2026-12-01) | 0/0/0 | Sim; 7 linhas, 77890 |
| data.build literal + data.test | cópia /tmp | 0 / 1 | Sim, 4/23 (BR-AUD-06) |
| data.test | run_tests.py | 0 | 23/23 |
| data.test.adv | run_tests.py tests/adversarial | 0 | 7/7 |
| data.idempotencia | run_pipeline && run_tests; dump antes/depois de repetir repasse | 0 | diff vazio |
| data.export | MES=2026-11 + cmp com HEAD | 0 / 0 | sha256 e4557ec0…95a3 |
| orq.validate | check_dags.py | 1 | só vendas_diario.py:9 (também em HEAD) |
| infra.format / validate | fmt -check; init -backend=false; validate | 0/0/0 | valid |
| sec.iac | checkov | 1 | 7/4 |
| CA-13 arquivo ausente | run_repasse --data 2026-11-30 calcular/publicar | 2/2 | publicação intacta |
| CA-14 | baixar_adquirente sem env / com token fictício | 1/1/0 | mensagem clara, sem valor |
| segredos na árvore | grep -rlF valores de HEAD | 1 | 0 arquivos |
| CA-12 stubs | inspeção própria | 0 | OK |
| cenário BR-AUD-02 | /tmp/rev_cenario | 0 | fct S01/12-15 = -4350 vs. publicado 25650; E-02 fora da quarentena → confirmado |

## Status CA
Atendidos: CA-1..CA-3, CA-5..CA-7, CA-9..CA-11, CA-14, CA-17..CA-19. CA-4 atendido no lote (BR-012 refinada não: BR-AUD-02). CA-8 e CA-13 só em dev (SEC-01/02). CA-12 com ressalva (inspeção não versionada, REV-03). **Não atendidos: CA-15 (orq.validate) e CA-16 (origem da view).**

## Achados
Anteriores: SEC-01/BR-AUD-01 ALTA confirmado → RT-1; SEC-02 resolvido com RT-1; BR-AUD-02 ALTA confirmado por execução → RT-2; SEC-03 ALTA condição de deploy; BR-AUD-03 decisão humana; SEC-05 tratado no RT-1 (opção preferida); SEC-08 reclassificado BAIXA→MÉDIA → RT-4; BR-AUD-04/05, SEC-04, SEC-07 backlog/decisão humana; BR-AUD-06, SEC-06 recomendação.

Novos:
| ID | Sev | Categoria | Arquivo:linha | Problema | Correção | Dono |
|----|-----|-----------|---------------|----------|----------|------|
| REV-01 | MÉDIA | contrato-dados | infra/repasse.tf:41; variables.tf:55-58 | Tabela de origem não declarada na IaC (texto livre); schema do contrato não garantido | Declarar `google_bigquery_table` pub_repasse_pagafacil; remover a variável (RT-1) | eng-infra |
| REV-02 | MÉDIA | disponibilidade-acesso | main.tf:57-61 + repasse.tf:50-58 | `dataset_iam_member` (bi_leitura) e `dataset_access` (view autorizada) no mesmo mkt_dw podem se anular | Tabela de publicação em dataset próprio sem PII e sem `dataset_iam_*`; confirmar no plan | eng-infra |
| REV-03 | MÉDIA | teste-ausente | dags/repasse_diario.py | Inspeção do CA-12 só em /tmp | Versionar (RT-3) | eng-dados |
| REV-04 | BAIXA | relato-impreciso | 03-dados-iter1.md | "16 criados" → foram 15 | Corrigir | eng-dados |
| REV-05 | BAIXA | documentacao-operacional | dags/repasse_diario.py:33-35 | Variables do Airflow ditas "definidas pela infra", mas nenhuma IaC cria | Corrigir comentário; runbook | eng-dados / humano |
| REV-06 | MÉDIA | publicacao-controle | dags/repasse_diario.py:48-50; pub_repasse_pagafacil.sql:29-32 | No primeiro deploy/catchup a view passa por recortes de D antigas | Decisão humana com Q-4 (start_date = 1º dia de prod) | humano |
| REV-07 | INFO | fuso | stg_repasse_vendas.sql:3,24; stg_estornos.sql:23 | -3h fixo; no BigQuery usar `DATE(ts,'America/Sao_Paulo')` | Registrar para o port | eng-dados |

## Tickets de retrabalho
- RT-1 → eng-infra: view `vw_repasse_pagafacil` lê `pub_repasse_pagafacil` com `WHERE data_ref = (SELECT MAX(data_ref) FROM <mesma tabela>)`, só seller_id, data_repasse, valor_repasse_centavos, qtd_vendas; sem filtro de `retido` e sem `CURRENT_DATE`/`CURRENT_TIMESTAMP`. Declarar `google_bigquery_table` `pub_repasse_pagafacil` (data_ref DATE REQUIRED, seller_id STRING REQUIRED, data_repasse DATE REQUIRED, valor_repasse_centavos INT64 REQUIRED, qtd_vendas INT64 REQUIRED; partição por data_ref; deletion_protection=true; labels) no mkt_dw ou, de preferência, em dataset próprio sem PII e sem `dataset_iam_*` (resolve SEC-05/REV-02); nunca em `mkt_repasse_parceiro`. View referencia pelo recurso; remover `repasse_tabela_origem`; `dataset_access` autoriza a view no dataset da tabela; main.tf sem diff; relatório com plan esperado (N add, 0 change, 0 destroy) | origem: SEC-01, BR-AUD-01, SEC-02, REV-01 (REV-02/SEC-05) | pronto quando: (a) `grep -nE "CURRENT_DATE|CURRENT_TIMESTAMP|fct_repasse_seller|repasse_tabela_origem|retido *=" infra/*.tf` exit 1; (b) `grep -n "MAX(data_ref)" infra/repasse.tf` = 1 linha; (c) `grep -n 'resource "google_bigquery_table" "pub_repasse_pagafacil"' infra/*.tf` = 1 linha; (d) `pagafacil_sa_email` só na variável e no dataset_iam_member do mkt_repasse_parceiro; (e) `git diff --stat -- infra/main.tf` vazio; (f) fmt e validate exit 0 | verificar com: `terraform -chdir=infra fmt -check -recursive && terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate && grep -nE "CURRENT_DATE|CURRENT_TIMESTAMP|fct_repasse_seller|repasse_tabela_origem|retido *=" infra/*.tf; test $? -eq 1 && grep -c "MAX(data_ref)" infra/repasse.tf`
- RT-2 → eng-dados: BR-012 refinada + BR-032 (`ajuste_apos_repasse`). No `calcular` de D, nenhum (seller_id, data_repasse) com data_repasse < D já publicado muda em `fct_repasse_seller` (referência: partição mais recente de `pub_repasse_pagafacil` com a linha, MAX(data_ref) com data_ref ≤ data_repasse; tratar ausência da tabela na 1ª execução). Desconto conhecido depois da publicação → `quarentena_repasse` `estorno_apos_repasse` (estorno_id, venda_id, seller_id, valor), `descontado=0`. Correção de liquidação/parcela tardia → `ajuste_apos_repasse` (liquidacao_id, venda_id, seller_id, diferença). Incluir `ajuste_apos_repasse` no CHECK de quarentena_repasse.sql:8. Check em sql_repasse/checks/ que bloqueia se "fct = publicado para data_repasse < D" for violado. Valores do brief não mudam | origem: BR-AUD-02 | pronto quando: (a) `tests/adversarial/assert_adv_repasse_pago_imutavel.sql` 0 linhas; (b) `tests/cenarios/cenario_ajuste_tardio.py` em cópia temporária: publica D=2026-12-15, E-02→PERDIDA, calcula/publica D=2026-12-20 → fct S01/2026-12-15 = 25650, E-02 em quarentena `estorno_apos_repasse` valor 30000, `descontado=0`; correção tardia da L09 (seq 2 em 20261220) gera `ajuste_apos_repasse` liquidacao_id=L09 e mantém S01/12-15; (c) 100% dos testes, valores do brief intactos | verificar com: `rm -f dev.db && python3 scripts/run_pipeline.py && python3 scripts/run_repasse.py --data 2026-12-01 --etapa calcular && python3 scripts/run_repasse.py --data 2026-12-01 --etapa publicar && python3 scripts/run_tests.py && python3 scripts/run_tests.py tests/adversarial && python3 tests/cenarios/cenario_ajuste_tardio.py`
- RT-3 → eng-dados (MÉDIA, junto na iter 2): versionar inspeção por stubs em `tests/dags/inspeciona_repasse_diario.py` (cron `30 7 * * *` America/Sao_Paulo, start_date fixa, catchup=True, max_active_runs=1, sensor timeout=3600 soft_fail=False objeto `liquidacoes_{{ ds_nodash }}.csv`, cadeia all_success, sla 90 min, e-mail on-call, `{{ ds }}`) | origem: REV-03 | pronto quando: exit 0 na DAG atual e ≠0 com timeout 7200 numa cópia temporária | verificar com: `python3 -I tests/dags/inspeciona_repasse_diario.py dags/repasse_diario.py`
- RT-4 → eng-dados (MÉDIA, junto na iter 2): `dev.db` no `.gitignore` | origem: SEC-08 | pronto quando: `git check-ignore -q dev.db` exit 0 e `git status --porcelain dev.db` vazio | verificar com: `git check-ignore -v dev.db && test -z "$(git status --porcelain dev.db)"`

## Decisões para o humano
1. BR-AUD-03 / CA-15: aceitar exceção do orq.validate restrita a `dags/vendas_diario.py:9` (BKL-09). Recomendação: aceitar e não corrigir agora. Critério na iter 2: check_dags com exatamente 1 erro, em vendas_diario.py:9.
2. SEC-03: rotação por Operações antes do Secret Manager e de qualquer deploy.
3. BR-AUD-06: atualizar data.build/data.idempotencia no project.md com o runner do repasse.
4. Q-4 / BR-AUD-04 / REV-06: view em dia sem publicação e no catchup; start_date do primeiro deploy.
5. Avisos pré-deploy do brief, Q-1, Q-2, Q-3; Variables do Airflow (REV-05); confirmar view autorizada no primeiro plan (REV-02).

Backlog sem ticket: SEC-04, SEC-06, SEC-07, BR-AUD-05, SEC-09, SEC-10, REV-04, REV-05, REV-07.

## RELATÓRIO revisor | run 20261211-034714-repasse-diario-sellers | iteração 1
STATUS: CONCLUIDO
RESUMO: Gates reexecutados batem com os relatos. Abertos: SEC-01/BR-AUD-01 e BR-AUD-02 (reproduzido: chargeback tardio de R$ 300,00 some). orq.validate depende de decisão humana. MUDANÇAS_SOLICITADAS com RT-1..RT-4.

NÃO VERIFICADO: infra.plan e view autorizada real (sem credencial GCP); Airflow real (só stubs); gitleaks/sqlfluff ausentes; equivalência SQLite → BigQuery.

PENDÊNCIAS / RISCOS: SEC-03 bloqueia deploy; decisão BR-AUD-03 necessária para APROVADO; iteração 2 é a última (max_iteracoes = 2).
