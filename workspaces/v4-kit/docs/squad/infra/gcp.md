# Infraestrutura GCP (infra/main.tf, variables.tf)

Fonte: 03-infra-iter3.md e 05-revisao-iter3.md. `terraform plan/apply` NÃO foi executado (exige credencial): tudo abaixo vem de validate e checkov, não de plan.

## Recursos
- Bucket raw: uniform access, public access prevention enforced, versionamento, `force_destroy=false`, labels owner/env/dominio, CMEK opcional (`kms_key_name`), logging para o bucket de logs. Retenção: só versões NÃO correntes expiram em 30d (`raw_dias_versao_antiga`); nenhuma regra apaga objeto vigente (ADR-004).
- Dataset `vendas` (consumo): `access` explícito e autoritativo: WRITER = SA do pipeline, READER = `leitores_dataset`, OWNER opcional = `sa_terraform_email`. Sem projectOwners/Writers/Readers.
- Dataset `vendas_restrito` (novo; raw/stg com CPF): só a SA do pipeline.
- SA do pipeline: papéis mínimos (sem roles/owner), sem chave exportada.
- Bucket `${project}-vendas-logs` (novo): uniform, PAP, versionamento, prevent_destroy; escrita só por `group:cloud-storage-analytics@google.com`, leitura só por `leitores_auditoria`; retenção `logs_dias_retencao`=365 (PREMISSA).
- `google_project_iam_audit_config` storage e bigquery (DATA_READ): CRIAR; custo de Cloud Logging. Atenção: é autoritativo por serviço no projeto inteiro (REV-05).
- State: `backend "gcs" {}` parcial (main.tf:7); bucket e prefix via `-backend-config`.

## Variáveis novas/relevantes
`leitores_dataset`, `leitores_auditoria` (default []), `sa_terraform_email` (default null), `logs_dias_retencao`, `raw_dias_versao_antiga`. `dev.tfvars` inalterado.

## Mudança de contrato de nomes (informativo)
`vendas_restrito` e `${project}-vendas-logs` não estavam no Contrato original.

## Impacto esperado do plan (inferido, NÃO VERIFICADO)
Alterar in-place: bucket raw, dataset vendas (ACL passa a remover projectOwners/Writers/Readers e o OWNER criador). Destruir no state: `vendas_escrita_pipeline`, `vendas_leitura[*]` (substituídos por `access`). Criar: `vendas_restrito`, bucket de logs, `logs_escrita_gcs`, 2 audit_config.

## Gates (rodados em dev)
infra.format ok; infra.validate ok; checkov 21 passed, 0 failed, 1 skipped (CKV_GCP_62 no bucket de logs, justificado inline). infra.plan, gitleaks e sqlfluff: NÃO VERIFICADO.

## Riscos abertos
- REV-05 (MÉDIA): o apply pode sobrescrever audit config existente (DATA_WRITE, exempted_members) do projeto. Backlog RT-18.
- REV-06 (BAIXA): possível diff perpétuo no ACL se a API acrescentar OWNER implícito com `sa_terraform_email=null`. Backlog RT-22.
- RT-19 (BAIXA): usar `retention_policy` no bucket de logs.
