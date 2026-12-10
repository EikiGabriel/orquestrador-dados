## RELATÓRIO eng-infra | run 20261209-174932-vendas-diarias-pronto | iteração 2
STATUS: BLOQUEADO
RESUMO: Três dos quatro itens do CA-29 foram cumpridos com evidência real: as versões batem (Terraform v1.9.8, checkov 3.4.14), o fmt deu exit 0 e o checkov deu exit 0 com 10 passed, 0 failed e 2 skipped inline justificados. O item 3 (`init` + `validate`) está BLOQUEADO: o egress proxy recusa `registry.terraform.io` com 403 de política, e não existe mirror local do provider google. O CA-37 foi atendido. SEC-3 e SEC-8 (prevent_destroy) foram corrigidos no código em vez de pulados.

ARQUIVOS:
- infra/main.tf (alterado):
  - skip inline CKV_GCP_62 no bucket raw (:29) e CKV_GCP_81 no dataset (:66);
  - `lifecycle { prevent_destroy = true }` no bucket (:42-44) e no dataset (:75-77), para tratar o SEC-8;
  - comentário de risco aceito do CA-37 (:46-47), dentro do bloco do bucket raw;
  - novos `google_project_iam_audit_config.storage` (:83-96) e `.bigquery` (:98-111), com ADMIN_READ, DATA_READ e DATA_WRITE, para tratar o SEC-3.
- infra/variables.tf e infra/dev.tfvars: sem alteração. `raw_noncurrent_retention_days` continua com `default = 30`.
- Nada alterado em sql/, scripts/, tests/, pipeline/ e .gitignore.
- `.terraform/` e `.terraform.lock.hcl`: **não foram gerados**, porque o init falhou antes de baixar o provider. A verificação por Glob em `infra/.terraform*` voltou vazia. `.terraform/` já está no .gitignore. O lock **deve ser versionado** quando o init funcionar, e o .gitignore atual não o ignora, então nada precisa mudar.

IMPACTO NO PLAN (previsto por leitura; plan não executado, porque exige credencial e é ação humana):
| recurso | ação | observação |
|---------|------|------------|
| google_project_iam_audit_config.storage | **create** | Liga Data Access logs do GCS no projeto acme-dados-dev. **É autoritativo por serviço**: substitui qualquer audit config de storage.googleapis.com já definido no projeto por outro meio. Gera custo de volume no Cloud Logging. |
| google_project_iam_audit_config.bigquery | **create** | Mesmo efeito para bigquery.googleapis.com. No BigQuery, DATA_READ e DATA_WRITE já são ligados por padrão; aqui ficam explícitos. |
| google_storage_bucket.raw / google_bigquery_dataset.vendas | sem mudança na API | `prevent_destroy` existe só no Terraform. Daqui em diante, qualquer plan com destroy ou replace desses recursos **falha**, inclusive o `terraform destroy` do ambiente dev. Para desmontar o dev, um humano precisa remover o bloco `lifecycle` antes. |
Nenhum destroy nem replace foi introduzido nesta iteração. Os destroys da iteração 1 (binding público, roles/owner e chave de SA) continuam pendentes de apply humano, conforme o 03-infra-iter1.md.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| versão tf | `terraform version` | 0 | `Terraform v1.9.8` / `on linux_amd64` |
| versão checkov | `checkov --version` | 0 | `3.4.14` |
| infra.format | `terraform -chdir=/home/user/demo-squad/infra fmt -check -recursive` | 0 | sem saída (rodado antes e depois das edições; a segunda vez com `-diff`, também sem saída) |
| infra.validate (init) | `terraform -chdir=/home/user/demo-squad/infra init -backend=false -input=false` | **1** | `Error: Failed to query available provider packages ... could not connect to registry.terraform.io ... Forbidden (agent proxy: no rule or network setting allows this host)`. [agent-proxy]: `registry.terraform.io:443 — connect_rejected, HTTP 403`; `checkpoint-api.hashicorp.com:443 — HTTP 403` |
| infra.validate (validate) | `terraform -chdir=infra validate` | **NÃO EXECUTADO** | O `&&` do gate não chega aqui, e o validate exige o schema do provider |
| sec.iac (linha de base) | `checkov -d /home/user/demo-squad/infra --quiet --compact` | 1 | `Passed checks: 10, Failed checks: 2, Skipped checks: 0` (CKV_GCP_62 em google_storage_bucket.raw; CKV_GCP_81 em google_bigquery_dataset.vendas) |
| sec.iac (final) | `checkov -d /home/user/demo-squad/infra --quiet --compact` | **0** | `terraform scan results: Passed checks: 10, Failed checks: 0, Skipped checks: 2`. O traceback de `api0.prismacloud.io` (403 no proxy) é só o download de guidelines `BC_*`, que não usamos; o scan local roda completo. |
| CA-25/26 regressão | Grep `allUsers\|allAuthenticatedUsers\|roles/(owner\|editor)\|google_service_account_key\|private_key\|admin` em infra/ | n/a (Grep) | 0 ocorrências |
| CA-27 regressão | Grep `force_destroy\|delete_contents_on_destroy` em infra/ | n/a (Grep) | main.tf:35 `force_destroy = false`; main.tf:72 `delete_contents_on_destroy = false` |
| CA-29 proibições | Glob `.checkov.y*ml` (raiz e infra/) + Grep `soft.fail\|skip-check` em infra/ | n/a | nenhum arquivo, 0 ocorrências; comando do checkov sem flags extras |
| CA-37 | Grep `risco aceito` em infra/main.tf | n/a (Grep) | main.tf:46, dentro de `google_storage_bucket.raw` (:28-63) |

Tabela de skips do checkov (2 linhas = `Skipped checks: 2`):
| check ID | recurso | arquivo:linha do skip | categoria | justificativa |
|----------|---------|-----------------------|-----------|---------------|
| CKV_GCP_62 (Bucket should log access) | google_storage_bucket.raw | infra/main.tf:29 | (ii) | Os usage logs legados do GCS exigem um bucket de logs dedicado, com dono, retenção e IAM do grupo cloud-storage-analytics, a ser decidido e criado por humano. O adendo cita "bucket de log de acesso" como exemplo de (ii). O rastreio de leitura do CPF fica coberto pelos Data Access audit logs (`google_project_iam_audit_config.storage`, main.tf:83). Não é checagem de acesso público, UBLA, PAP, papel primitivo, chave de SA nem force_destroy. |
| CKV_GCP_81 (BigQuery dataset CMEK/CSEK) | google_bigquery_dataset.vendas | infra/main.tf:66 | (i) | Não existe keyring/chave KMS. Criar a chave e conceder `cryptoKeyEncrypterDecrypter` ao agente de serviço do BigQuery é ação humana (SEC-8). Hoje a criptografia em repouso usa a chave gerenciada pelo Google. |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-29 item 1 (versões): atendido | terraform version / checkov --version, exit 0.
- CA-29 item 2 (fmt): atendido | exit 0.
- CA-29 item 3 (init + validate): **NÃO atendido, BLOQUEADO** pela rede (ver PENDÊNCIAS).
- CA-29 item 4 (checkov): atendido | exit 0, 0 failed, 2 skipped, ambos inline no próprio recurso e nas categorias (i)/(ii). Não usei `--soft-fail`, `--skip-check`, `--check`, `--framework` nem `.checkov.yaml`. Nenhuma checagem de CA-25/26/27 foi pulada; todas passam.
- CA-29 item 5: nenhum apply, destroy, import ou plan foi executado.
- CA-37: versioning (main.tf:49-51) e lifecycle_rule Delete/ARCHIVED/`var.raw_noncurrent_retention_days` (main.tf:54-62) mantidos; `default = 30` (variables.tf:45); comentário "versões antigas com CPF retidas por 30 dias — risco aceito pelo usuário em 2026-12-09 (H-7/SEC-9); ver .squad/context/contexto.md" (main.tf:46-47) | Grep `risco aceito` → 1 linha.
- CA-25 (main.tf:38-39 UBLA/PAP), CA-26 (sem owner/editor/chave), CA-27 (main.tf:35, :72) e CA-28 (labels em main.tf:32, :69): sem regressão | Grep acima + checkov passed.

TICKETS TRATADOS (retrabalho):
- BR-AUD-001 / H-1 (CA-29): gates executados de verdade. fmt deu 0, checkov deu 0, as versões foram confirmadas. O validate está BLOQUEADO pelo proxy, com evidência do 403 | prova: tabela EXECUÇÃO.
- H-7 / SEC-9 / REV-1 (CA-37): comentário de risco aceito adicionado e retenção mantida | prova: Grep `risco aceito` em main.tf:46.
- SEC-3 (MÉDIA, opcional): corrigido com `google_project_iam_audit_config` para storage e bigquery (main.tf:83-111) | prova: checkov passed, sem nova falha.
- SEC-8 (BAIXA, opcional): `prevent_destroy` no bucket e no dataset (main.tf:42-44, :75-77). A parte de CMEK virou skip (i) | prova: checkov.
- SEC-2 (dataset único) e SEC-4 (backend remoto): **não tratados**, porque dependem de decisão humana (ACLs de BI/CRM; bucket de state). O checkov não apontou nada sobre eles, então não houve skip.

NÃO VERIFICADO:
- `terraform validate`: não rodou porque o `init` falhou (403 do proxy para registry.terraform.io). Sem o provider não há como validar o schema. Isso inclui a validade dos novos `google_project_iam_audit_config`, que foram escritos conforme o schema documentado do provider google 6.x mas **não foram validados pelo terraform**.
- `.terraform.lock.hcl`: não foi gerado, então não há o que versionar ainda.
- infra.plan: opcional, exige credencial, é ação humana.

PENDÊNCIAS / RISCOS:
- **BLOQUEIO do CA-29 item 3.** O que desbloqueia, em qualquer uma das opções abaixo (quem decide: humano/admin da plataforma, já que é política do egress proxy e não pode ser contornada pelo agente):
  1. liberar no egress proxy da sessão os hosts `registry.terraform.io` e `releases.hashicorp.com` (o download do provider sai do segundo); ou
  2. disponibilizar um mirror local do provider `hashicorp/google` 6.x para linux_amd64 (por exemplo, com `terraform providers mirror /caminho` numa máquina com rede) e configurar `provider_installation { filesystem_mirror { path = "/caminho" } }` no `~/.terraformrc`; ou
  3. o humano roda localmente: `terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate` (esperado: `Success! The configuration is valid.`) e versiona o `infra/.terraform.lock.hcl` gerado.
- contexto.md:19 cita `infra/main.tf:40-54` para o risco H-7. Com as edições, o trecho agora é `infra/main.tf:46-62`. O arquivo é do líder/regras-negocio e eu não o alterei. Peço a atualização da referência.
- `google_project_iam_audit_config` é autoritativo por serviço. Antes do apply, o humano deve conferir se acme-dados-dev já tem audit config para storage/bigquery (`gcloud projects get-iam-policy acme-dados-dev --format=json | jq .auditConfigs`), para não sobrescrever isenções existentes. Os Data Access logs também têm custo de volume.
- `prevent_destroy` bloqueia o `terraform destroy` também em dev. Para desmontar o ambiente, um humano remove o bloco `lifecycle`.
- Ações humanas registradas que sustentam os skips: bucket de logs de acesso (CKV_GCP_62) e keyring/chave KMS para CMEK do dataset, e futuramente do bucket (CKV_GCP_81). Sugiro ao líder incluir "bucket de logs de acesso do raw" explicitamente na lista de ações humanas do brief, junto ao item SEC-8/CMEK.
- Continuam como ação humana: SEC-2 (separar datasets / ACL), SEC-4 (bucket de state remoto), plan com credencial e apply (incluindo migrar o runtime antes de revogar a chave de SA, ver iter1), e confirmar `owner` (P-8).
- Observação de ambiente: os comandos compostos (`cd ... && ...`, vários comandos encadeados) foram negados pelo Bash, mas os comandos simples rodaram. Por isso rodei o init e o validate do gate separadamente, com caminho absoluto no `-chdir`. A semântica é a mesma, porque o validate não roda se o init falha.
