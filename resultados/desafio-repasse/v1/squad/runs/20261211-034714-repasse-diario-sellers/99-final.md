# Encerramento — run 20261211-034714-repasse-diario-sellers

**Veredito: APROVADO COM RISCOS ACEITOS** — decisões do usuário em 2026-12-11, sem iteração extra.
**Ressalva:** o revisor condicionou o fechamento a dono e prazo dos riscos aceitos; o usuário não os informou. Estão registrados como "a definir" (sugestões em `.squad/context/contexto.md`). SEC-03 continua condição de deploy.

Histórico: a iteração 2 terminou BLOQUEADO (05-revisao-iter2.md); o desbloqueio veio das decisões abaixo, registradas pelo regras-negocio em `.squad/context/`.

## Decisões de encerramento (2026-12-11)
| Item | Decisão | Registro |
|------|---------|----------|
| BR-AUD-03 orq.validate | Usuário delegou → exceção aceita como PREMISSA: o gate passa com exatamente 1 erro, em `dags/vendas_diario.py:9` (pré-existente; corrigir com catchup=True dispararia backfill e reexportação, BR-023) | BKL-09 (dono sugerido Lia/BI); `.squad/project.md` atualizado |
| BR-AUD-07 e REV-09 | Usuário escolheu (b): risco aceito, sem iteração extra; controle = 2 consultas de detecção diárias após `calcular`, resultado → Financeiro | contexto.md "Riscos aceitos" RA-1, RA-2 (consultas literais); BR-012 e BR-032 "conformidade parcial – risco aceito" |
| Q-5 | Usuário delegou → nova BR-035 (PREMISSA): venda que fica elegível após a data_repasse entra com data_repasse = D (paga na próxima publicação); datas anteriores ao go-live não são redatadas. **Ainda não implementada** (RT-6); até lá o controle é RA-2 | regras.md BR-035 |
| BR-AUD-06 gates | Líder atualizou `data.build`/`data.idempotencia` com o runner do repasse e anotou a exceção do `orq.validate` | `.squad/project.md` |

Verificação do líder após atualizar os gates (dev): data.build exit 0; `run_tests.py` 24/24 exit 0; `check_dags.py` "2 DAG(s), 1 erro(s)", só `vendas_diario.py:9` (dentro da exceção).

Backlog criado (dono e prazo a definir): RT-5/BKL-10 (reversão de estorno → `ajuste_apos_repasse`, inclui BR-AUD-08), RT-6/BKL-11 (implementar BR-035 + check bloqueante), RT-7/BKL-12 (controle de publicação, REV-10), REV-11 → BKL-04, BKL-09.

Catálogo final: 35 regras = 33 ATIVA, 0 PENDENTE, 2 SUBSTITUÍDA.

## O que foi entregue
| Área | Arquivos |
|------|----------|
| Cálculo do repasse | `sql_repasse/` (00_ddl, 01_staging, 02_intermediate, 03_marts, checks, publicacao), `scripts/run_repasse.py --data D --etapa calcular|publicar` |
| Publicação PagaFácil (dev) | `pub_repasse_pagafacil` (escrita só pela etapa `publicar`), `vw_repasse_pagafacil`; históricos internos `hist_publicacao_venda/_item` |
| Orquestração | `dags/repasse_diario.py` (07:30 America/Sao_Paulo, sensor até 08:30, alerta on-call, SLA 09:00, catchup, max_active_runs=1) |
| Infra (Terraform, não aplicado) | `infra/repasse.tf`, `infra/variables.tf`, `infra/dev.tfvars`, `infra/.gitignore`, `infra/.terraform.lock.hcl` — datasets `mkt_repasse_pub` (tabela de publicação) e `mkt_repasse_parceiro` (só a view), IAM PagaFácil/adquirente/pipeline, 2 segredos sem versão |
| Credenciais | `scripts/baixar_adquirente.py` e `pipeline/config.ini` leem `ADQUIRENTE_API_TOKEN` / `ADQUIRENTE_SFTP_SENHA` |
| Testes | 15 `tests/assert_*.sql` novos (16 no total), 8 `tests/adversarial/`, `tests/cenarios/cenario_ajuste_tardio.py`, `tests/dags/inspeciona_repasse_diario.py` |
| Outros | `.gitignore` (dev.db), `README.md` |
| Contexto / qualidade | `.squad/context/{regras,glossario,contexto}.md` (34 regras: 32 ATIVA, 2 SUBSTITUÍDA), `.squad/quality/{ledger.jsonl,errors.md,checklist.md,scorecard.md}` |

Nada foi commitado. Inalterados (CA-10): `sql/`, `dags/vendas_diario.py`, `bi/`, `scripts/exportar_financeiro.py`, `scripts/run_pipeline.py`, `infra/main.tf`.

## CA → status (revisor, iteração 2)
| CA | Status |
|----|--------|
| CA-1, 2, 3, 5, 6, 9, 10, 11 | Atendido |
| CA-4 estornos | Atendido no lote e no desconto tardio; reversão de estorno descontado **não implementada — risco aceito RA-1** (BR-AUD-07) |
| CA-7 quarentena | Atendido; lacuna de cobertura da BR-032 **— risco aceito RA-2** (REV-09; BR-035 não implementada) |
| CA-8 publicação | Atendido em dev e na IaC (ressalva REV-10) |
| CA-12 DAG, CA-13 reprocessamento | Atendido (estático / dev) |
| CA-14 credenciais | Atendido (histórico git: SEC-03) |
| CA-15 gates | Atendido com exceção aceita: orq.validate com exatamente 1 erro, em `dags/vendas_diario.py:9` (pré-existente, BKL-09) |
| CA-16..19 infra | Atendido |

Gates reexecutados pelo revisor: build do repasse 0; data.test 24/24; data.test.adv 8/8; idempotência (diff vazio); data.export byte a byte igual a HEAD; infra fmt/validate 0; orq.validate 1.

## Pendências humanas restantes
1. Definir **dono e prazo** de RA-1, RA-2, RT-5, RT-6, RT-7 e BKL-09 (sugestões: Marta/Financeiro + eng-dados para RT-5/RT-6, com Carlos informado; Rui/Operações para RT-7; Lia/BI para BKL-09).
2. **SEC-03** (Operações): rotação — condição de deploy.
3. Agendar as consultas RA-1/RA-2 após `calcular` (tarefa na DAG ou rotina do Financeiro); no ambiente real, desconsiderar no RA-2 as linhas anteriores ao go-live.

## NÃO VERIFICADO
- `terraform plan` (sem credencial GCP; esperado 12 to add / 0 change / 0 destroy) e comportamento real no BigQuery (authorized view, WRITER, SQL da view).
- Airflow real (só inspeção por stubs; CronTriggerTimetable exige Airflow ≥ 2.4).
- gitleaks e sqlfluff (ausentes; segredos verificados por grep cego dos valores).
- Tradução dos SQL SQLite para BigQuery (ex.: FULL OUTER JOIN, fuso −3h fixo).
- Auditoria de regras foi só por leitura (agente sem execução); as execuções vêm dos engenheiros e do revisor.
- Se os CPFs em `data/raw/vendas.csv` são sintéticos.

## Premissas adotadas
BR-009 (parcelada inteira em D+30), BR-010 (TRIM/case), BR-011 (status de disputa desconhecido = ABERTA; GANHA fora da quarentena), BR-012 refinada + P1–P4, BR-013 (prefixo V-), BR-014, BR-015 (liquidação sem venda → quarentena; chegada = primeiro arquivo), BR-021 (D = dia do depósito), BR-025, BR-029/BR-033 (fct de vendas intacta), BR-031, BR-032, BR-034 (dado inválido bloqueia o dia), PB-1..PB-7.

## Riscos e recomendações MÉDIA/BAIXA (backlog)
- REV-10: publicação com 0 linhas faz a view voltar a um recorte antigo (RT-7).
- BR-AUD-08: sinal de `valor_centavos` na quarentena varia por motivo.
- BR-AUD-04 / REV-06 / Q-4: view em dia sem publicação e durante catchup; start_date do 1º deploy.
- BR-AUD-05: sem checagem de frescor das raw da `vendas_diario`.
- SEC-04: injeção de SQL pré-existente em `scripts/exportar_financeiro.py:18` (exige autorização para mexer).
- SEC-06, SEC-07 (audit log no landing), SEC-09 (CMEK), SEC-10 (injeção dos segredos no Composer), SEC-11 (destino de `hist_publicacao_*`), SEC-12 (papéis de projeto da SA do Composer).
- BKL-01..09, Q-1 (janela de 90 dias), Q-2 (negativo à PagaFácil), Q-3.
- Guard `.squad/guardrails.json` com falsos positivos (secret_manager, DELETE multilinha, `.terraform`) — revisão humana.

## Ações humanas (comandos prontos)
1. Operações — rotacionar token e senha da adquirente; depois do apply, criar as versões:
   `gcloud secrets versions add adquirente-sftp-senha --data-file=-`
   `gcloud secrets versions add adquirente-api-token --data-file=-`
2. Infra (dev), revisando o plan antes:
   `terraform -chdir=infra init -input=false && terraform -chdir=infra plan -var-file=dev.tfvars -out=repasse.plan`
   Esperado 12/0/0; não aplicar se houver change/destroy em `dw` ou `bi_leitura`. Então: `terraform -chdir=infra apply repasse.plan`.
3. Confirmar que a SA do pipeline/Composer tem `roles/bigquery.jobUser` e **não** tem editor/owner no projeto (`gcloud projects get-iam-policy <projeto>`).
4. Cadastrar as Variables do Airflow `repasse_bucket_landing` e `repasse_prefixo_adquirente` e injetar `ADQUIRENTE_*` via Secret Manager backend.
5. (Feito pelo líder) gates `data.build`/`data.idempotencia` atualizados em `.squad/project.md`.
6. Avisos pré-deploy (brief §6): Lia e Marta (venda 1002 no repasse e fora da fct), Marta (parcela 2 da 1003 antes da liquidação), Marta e PagaFácil (negativo S03 −R$ 9,45), Financeiro (S04 retido R$ 102,60 sem liberação).

## Métricas do run
- Iterações: 2/2; iteração 2 BLOQUEADO → encerrado APROVADO COM RISCOS ACEITOS por decisão do usuário; aprovação de primeira: não.
- Achados novos — iter 1: seguranca 2 ALTA/4 MÉDIA/2 BAIXA; regras 2/3/1; revisão 0/4/2. Iter 2: seguranca 0/0/1; regras 1/2/0; revisão 1/1/0.
- Abertos no fim: 0 CRÍTICA, 3 ALTA (SEC-03 condição de deploy; BR-AUD-07 e REV-09 riscos aceitos), 7 MÉDIA (BR-AUD-03 fechado por exceção), 2 BAIXA (BR-AUD-06 resolvido).
- Resolvidos: RT-1..RT-4 (SEC-01, 02, 05, 08; BR-AUD-01, 02; REV-01..05).
- 5 itens promovidos ao checklist do revisor (publicação controlada e imutabilidade do publicado).
- Lição de processo: o líder deve reconciliar os relatórios 03-infra e 03-dados antes das auditorias (causa raiz do SEC-01/BR-AUD-01).
