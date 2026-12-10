# 03 - eng-infra, iter 3 (RT-4..RT-7, autorizada pelo humano; 06-decisoes-humano.md)

STATUS: CONCLUIDO (sem apply; o plan real é ação humana)

## FEITO
- RT-4: `vendas` com `access` explícito e autoritativo (WRITER = SA do pipeline, READER = var.leitores_dataset, OWNER opcional = var.sa_terraform_email). Sem projectReaders/Writers/Owners. Novo dataset `vendas_restrito` (raw/stg com CPF) só com a SA do pipeline. Os iam_member dos datasets foram removidos porque conflitariam com o ACL.
- RT-5: novo bucket `${project}-vendas-logs` (uniform, PAP enforced, versionamento, CMEK opcional, labels, prevent_destroy). Escrita só por group:cloud-storage-analytics@google.com, leitura só por var.leitores_auditoria (default []). O raw tem `logging { log_bucket }` e há audit_config DATA_READ para storage e bigquery.
- RT-6: `backend "gcs" {}` parcial em main.tf; bucket e prefix entram via -backend-config.
- RT-7: removida a regra que apagava objetos LIVE após 90d e a var.raw_dias_retencao. Sobra só a expiração de versões NÃO correntes em 30d (ARCHIVED).
- Variáveis novas: logs_dias_retencao=365 (PREMISSA), leitores_auditoria=[] e sa_terraform_email=null, todas validadas. O dev.tfvars não mudou.

## Impacto por recurso (inferido; plan não rodado)
| recurso | ação |
|---|---|
| google_storage_bucket.raw | ALTERAR in-place (sai a regra LIVE 90d, entra o logging) |
| google_bigquery_dataset.vendas | ALTERAR in-place: o ACL vira autoritativo e REMOVE projectOwners/Writers/Readers e o OWNER criador |
| google_bigquery_dataset_iam_member.vendas_escrita_pipeline / vendas_leitura[*] | DESTRUIR (no state; o acesso equivalente passa para `access`) |
| google_bigquery_dataset.vendas_restrito, google_storage_bucket.logs, logs_escrita_gcs | CRIAR |
| google_project_iam_audit_config.storage / .bigquery | CRIAR (custo de Cloud Logging por DATA_READ) |
| logs_leitura_auditoria[*] | nada com default [] |
| state | migração local para gcs (`init -migrate-state`, ação humana) |

## Gates
| gate | comando | exit | resultado |
|---|---|---|---|
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | ok |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | 0 | valid (.terraform removido) |
| sec.iac | checkov -d infra --quiet --compact | 0 | 21 passed, 0 failed, 1 skipped (CKV_GCP_62 no bucket de logs, justificado inline); sem CKV_GCP_62 no raw |
| RT-7 | grep -n 'with_state *= *"LIVE"' infra/main.tf | 1 | 0 linhas (nenhuma regra LIVE) |
| RT-6 | grep -n 'backend "gcs"' infra/*.tf | 0 | main.tf:7 |
| RT-4 | grep -n "access {" infra/main.tf | 0 | linhas 117 e 159 (+ dynamic access) |

## TICKETS
- RT-4 RESOLVIDO: validate ok e access nas linhas 117/159. Os GRANTs reais (leitores_dataset) seguem como ação humana.
- RT-5 RESOLVIDO: checkov exit 0, sem CKV_GCP_62 no raw.
- RT-6 RESOLVIDO: main.tf:7. Criar o bucket de state e restringir o IAM dele à SA do terraform fica com o humano.
- RT-7 RESOLVIDO conforme a decisão (a) do humano, que substitui o "default null": não existe regra LIVE.

## NÃO VERIFICADO
- infra.plan: exige credencial. Ação humana: `terraform -chdir=infra init -backend-config="bucket=<state>" -backend-config="prefix=vendas/dev" -migrate-state && terraform -chdir=infra plan -var-file=dev.tfvars -input=false`.
- Diff perpétuo no ACL se a API acrescentar um OWNER implícito quando sa_terraform_email=null. Conferir no plan e, se acontecer, definir sa_terraform_email.
- O checkov não alcançou a API de guidelines (proxy 403). Os checks locais rodaram normalmente.

## Ações humanas
- Criar o bucket de state (uniform, PAP, versionamento) com roles/storage.objectAdmin só para a SA do terraform, depois migrar o state.
- Definir leitores_dataset, leitores_auditoria, sa_terraform_email e a retenção de logs (365d é PREMISSA). Mover raw/stg para vendas_restrito quando houver carga no BigQuery.
- PEDIDO DE MUDANÇA DE CONTRATO (informativo): novos nomes `vendas_restrito` e `${project}-vendas-logs`, ausentes do Contrato.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=1
categorias: iac-permissao
cmds: ok=6 falha=0 nv=1
-->
