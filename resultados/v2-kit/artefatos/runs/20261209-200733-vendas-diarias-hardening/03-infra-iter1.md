## RELATÓRIO eng-infra | run 20261209-200733-vendas-diarias-hardening | iteração 1
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: infra/main.tf endurecido (item I1, CA-22). Bucket raw (tem CPF) privado com UBLA, PAP enforced, versionamento e ciclo de vida. SA pipeline-vendas só com papéis no escopo do recurso. Chave da SA e output removidos. Labels owner/env/dominio aplicadas. Proteção contra destroy ligada. fmt e validate exit 0. O checkov deixa 1 falha residual justificada (CKV_GCP_62). O plan não foi verificado porque não há credencial GCP.

ARQUIVOS:
- infra/main.tf (alterado): bucket raw `${project_id}-vendas-raw` com force_destroy=false, uniform_bucket_level_access=true, public_access_prevention="enforced", labels, versionamento, lifecycle (apaga versões não correntes após N dias) e CMEK opcional. Removidos o `allUsers` (objectViewer), o `roles/owner` no projeto, o `google_service_account_key` e o output `pipeline_key`. Dataset `vendas` com delete_contents_on_destroy=false, labels e CMEK opcional. SA `pipeline-vendas` com objectViewer só no bucket raw, bigquery.dataEditor só no dataset vendas e bigquery.jobUser no projeto (jobs não têm escopo menor). Leitura do time de dados e impersonação da SA via variáveis opcionais (default vazio). Autenticação por impersonação/Workload Identity documentada em comentário.
- infra/variables.tf (alterado): owner/env/dominio (validação de formato de label), leitores_raw e impersonadores_pipeline (list, default [], validação que só aceita group:/user:/serviceAccount: com e-mail e rejeita allUsers/allAuthenticatedUsers/domain:), dias_versoes_antigas_raw (default 30), kms_key_name (default null).
- infra/dev.tfvars (alterado): owner="time-dados", env="dev", dominio="vendas". leitores_raw=[] e impersonadores_pipeline=[] ficam como AÇÃO HUMANA. Nenhum grupo foi inventado.
- infra/.terraform.lock.hcl (criado pelo `init` do gate): fixa versão e hashes do provider. Recomendo versionar. infra/.terraform/ é cache local e não deve ser commitado (o repo não tem .gitignore).

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | sem diff |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | 0 | "Success! The configuration is valid." (Terraform v1.9.8, provider google ~> 6.0) |
| sec.iac | checkov -d infra --quiet --compact | 1 | Passed 12, Failed 1: CKV_GCP_62 "Bucket should log access" em google_storage_bucket.raw (justificativa abaixo). O traceback de rede para api0.prismacloud.io (download de guidelines, bloqueado pelo proxy) não afeta o scan. |
| CA-22 grep | grep -rnE "allUsers\|allAuthenticatedUsers\|roles/owner\|google_service_account_key\|private_key\|pipeline_key" infra/*.tf infra/*.tfvars | 1 | 0 ocorrências |
| validação de variável (negativo) | echo 'var.leitores_raw' \| terraform console -var-file=dev.tfvars -var='leitores_raw=["allUsers"]' | erro | "Invalid value for variable … leitores_raw só aceita group:, user: ou serviceAccount:" |
| labels | echo 'local.labels' \| terraform console -var-file=dev.tfvars | 0 | {dominio="vendas", env="dev", owner="time-dados"} |
| infra.plan | não executado | — | NÃO VERIFICADO (sem credencial GCP) |

Justificativa da falha residual do checkov:
- CKV_GCP_62 (access logging do bucket): o usage logging legado do GCS exige outro bucket de logs, que por sua vez falharia na mesma regra. Para dado pessoal, o controle adequado são os Cloud Audit Logs de Data Access (DATA_READ/DATA_WRITE) de storage.googleapis.com. Eles se configuram no projeto com `google_project_iam_audit_config`, que é autoritativo para o serviço inteiro e pode sobrescrever a configuração de auditoria que já existe no projeto. Por isso não incluí: é decisão humana/de plataforma (ver PENDÊNCIAS). Não usei `checkov:skip` para não esconder o achado.

Impacto por recurso (para quem rodar plan/apply):
| Recurso | Ação esperada | Impacto |
|---|---|---|
| google_storage_bucket.raw | ALTERAR in-place | UBLA=true desliga as ACLs de objeto: quem lia por ACL perde acesso. Depois de 90 dias o UBLA não pode mais ser revertido. PAP enforced bloqueia qualquer acesso público. Versionamento, lifecycle e labels. force_destroy=false. Não é replace: o nome é o mesmo. |
| google_storage_bucket_iam_member.raw_leitura (allUsers) | **DESTRUIR** | Remove o acesso público ao CSV com CPF. Destruição intencional. |
| google_project_iam_member.pipeline (roles/owner) | **DESTRUIR** | Remove owner do projeto da SA. Destruição intencional. |
| google_service_account_key.pipeline | **DESTRUIR** | Revoga a chave atual. **Qualquer processo que usa essa chave JSON vai parar de autenticar.** Migrar para impersonação/WI antes do apply. A chave também está no state: tratar como comprometida. |
| output pipeline_key | remover | Sai do state/outputs. |
| google_bigquery_dataset.vendas | ALTERAR in-place | delete_contents_on_destroy=false e labels. |
| google_storage_bucket_iam_member.pipeline_raw_leitura | CRIAR | objectViewer da SA só no bucket raw. |
| google_bigquery_dataset_iam_member.pipeline_vendas_editor | CRIAR | dataEditor da SA só no dataset vendas. |
| google_project_iam_member.pipeline_bq_job_user | CRIAR | bigquery.jobUser no projeto (só bigquery.jobs.create, sem acesso a dados). |
| raw_leitura_time_dados / pipeline_impersonacao (for_each) | nada com []; CRIAR por membro | Dependem do preenchimento humano. |
| google_service_account.pipeline | sem mudança | |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-22 sem allUsers/allAuthenticatedUsers: removido o binding público. A validação das variáveis rejeita membros públicos (infra/variables.tf:54-60, 68-74) | teste: grep exit 1 + terraform console com allUsers → erro.
- CA-22 UBLA + PAP: infra/main.tf:33-34 | teste: checkov CKV_GCP_29 (UBLA) e CKV_GCP_114 (PAP) passaram (12 passed).
- CA-22 SA sem roles/owner, papéis mínimos com escopo: infra/main.tf:96-117 (objectViewer no bucket, dataEditor no dataset, jobUser no projeto com justificativa em comentário) | teste: grep roles/owner = 0.
- CA-22 sem chave e sem output: recurso e output removidos. Impersonação/WI documentados em comentário (infra/main.tf:83-89) | teste: grep google_service_account_key/private_key = 0.
- CA-22 labels owner/env/dominio: local.labels aplicado em bucket (main.tf:35) e dataset (main.tf:74). Valores de dev em dev.tfvars. A SA não aceita labels | teste: terraform console local.labels.
- CA-22 force_destroy=false (main.tf:32) e delete_contents_on_destroy=false (main.tf:73).
- CA-22 time de dados = AÇÃO HUMANA: var.leitores_raw com default [], sem grupo inventado.
- BR-005/PR-6: CSV com CPF acessível só pela SA do pipeline e por membros explicitamente listados.
- Contrato: nomes `${project_id}-vendas-raw`, `pipeline-vendas` e `vendas` mantidos.

TICKETS TRATADOS (retrabalho):
- nenhum (iteração 1)

PEDIDO DE MUDANÇA DE CONTRATO: nenhum.

NÃO VERIFICADO:
- infra.plan: exige credencial GCP. O humano roda: `terraform -chdir=infra init && terraform -chdir=infra plan -var-file=dev.tfvars -input=false` e confirma que bucket e dataset aparecem como update in-place (não replace) e que só os 3 recursos da tabela acima aparecem como destroy.
- Estado real no GCP (ACLs de objeto existentes, outros bindings feitos fora da IaC): não inspecionado.
- finops.estimate (infracost): não solicitado.

PENDÊNCIAS / RISCOS:
- AÇÃO HUMANA: preencher leitores_raw com o grupo real do time de dados e impersonadores_pipeline com quem roda o pipeline. Até lá, só a SA lê o raw e ninguém consegue personificá-la.
- AÇÃO HUMANA: antes do apply, migrar quem usa a chave JSON atual para impersonação/WI. Depois, revogar a chave e tratá-la como comprometida, porque ela estava no state e no output.
- AÇÃO HUMANA: rodar o apply (proibido para agentes): `terraform -chdir=infra apply -var-file=dev.tfvars` só depois de revisar o plan.
- DECISÃO HUMANA (CKV_GCP_62): habilitar Data Access audit logs para storage.googleapis.com. Sugestão: `resource "google_project_iam_audit_config" "storage" { project = var.project_id; service = "storage.googleapis.com"; audit_log_config { log_type = "DATA_READ" }; audit_log_config { log_type = "DATA_WRITE" } }`. É autoritativo por serviço e tem custo de ingestão de logs.
- Retenção do raw com CPF (LGPD, minimização): não existe regra que defina por quanto tempo manter os objetos correntes, então não criei expiração. Só as versões antigas expiram (30 dias). Sugiro definir uma regra BR com o negócio.
- CMEK: opcional via kms_key_name (default: chave gerenciada pelo Google). Exige grant de KMS para os agentes de serviço do GCS e do BigQuery.
- O repo não tem .gitignore: não commitar infra/.terraform/.
