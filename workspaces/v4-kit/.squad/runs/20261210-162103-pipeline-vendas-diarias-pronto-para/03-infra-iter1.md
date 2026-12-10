# 03 - eng-infra, iter 1 (I-10..I-12)

STATUS: CONCLUIDO (sem apply; plano real é ação humana)

## FEITO
- I-10 bucket raw: removido allUsers; uniform=true, public_access_prevention=enforced, force_destroy=false, versionamento, lifecycle (versão antiga 30d, vigente 90d), CMEK opcional (var.kms_key_name), labels owner/env/dominio, prevent_destroy.
- I-11 SA: removidos roles/owner, google_service_account_key e output pipeline_key; IAM mínimo: objectViewer no bucket, bigquery.dataEditor no dataset, bigquery.jobUser no projeto. Dataset: delete_contents_on_destroy=false, labels, CMEK opcional, prevent_destroy.
- I-12 acesso parametrizado: var.leitores_dataset (dataViewer no dataset) e var.escritores_raw (objectCreator no bucket), default [] e validação que só aceita group:/serviceAccount:/user:. Nenhum GRANT criado (BR-013 = humano).
- dev.tfvars: novas variáveis obrigatórias owner="time-dados" (PREMISSA, confirmar dono) e env="dev"; dominio default "vendas".

## Impacto por recurso (terraform plan não rodado; inferido do código)
| recurso | ação |
|---|---|
| google_storage_bucket_iam_member.raw_leitura (allUsers) | DESTRUIR |
| google_project_iam_member.pipeline (roles/owner) | DESTRUIR |
| google_service_account_key.pipeline + output | DESTRUIR (chave revogada; quem usa a chave quebra) |
| google_storage_bucket.raw | ALTERAR in-place (uniform/PAP/labels/versioning/lifecycle; ACLs de objeto deixam de valer) |
| google_bigquery_dataset.vendas | ALTERAR in-place (labels, delete_contents_on_destroy) |
| raw_leitura_pipeline, vendas_escrita_pipeline, pipeline_job_user | CRIAR |
| raw_escrita[*], vendas_leitura[*] | nada com default [] |

## Gates
| gate | comando | exit | resultado |
|---|---|---|---|
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | ok |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | 0 | ok (valid) |
| sec.iac | checkov -d infra --quiet --compact | 1 | 12 passed, 1 failed: CKV_GCP_62 (access logging no bucket raw) |
| CA-21/48/49 | grep -nE "allUsers\|allAuthenticatedUsers\|roles/(owner\|editor)\|google_service_account_key\|uniform...=false\|force_destroy=true\|delete_contents_on_destroy=true" infra/*.tf | 1 | ok, 0 linhas |

## TICKETS
- Nenhum ticket recebido (iter 1).

## Achados
- M: CKV_GCP_62 sem access logging no bucket raw (exige bucket de log dedicado; backlog, não criado para manter a mudança pequena).
- M: stg (com CPF) e marts no mesmo dataset "vendas": dataViewer do BI veria a staging quando ela for para o BigQuery. Recomenda-se dataset restrito separado ou authorized views (backlog/decisão humana).
- B: .gitignore não cobre infra/.terraform/ (removi o diretório criado pelo init); infra/.terraform.lock.hcl novo, pode ser versionado.

## NÃO VERIFICADO
- infra.plan: exige credencial GCP; ação humana: `terraform -chdir=infra plan -var-file=dev.tfvars -input=false`.
- Quem usa hoje a chave da SA (será revogada) e a lifecycle de 90d versus necessidade de reprocesso: confirmar com o dono.

## Ações humanas
- Revisar o plan e rodar `terraform -chdir=infra apply -var-file=dev.tfvars` (proibido a agentes).
- Definir leitores_dataset/escritores_raw (BR-013) e o owner real; migrar consumidores da chave para Workload Identity/impersonation.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=2 B=1
categorias: iac-permissao
cmds: ok=3 falha=1 nv=1
-->
