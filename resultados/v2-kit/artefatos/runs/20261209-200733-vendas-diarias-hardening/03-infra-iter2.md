## RELATÓRIO eng-infra | run 20261209-200733-vendas-diarias-hardening | iteração 2
STATUS: CONCLUIDO
RESUMO: RT-10: criei o google_project_iam_audit_config "storage" (DATA_READ e DATA_WRITE, com comentário de que é autoritativo) e o checkov:skip justificado de CKV_GCP_62 no bucket raw. RT-11: criei o dataset restrito vendas_interno (raw_/stg_ com CPF) e dei à SA pipeline-vendas o papel roles/bigquery.dataEditor com escopo nesse dataset. Mudança só aditiva: nenhum recurso é alterado nem destruído, e os nomes atuais foram preservados.

ARQUIVOS:
- infra/main.tf (alterado): checkov:skip CKV_GCP_62 no bucket raw (l.30); novo google_project_iam_audit_config.storage (l.71-91); comentário de consumo no dataset vendas (l.92); novo google_bigquery_dataset.vendas_interno (l.107-125); novo google_bigquery_dataset_iam_member.pipeline_vendas_interno_editor (l.151-156).
- infra/variables.tf (alterado): a descrição de kms_key_name agora cita também o vendas_interno, que usa o mesmo CMEK opcional. Só texto, sem efeito no plan.

Impacto por recurso (plan esperado, não executado):
- CRIAR google_project_iam_audit_config.storage: AUTORITATIVO para storage.googleapis.com no projeto. Substitui qualquer audit config de storage que já exista (exempted_members, ADMIN_READ). Gera custo de ingestão de logs.
- CRIAR google_bigquery_dataset.vendas_interno: dataset vazio, com delete_contents_on_destroy=false, labels owner/env/dominio e CMEK opcional.
- CRIAR google_bigquery_dataset_iam_member.pipeline_vendas_interno_editor: aditivo (iam_member, não autoritativo).
- ALTERAR: nenhum recurso. O skip do checkov e os comentários não aparecem no plan.
- DESTRUIR/REPLACE: nenhum.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | sem saída (formatado) |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | 0 | "Success! The configuration is valid." |
| sec.iac | checkov -d infra --quiet --compact --skip-download | 0 | "Passed checks: 14, Failed checks: 0, Skipped checks: 1" (SKIPPED: google_storage_bucket.raw, CKV_GCP_62). Antes: Passed 12, Failed 1 |
| sanidade CA-22 | grep -nE "allUsers\|allAuthenticatedUsers\|roles/owner\|roles/editor\|service_account_key" infra/*.tf | 1 | nenhuma ocorrência |

Observação: usei --skip-download porque o proxy bloqueia api0.prismacloud.io. Sem essa flag, o checkov imprime um traceback de rede, mas o resultado da varredura é o mesmo (verificado na baseline: 12/1/0).

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-22: não há allUsers/allAuthenticatedUsers, roles/owner nem chave de SA (grep com exit 1). O novo dataset tem labels (main.tf:115) e delete_contents_on_destroy=false (main.tf:114). fmt e validate deram exit 0 e o checkov saiu com 0 falhas.
- BR-005/PR-6 (CPF restrito): raw_/stg_ vão para o vendas_interno, que só a SA acessa (main.tf:107-125, 151-156). vendas fica só para consumo (main.tf:92). Os leitores humanos são AÇÃO HUMANA.

TICKETS TRATADOS (retrabalho):
- RT-10: RESOLVIDO | criei google_project_iam_audit_config "storage" com project=var.project_id, service="storage.googleapis.com" e DATA_READ/DATA_WRITE (main.tf:79-91). O comentário explica que o recurso é autoritativo e que comparar o plan com auditConfigs é AÇÃO HUMANA (main.tf:71-78). Pus `#checkov:skip=CKV_GCP_62:Data Access audit logs habilitados via google_project_iam_audit_config.storage (SEC-002)` no bucket raw (main.tf:30) | prova: fmt exit 0; validate exit 0; checkov exit 0, "Passed checks: 14, Failed checks: 0, Skipped checks: 1".
- RT-11: RESOLVIDO | criei google_bigquery_dataset "vendas_interno" com dataset_id "vendas_interno", labels=local.labels, delete_contents_on_destroy=false e o mesmo bloco dynamic de CMEK do vendas (main.tf:111-125). Concedi roles/bigquery.dataEditor à SA pipeline-vendas, com escopo no dataset (main.tf:152-156). Os comentários dizem que vendas é só consumo (fct_/dim_) e que os leitores do vendas_interno são AÇÃO HUMANA (PR-6), sem grupo inventado. Os nomes atuais foram preservados: bucket `${project_id}-vendas-raw`, SA `pipeline-vendas` e dataset `vendas` | prova: fmt 0; validate 0; checkov 0 falhas (nenhuma falha nova; passou de 12 para 14 checks aprovados); grep de allUsers/roles/owner sem ocorrência.

PEDIDO DE MUDANÇA DE CONTRATO: nenhum. O vendas_interno já está no Contrato.

NÃO VERIFICADO:
- infra.plan: exige credencial GCP, então não rodei. Pela leitura do código, espero 3 recursos a criar, 0 a alterar e 0 a destruir, mas isso não foi confirmado por plan.

PENDÊNCIAS / RISCOS:
- AÇÃO HUMANA (antes do apply): rodar `gcloud projects get-iam-policy acme-dados-dev --format=json | jq '.auditConfigs'` e comparar com o plan. Se já existir um audit config de storage com exempted_members ou ADMIN_READ, o recurso novo vai sobrescrevê-lo e ele precisa ser incorporado à IaC.
- AÇÃO HUMANA (PR-6): conceder leitura no vendas_interno ao grupo real do time de dados, por exemplo google_bigquery_dataset_iam_member com roles/bigquery.dataViewer, ou por variável em uma iteração futura. Nunca conceder a BI/CRM.
- AÇÃO HUMANA: o apply fica a cargo do humano: `terraform -chdir=infra plan -var-file=dev.tfvars` e depois `terraform -chdir=infra apply -var-file=dev.tfvars`.
- Dependência do eng-dados: no warehouse real, as tabelas raw_/stg_ precisam ser gravadas no vendas_interno. Em dev o SQLite não tem datasets, então isso só vale para o deploy no BigQuery.
- Custo: os Data Access logs de storage geram ingestão no Cloud Logging proporcional às leituras e escritas. Não estimei porque o finops não foi solicitado.
- CMEK, se for usado: o agente de serviço do BigQuery precisa de roles/cloudkms.cryptoKeyEncrypterDecrypter na chave, o que também vale para o vendas_interno.
