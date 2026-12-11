## RELATÓRIO eng-infra | run 20261211-034714-repasse-diario-sellers | iteração 2
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: RT-1 resolvido. Criei o dataset interno `mkt_repasse_pub`, que contém a tabela `pub_repasse_pagafacil` no schema do contrato, particionada por data_ref, e não tem nenhum dataset_iam_*. A view `vw_repasse_pagafacil` (em `mkt_repasse_parceiro`) lê a última data_ref publicada, sem relógio nem filtro de retido, e está autorizada só no `mkt_repasse_pub`, não no mkt_dw. fmt e validate deram exit 0. Plan não verificado porque não há credencial.

**Para o eng-dados:** a etapa `publicar` grava em `<project_id>.mkt_repasse_pub.pub_repasse_pagafacil` (dev: `acme-mkt-dev.mkt_repasse_pub.pub_repasse_pagafacil`).

ARQUIVOS:
- infra/repasse.tf (alterado):
  - novo `google_bigquery_dataset.repasse_pub` (`mkt_repasse_pub`, com labels);
  - nova `google_bigquery_table.pub_repasse_pagafacil` com schema data_ref DATE, seller_id STRING, data_repasse DATE, valor_repasse_centavos INT64 e qtd_vendas INT64, todos REQUIRED, `time_partitioning` DAY em data_ref, deletion_protection=true e labels;
  - a view passou a ler a tabela pelos atributos do recurso (`local.pub_tabela_ref`) com `WHERE p.data_ref = (SELECT MAX(data_ref) FROM ...)`;
  - `google_bigquery_dataset_access` foi renomeado para `pub_autoriza_vw_repasse_pagafacil` e agora aponta para `mkt_repasse_pub`.
- infra/variables.tf (alterado): removi a variável `repasse_tabela_origem`.
- infra/main.tf: sem diff.

Impacto (plan esperado, contado do zero, porque a iteração 1 não foi aplicada): **11 to add, 0 to change, 0 to destroy**.
| recurso | ação |
|---|---|
| google_bigquery_dataset.repasse_parceiro (mkt_repasse_parceiro) | criar |
| google_bigquery_dataset.repasse_pub (mkt_repasse_pub) | criar |
| google_bigquery_table.pub_repasse_pagafacil | criar |
| google_bigquery_table.vw_repasse_pagafacil | criar |
| google_bigquery_dataset_access.pub_autoriza_vw_repasse_pagafacil | criar (entrada de authorized view na ACL do mkt_repasse_pub; nenhuma no mkt_dw) |
| google_bigquery_dataset_iam_member.pagafacil_leitura_repasse | criar |
| google_storage_bucket_iam_member.adquirente_upload | criar |
| google_secret_manager_secret.adquirente_sftp_senha / adquirente_api_token | criar (x2) |
| google_secret_manager_secret_iam_member.pipeline_le_sftp_senha / pipeline_le_api_token | criar (x2) |

Se a iteração 1 já tiver sido aplicada em algum ambiente, o plan mostraria `dw_autoriza_vw_repasse_pagafacil` como **destroy** (a remoção da autorização no mkt_dw, que é desejada) e a view como update in-place da query.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | sem saída |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | 0 / 0 | "Success! The configuration is valid." |
| RT-1 (a) | grep -nE "CURRENT_DATE\|CURRENT_TIMESTAMP\|fct_repasse_seller\|repasse_tabela_origem\|retido *=" infra/*.tf | 1 | nenhum resultado |
| RT-1 (b) | grep -n "MAX(data_ref)" infra/repasse.tf | 0 | 1 linha (repasse.tf:77) |
| RT-1 (c) | grep -n 'resource "google_bigquery_table" "pub_repasse_pagafacil"' infra/*.tf | 0 | 1 linha (repasse.tf:38) |
| RT-1 (d) | grep -rn "pagafacil_sa_email" infra/*.tf | 0 | variables.tf:14-20 (declaração e validação) e repasse.tf:102 (dataset_iam_member do mkt_repasse_parceiro) |
| RT-1 (e) | git diff --stat -- infra/main.tf | 0 | vazio (o arquivo é rastreado) |
| RT-1 verificar com | o comando composto do ticket | 0 | validate Success; grep (a) exit 1; `grep -c "MAX(data_ref)"` = 1 |
| sec.iac (opcional) | checkov -d infra --quiet --compact | 1 | Passed 9 / Failed 6, todos CMEK (CKV_GCP_80/81) ou access log do landing (CKV_GCP_62, já existia). O deletion_protection das 2 tabelas está ok |

CRITÉRIOS/REGRAS ATENDIDOS:
- **CA-16 / BR-017:** `mkt_repasse_parceiro` contém só a view, e a pub fica em outro dataset. A PagaFácil tem só dataViewer no dataset dedicado (repasse.tf:99-103). Não há nada no mkt_dw nem no projeto, e bi_leitura está inalterado (main.tf sem diff).
- **BR-019:** a view seleciona exatamente as 4 colunas (repasse.tf:70-74). data_ref não é exposta.
- **CA-13:** a view não usa relógio. O recorte é a maior data_ref publicada pela DAG, que é a data lógica D (repasse.tf:77).
- **CA-19:** labels nos 2 datasets, nas 2 tabelas e nos 2 segredos. fmt e validate verdes. Não rodei apply.

TICKETS TRATADOS (retrabalho):
- **RT-1** (SEC-01, BR-AUD-01, SEC-02, REV-01): a view lê `pub_repasse_pagafacil` com MAX(data_ref), sem retido, CURRENT_* nem fct. A tabela foi declarada com o schema do contrato, partição em data_ref, deletion_protection e labels, e a variável foi removida. | prova: (a)–(f) acima, todos conforme.
- **REV-02 / SEC-05** (adotei dataset próprio): a authorized view está em `mkt_repasse_pub`, que só contém a tabela de publicação, sem PII e sem nenhum `google_bigquery_dataset_iam_*`. O mkt_dw não recebe mais nenhuma entrada de authorized view, então o bi_leitura não tem o que remover. | prova: `grep -n "dataset_iam\|dataset_access" infra/*.tf`, onde o único dataset_access é o do repasse_pub (repasse.tf:88-89) e os iam_member estão só em mkt_dw (bi_leitura, sem mudança) e em mkt_repasse_parceiro.

NÃO VERIFICADO:
- infra.plan: não há credencial GCP. Comando para o humano, só em dev: `terraform -chdir=infra init -input=false && terraform -chdir=infra plan -var-file=dev.tfvars -input=false`. O esperado é 11 to add, 0 to change, 0 to destroy.
- SQL da view no BigQuery: não executado, porque não há BigQuery em dev.

PENDÊNCIAS / RISCOS:
- **Escrita na pub (para o eng-dados e o líder):** não concedi permissão de escrita em `mkt_repasse_pub` para a SA do pipeline/Composer, porque o ticket pede o dataset sem `dataset_iam_*`. Se essa SA não tiver bigquery.dataEditor herdado no projeto, a etapa `publicar` vai falhar com 403. Opção mínima para uma próxima rodada: `google_bigquery_dataset_access` com `role = "WRITER"` e `user_by_email = var.pipeline_sa_email` em `mkt_repasse_pub`. Isso não é autoritativo e não conflita com a authorized view. Precisa de decisão do líder ou do humano.
- Idempotência da publicação: a view mostra só a maior data_ref. Num reprocessamento de um D antigo (catchup), a etapa `publicar` grava aquela partição, mas a view continua mostrando a mais recente. Era o comportamento esperado pelo ticket.
- **Ação humana (BR-027):** criar as versões dos segredos com valores rotacionados, `gcloud secrets versions add adquirente-sftp-senha --data-file=-` e `gcloud secrets versions add adquirente-api-token --data-file=-`.
- **Hook squad-guard:** na iteração 1, bloqueou como falso-positivo um heredoc que gravava .tf com "secret_manager". Registrado para revisão de `.squad/guardrails.json`.
- **Backlog (MÉDIA/BAIXA):** CMEK nos datasets e tabelas, access log no landing, e habilitação das APIs (não há google_project_service).
- **Apply (só humano, dev):** `terraform -chdir=infra init -input=false && terraform -chdir=infra plan -var-file=dev.tfvars -out=repasse.plan && terraform -chdir=infra apply repasse.plan`.

## Complemento (decisão do líder: escrita da SA do pipeline no mkt_repasse_pub)
ARQUIVOS:
- infra/repasse.tf (alterado): adicionado `google_bigquery_dataset_access.pub_escrita_pipeline` (repasse.tf:100-104), com `dataset_id = mkt_repasse_pub`, `role = "WRITER"` e `user_by_email = var.pipeline_sa_email`. Não é autoritativo e não usa `dataset_iam_*`. A SA do pipeline não recebe nada em `mkt_repasse_parceiro` nem no projeto: fora do novo access, ela só aparece nos 2 secretAccessor (repasse.tf:153, 159).

Plan esperado atualizado: **12 to add, 0 to change, 0 to destroy** (11 anteriores + pub_escrita_pipeline). Não verificado: sem credencial GCP.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | sem saída |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | 0 / 0 | "Success! The configuration is valid." |
| RT-1 (a) | grep -nE "CURRENT_DATE\|CURRENT_TIMESTAMP\|fct_repasse_seller\|repasse_tabela_origem\|retido *=" infra/*.tf | 1 | nenhum resultado |
| RT-1 (b) | grep -c "MAX(data_ref)" infra/repasse.tf | 0 | 1 |
| RT-1 (c) | grep -n 'resource "google_bigquery_table" "pub_repasse_pagafacil"' infra/*.tf | 0 | repasse.tf:38 |
| RT-1 (d) | grep -rn "pagafacil_sa_email" infra/*.tf | 0 | variables.tf:14-20 e repasse.tf:110 (iam_member do mkt_repasse_parceiro) |
| RT-1 (e) | git diff --stat -- infra/main.tf | 0 | vazio |
| escopo SA pipeline | grep -n "pipeline_sa_email" infra/*.tf (fora variables.tf) | 0 | repasse.tf:103 (WRITER em mkt_repasse_pub), :153 e :159 (secretAccessor) |
| sem IAM de projeto | grep -n "google_project_iam" infra/*.tf | 1 | nenhum resultado |

PENDÊNCIA DE ITER2 RESOLVIDA: a etapa `publicar` agora tem escrita explícita e restrita em `mkt_repasse_pub`.
RISCO: WRITER é de dataset, então a SA pode escrever em qualquer tabela do `mkt_repasse_pub`. Isso é aceitável porque o dataset contém só a pub. Ela também precisa de `bigquery.jobs.create` no projeto para rodar o job de carga/DML, o que normalmente vem de `roles/bigquery.jobUser` já concedido ao Composer, fora desta IaC. Se faltar, é decisão humana. Não adicionei nada no projeto.
