# 04 — segurança, iteração 1 (delta 11b8c77..15ee5e6)

ACHADOS:
| ID | Sev | Categoria | Arquivo:linha | Problema | Correção | Dono |
|---|---|---|---|---|---|---|
| SEC-01 | ALTA | segredo-historico | pipeline/config.ini:9 (base 11b8c77), scripts/baixar_adquirente.py:12 (base) | `[adquirente] sftp_senha` e `API_TOKEN` saíram do código atual (BR-018 ok no HEAD), mas os valores continuam no histórico git (`git log -p` conta 2 linhas de diff com cada chave). Credencial exposta continua válida até ser rotacionada. | Rotacionar senha SFTP e token antes da produção e registrar evidência (BR-024); criar as versões só no Secret Manager. Reescrever o histórico é opcional e não substitui a rotação. | Operações |
| SEC-02 | MÉDIA | iam-conflito | infra/main.tf:57-61 x infra/main.tf:113-121 | Confirma o A-1 da infra: segundo a doc do provider, `google_bigquery_dataset_iam_*` remove os acessos de view autorizada do dataset. Depois de um apply que mexa em `bi_leitura`, a view da PagaFácil passa a dar "access denied". A falha é fechada, então não expõe dado. Rebaixado de ALTA porque não há exposição nem privilégio a mais. O risco indireto é alguém "consertar" dando leitura no mkt_dw à PagaFácil, o que viola a BR-011. | Trocar `bi_leitura` por `google_bigquery_dataset_access` (role READER, `group_by_email` do mesmo grupo), com aprovação do BI e plano revisado (1 destruir + 1 criar, mesmo acesso). Até lá, proibir binding da conta PagaFácil no mkt_dw. | eng-infra (+BI) |
| SEC-03 | MÉDIA | auditoria | infra/main.tf:134-181 | Não há `google_project_iam_audit_config` com DATA_READ para secretmanager.googleapis.com, que vem desligado por padrão. Assim, a leitura das credenciais da adquirente não deixa trilha. O BigQuery já registra DATA_READ por padrão, então a leitura da view pela PagaFácil fica auditada. | Habilitar o audit log DATA_READ do Secret Manager (no projeto ou nos segredos). | eng-infra |
| SEC-04 | BAIXA | criptografia | infra/main.tf:20,78,91 | O checkov aponta CKV_GCP_62 (log de acesso do landing, pré-existente) e CKV_GCP_81/80 (sem CMEK). A view não armazena dado e a criptografia padrão Google está ativa. | Backlog: CMEK quando houver KMS no projeto; log de acesso no landing. | eng-infra |

## Verificado sem achado
- **Exposição à PagaFácil:** o único binding é `dataViewer` na view (table IAM, main.tf:125-130). Não há jobUser nem binding no mkt_dw. A variável só aceita `*.iam.gserviceaccount.com` (variables.tf:16-23), o que impede allUsers/user:/group:.
- **Colunas da view:** a view BQ (infra/sql/view_repasse_parceiro.sql) e a SQLite (sql/03_repasse/00_persistentes.sql:77-82) expõem só seller_id, data_repasse, valor_repasse e qtd_vendas. Não há CPF, documento, banco ou saldo_devedor (BR-012, BR-017). As linhas passam por filtro de retido/liberado e de valor > 0.
- **Uploader:** só `objectCreator` no landing, com `_member` (BR-014). O bucket tem UBLA, public_access_prevention e versionamento.
- **Secret Manager:** não há `secret_version`. O secretAccessor vale só para a conta do Composer. Nenhum valor no state.
- **Código:** baixar_adquirente.py lê o token só de variável de ambiente. config.ini não tem mais a chave de senha. dev.tfvars só tem e-mails de conta de serviço.
- **Injeção de SQL (delta):** liberar_retido.py e o run_pipeline.py novo usam parâmetros `?`. `raw_liquidacao` tem colunas fixas e checagem de layout. O DAG só interpola `{{ ds }}` e Variables do Airflow.
- detect-secrets: 1 alerta em infra/.terraform.lock.hcl:8. É o hash do provider (falso positivo).

## Fora do escopo (pré-existente, não está no delta)
- `carregar()` em scripts/run_pipeline.py:33-40 monta DDL com o nome das colunas do cabeçalho do CSV via f-string. Já estava na base 11b8c77. Sugerir ticket de higiene (BAIXA).

## SEC- anteriores resolvidos
- Nenhum (iteração 1).

## NÃO VERIFICADO
- sec.secrets: gitleaks não está instalado. Substituído por detect-secrets e grep -c no histórico. Para rodar: `brew install gitleaks`, depois `gitleaks detect --no-git --source . --no-banner --redact` e `gitleaks detect --redact` (histórico).
- BR-011/BR-014 no ambiente real: listar os bindings das contas PagaFácil e uploader depois do apply. Falta credencial GCP e não houve plan.
- ACL/versionamento do bucket de state `acme-mkt-tfstate`: não é gerido por esta IaC.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=1 M=2 B=1
categorias: segredo-historico, iam-conflito, auditoria, criptografia
cmds: ok=3 falha=0 nv=2
-->
