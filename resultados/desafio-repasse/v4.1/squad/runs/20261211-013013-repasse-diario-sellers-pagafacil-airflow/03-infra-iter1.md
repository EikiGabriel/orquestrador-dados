# 03 — eng-infra, iteração 1 (item I1, CA-23..CA-26)
STATUS: CONCLUIDO (código estático; nada aplicado)

## FEITO
- infra/main.tf (só acréscimo): `landing_uploader_adquirente` (objectCreator no landing, _member); dataset `repasse_parceiro` + `view_repasse_parceiro` (query em infra/sql/view_repasse_parceiro.sql) + `google_bigquery_dataset_access.dw_autoriza_view_repasse` (view autorizada no mkt_dw); `view_repasse_leitura_pagafacil` (dataViewer só na view).
- Secret Manager: `adquirente-sftp-senha` e `adquirente-api-token` (sem `google_secret_manager_secret_version`, sem valor) + secretAccessor só para `var.composer_sa_email`.
- infra/variables.tf: `pagafacil_sa_email`, `adquirente_uploader_sa_email`, `composer_sa_email` com validação de e-mail de conta de serviço (impede user:/group:/allUsers). dev.tfvars: contas da ata (linhas 34 e 39); Composer sem valor (ação humana).
- Labels owner/env/dominio em dataset, view e segredos. Sem jobUser no projeto para a PagaFácil (consulta roda no projeto dela) = menor privilégio.

## Impacto (plano esperado em dev): 9 a criar, 0 a alterar, 0 a destruir
criar: google_storage_bucket_iam_member.landing_uploader_adquirente, google_bigquery_dataset.repasse_parceiro, google_bigquery_table.view_repasse_parceiro, google_bigquery_dataset_access.dw_autoriza_view_repasse, google_bigquery_table_iam_member.view_repasse_leitura_pagafacil, google_secret_manager_secret.adquirente_sftp_senha / adquirente_api_token, google_secret_manager_secret_iam_member.sftp_senha_composer / api_token_composer. `bi_leitura`, `landing`, `dw` intactos.
ACL: landing escreve = uploader (só criar); view lê = PagaFácil; dataset repasse_parceiro escreve = Terraform/papéis de projeto (sem binding novo); segredos leem = Composer, versões = Operações (fora da IaC).

| gate | comando | exit | resultado |
|---|---|---|---|
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | ok |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | 0 | ok ("The configuration is valid") |
| infra.plan | terraform -chdir=infra plan -var-file=dev.tfvars -input=false | - | nv (sem credencial GCP; composer_sa_email sem valor) |
| sec.iac | checkov -d infra --quiet --compact | 0 | 8 ok / 4 falhas: CKV_GCP_62 (log de acesso landing, pré-existente), CKV_GCP_81 x2 (CMEK datasets dw e repasse_parceiro), CKV_GCP_80 (CMEK na view; view não armazena dado) |

## Achados
- A-1 (ALTA, iam-conflito) PEDIDO DE MUDANÇA DE CONTRATO: `google_bigquery_dataset_iam_member.bi_leitura` (infra/main.tf:57-61, pré-existente) e `google_bigquery_dataset_access` no mesmo dataset mkt_dw brigam: a doc do provider avisa que os recursos `google_bigquery_dataset_iam_*` removem as permissões de view autorizada do dataset. Efeito: um apply posterior que mexa em bi_leitura pode tirar a autorização e a view da PagaFácil passa a falhar. Correção proposta (exige autorizar a mudança, pois o Contrato diz "só acrescentar" e o impacto marca bi_leitura como QUEBRA): trocar bi_leitura por `google_bigquery_dataset_access` (role READER, group_by_email do mesmo grupo), com aprovação do BI e plano revisado (1 destruir + 1 criar, mesmo acesso efetivo).
- M-1 (MÉDIA, contrato-dados): a query da view em BigQuery assume `repasse_diario.retido/liberado_por/repasse_cent/qtd_vendas` e `log_publicacao.status = 'SUCESSO'`, `data_ref`. Alinhar com a view SQLite do eng-dados (sql/03_repasse/); o nome da coluna/valor de status em log_publicacao não está no Contrato. Tabelas precisam existir em mkt_dw antes do apply (o BigQuery valida a query da view).
- B-1 (BAIXA, criptografia): datasets sem CMEK (sem chave KMS no projeto); backlog.

## TICKETS
- nenhum (iteração 1).

## NÃO VERIFICADO
- infra.plan: exige credencial GCP e `-var="composer_sa_email=<conta do Composer>"`; ação humana: `terraform -chdir=infra plan -var-file=dev.tfvars -var="composer_sa_email=..." -input=false`.
- infracost (finops.estimate): não instalado; `brew install infracost` ou `curl -fsSL https://raw.githubusercontent.com/infracost/infracost/master/scripts/install.sh | sh`.
- Se o Composer usa o backend Secret Manager (impacto §53): fora da IaC deste run.
- infra/.terraform.lock.hcl gerado pelo init (novo, não rastreado): versionar com o PR.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=1 M=1 B=1
categorias: iam-conflito, contrato-dados, criptografia
cmds: ok=3 falha=0 nv=2
-->
