# Infraestrutura GCP do pipeline de vendas

Fonte: `infra/main.tf`, `infra/variables.tf`, `infra/dev.tfvars` (Terraform >= 1.5, provider google ~> 6.0). Projeto de dev: `acme-dados-dev`. Região padrão: `southamerica-east1`.

**Nada foi aplicado.** Os gates `fmt`, `validate` e `checkov` passaram (checkov: 14 passed, 0 failed, 1 skipped). `terraform plan` e `apply` são **ação humana** (exigem credencial). Comando de plan: `terraform -chdir=infra plan -var-file=dev.tfvars -input=false`.

## Recursos
| Recurso | Nome | Conteúdo / função | Quem acessa |
|---|---|---|---|
| Bucket GCS `raw` | `${project_id}-vendas-raw` | CSVs do ERP (**contém CPF**) | SA `pipeline-vendas` (`objectViewer`); `var.leitores_raw` (`objectViewer`, vazio por padrão, AÇÃO HUMANA). Acesso público proibido |
| Dataset BigQuery `vendas` | `vendas` | **só consumo**: `fct_*`, `dim_*` (sem CPF) | SA com `bigquery.dataEditor` no dataset; leitores de BI/CRM a definir (ação humana) |
| Dataset BigQuery `vendas_interno` | `vendas_interno` | `raw_*`, `ctl_carga_raw`, `stg_*` (**CPF**) | ACL autoritativa abaixo |
| Conta de serviço | `pipeline-vendas` | executa o pipeline, **sem chave exportada** | personificação por `var.impersonadores_pipeline` (`serviceAccountTokenCreator`, vazio por padrão) |
| Audit config | `storage.googleapis.com` | `DATA_READ` e `DATA_WRITE` | ver risco abaixo |

## Bucket raw
- Acesso uniforme no nível do bucket (UBLA) ligado; `public_access_prevention = "enforced"`; `force_destroy = false`.
- **Versionamento ligado**, com regra de ciclo de vida que apaga versões não correntes (`ARCHIVED`) após `dias_versoes_antigas_raw` dias (padrão **30**, mínimo 1; política do humano).
- Criptografia em repouso: gerenciada pelo Google; CMEK opcional via `var.kms_key_name` (a SA de serviço do GCS/BigQuery precisa de `cryptoKeyEncrypterDecrypter` na chave, ação humana). Em trânsito: HTTPS/TLS das APIs.
- Labels: `owner`, `env`, `dominio` (obrigatórias, validadas).

## Datasets e a ACL autoritativa de `vendas_interno`
O dataset `vendas_interno` tem exatamente 3 entradas `access`:
1. `OWNER` para `special_group = projectOwners`;
2. `WRITER` para a SA `pipeline-vendas`;
3. `READER` para cada grupo em `var.leitores_interno` (padrão `[]`, **AÇÃO HUMANA preencher**; e-mail de grupo sem prefixo `group:`; a validação recusa `allUsers`, `allAuthenticatedUsers`, `domain:`, prefixos e valores que não são e-mail).

Os blocos são **autoritativos**: o apply substitui a ACL inteira, o que **remove** `projectReaders`, `projectWriters` e qualquer acesso manual feito fora da IaC. Por isso o binding `google_bigquery_dataset_iam_member.pipeline_vendas_interno_editor` foi removido (conflitaria). Plan esperado, deduzido do diff e **NÃO VERIFICADO**: `vendas_interno` em update in-place (não replace); o binding removido em destroy. Revisar o plan antes do apply. Decisão: ADR-005.

`delete_contents_on_destroy = false` nos dois datasets; labels como no bucket.

## Conta de serviço `pipeline-vendas` (menor privilégio)
- `roles/storage.objectViewer` só no bucket raw.
- `roles/bigquery.dataEditor` só no dataset `vendas`; escrita em `vendas_interno` pelo `WRITER` da ACL.
- `roles/bigquery.jobUser` no projeto (única forma de criar jobs; não dá acesso a dados).
- Sem `roles/owner`, sem `google_service_account_key`, sem chave em output.

## Audit config (storage)
`google_project_iam_audit_config.storage` liga `DATA_READ` e `DATA_WRITE` para o GCS (CKV_GCP_62; o `#checkov:skip` no bucket aponta para ele). **Risco:** é **autoritativo para o serviço `storage.googleapis.com` no projeto inteiro**: substitui qualquer audit config de storage existente (ex.: `exempted_members`, `ADMIN_READ`). **Ação humana antes do apply:** comparar o plan com `gcloud projects get-iam-policy <projeto> --format=json | jq .auditConfigs`. **Custo:** ingestão de logs no Cloud Logging proporcional ao volume de acesso; não estimado (NÃO VERIFICADO, sem preços em `.squad/finops/precos.json`).

## Riscos e ações humanas
- Papéis no nível do projeto (ex.: `roles/owner`, papéis de BigQuery) também valem sobre o dataset: restringir (BR-AUD-08).
- O deploy real precisa gravar raw/stg em `vendas_interno` (o dev em SQLite não grava; BR-AUD-06).
- Preencher `leitores_raw`, `leitores_interno`, `impersonadores_pipeline`; bucket de state remoto; rotação da senha do warehouse (histórico git, commit `090ec27`).

## Histórico
- run 20261209-200733-vendas-diarias-hardening: removido `allUsers`; UBLA; public_access_prevention enforced; SA sem owner e sem chave; labels; versionamento com expiração de 30 dias; audit config; dataset `vendas_interno` com ACL autoritativa; `force_destroy`/`delete_contents_on_destroy` = false.
