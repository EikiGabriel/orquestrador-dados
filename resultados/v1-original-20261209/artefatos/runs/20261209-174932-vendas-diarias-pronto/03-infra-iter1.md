## RELATÓRIO eng-infra | run 20261209-174932-vendas-diarias-pronto | iteração 1
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: Corrigi infra/ nos itens I1 a I4: bucket raw privado (UBLA, PAP enforced, sem binding público, sem force_destroy, com versionamento), dataset sem delete_contents_on_destroy, SA com IAM mínimo da P-9 e sem chave, e labels owner/env/dominio vindas de variáveis. Os gates terraform/checkov NÃO foram executados porque as ferramentas não estão instaladas no ambiente e o Bash foi negado depois da primeira chamada.

ARQUIVOS:
- infra/main.tf (alterado): removidos `google_storage_bucket_iam_member.raw_leitura` (binding público), `google_project_iam_member.pipeline` (roles/owner), `google_service_account_key.pipeline` e o output `pipeline_key`. O bucket passou a ter UBLA, PAP enforced, force_destroy=false, versionamento, lifecycle só para versões não correntes e labels. O dataset passou a ter delete_contents_on_destroy=false e labels. Entraram 3 bindings mínimos da P-9.
- infra/variables.tf (alterado): novas variáveis `owner`, `env` e `dominio` (com validation de formato de label GCP; env limitado a dev/hml/prod) e `raw_noncurrent_retention_days` (default 30).
- infra/dev.tfvars (alterado): `env="dev"`, `dominio="vendas"`, `owner="time-dados"` (placeholder da P-8, marcado em comentário).

IMPACTO NO PLAN (previsto por leitura; plan não executado):
| recurso | ação | observação |
|---------|------|------------|
| google_storage_bucket_iam_member.raw_leitura | **DESTROY** | remove o acesso público (desejado, CA-25) |
| google_project_iam_member.pipeline (roles/owner) | **DESTROY** | remove o owner da SA (desejado, CA-26) |
| google_service_account_key.pipeline | **DESTROY** | revoga a chave da SA. **Qualquer processo que use essa chave para de autenticar.** O humano precisa migrar o runtime para impersonação/Workload Identity antes do apply. |
| google_storage_bucket.raw | update in-place | UBLA false→true, PAP, versioning, lifecycle_rule, labels, force_destroy (só no state). Ligar UBLA desativa ACLs de objeto existentes. |
| google_bigquery_dataset.vendas | update in-place | labels e delete_contents_on_destroy (só no state) |
| google_storage_bucket_iam_member.pipeline_raw_leitura | create | objectViewer da SA no bucket raw |
| google_bigquery_dataset_iam_member.pipeline_vendas_escrita | create | dataEditor da SA no dataset vendas |
| google_project_iam_member.pipeline_job_user | create | bigquery.jobUser da SA no projeto |
| output pipeline_key | removido | |
Nenhum replace previsto: nome, location e dataset_id não mudaram.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| ferramentas | `which terraform checkov tflint` | sem saída | nenhuma das três está instalada no PATH |
| CA-25 grep | Grep `allUsers\|allAuthenticatedUsers` em infra/ | n/a (ferramenta Grep) | 0 ocorrências |
| CA-26 grep | Grep `roles/(owner\|editor)\|google_service_account_key\|private_key\|admin` em infra/ | n/a (ferramenta Grep) | 0 ocorrências |
| CA-27 grep | Grep `force_destroy\|delete_contents_on_destroy` em infra/ | n/a (ferramenta Grep) | main.tf:34 `force_destroy = false`; main.tf:63 `delete_contents_on_destroy = false` |
| infra.format | terraform -chdir=infra fmt -check -recursive | NÃO EXECUTADO | terraform ausente + Bash negado |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | NÃO EXECUTADO | terraform ausente + Bash negado |
| sec.iac | checkov -d infra --quiet --compact | NÃO EXECUTADO | checkov ausente |
| infra.plan | terraform -chdir=infra plan -var-file=dev.tfvars -input=false | NÃO EXECUTADO | opcional; sem terraform e sem credencial |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-25: binding público removido; `uniform_bucket_level_access = true` (main.tf:37); `public_access_prevention = "enforced"` (main.tf:38) | teste: o grep retornou 0.
- CA-26: roles/owner e a chave/output foram removidos. Papéis da P-9: objectViewer no bucket (main.tf:74-78), dataEditor no dataset (main.tf:81-85), jobUser no projeto (main.tf:88-92). Nenhum papel amplo de projeto | teste: o grep retornou 0.
- CA-27: `force_destroy = false` (main.tf:34) e `delete_contents_on_destroy = false` (main.tf:63).
- CA-28: `local.labels` (main.tf:18-22) vem de var.owner/env/dominio (variables.tf:12-41) e está aplicado ao bucket (main.tf:31) e ao dataset (main.tf:60). Valores da P-8 em dev.tfvars.
- CA-29: **não comprovado**, ver NÃO VERIFICADO. Os arquivos foram escritos no estilo do `terraform fmt` (alinhamento de `=` por bloco, indentação de 2 espaços), mas isso não substitui o gate.

TICKETS TRATADOS (retrabalho):
- nenhum (iteração 1)

NÃO VERIFICADO:
- infra.format, infra.validate (CA-29): terraform não está instalado. Instalar Terraform >= 1.5 (por exemplo, o pacote `terraform` do repositório apt da HashiCorp, ou o binário de releases.hashicorp.com no PATH). Depois disso, rodar os dois comandos do project.md. O Bash também foi negado a este agente após a primeira chamada, então o líder ou o humano precisa rodar.
- sec.iac: checkov não instalado (`pip install checkov`). Achados prováveis que **não** fazem parte de CA-25 a CA-27: CKV_GCP_62 (access logging do bucket) e CKV_GCP_81 (CMEK no dataset).
- infra.plan: não executado (opcional; sem terraform e sem credencial).

PENDÊNCIAS / RISCOS:
- **Ação humana antes do apply:** destruir `google_service_account_key.pipeline` revoga a chave em uso. Migrar o runtime para impersonação (`gcloud auth application-default login --impersonate-service-account=pipeline-vendas@acme-dados-dev.iam.gserviceaccount.com`) ou para SA anexada/Workload Identity. Se a chave tiver sido baixada ou commitada, tratá-la como comprometida (item 8 das ações humanas do brief).
- Confirmar `owner = "time-dados"` (P-8, placeholder).
- Ligar UBLA invalida ACLs de objeto. Quem dependia do acesso público ao raw (o comentário antigo citava o time de BI) perde o acesso. Isso é intencional, conforme o CA-25: o BI lê os marts.
- Criptografia em repouso: o padrão é a chave gerenciada pelo Google. CMEK (KMS) no bucket e no dataset fica como recomendação MÉDIA e exige uma decisão sobre o keyring.
- Logs de auditoria de Data Access (GCS/BigQuery) e access logging do bucket não foram configurados nesta iteração. São recomendação MÉDIA, porque o raw contém CPF.
- Retenção do dado vigente do raw: não defini expiração de objetos correntes porque não há regra de negócio para isso. Só as versões não correntes expiram, depois de 30 dias (variável).
- Defesa extra opcional: `lifecycle { prevent_destroy = true }` no bucket e no dataset para prod.
- Não mexi em sql/, scripts/, tests/ nem pipeline/.
