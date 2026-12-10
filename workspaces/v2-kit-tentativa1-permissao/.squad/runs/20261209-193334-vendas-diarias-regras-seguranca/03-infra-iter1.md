## RELATÓRIO eng-infra | run 20261209-193334-vendas-diarias-regras-seguranca | iteração 1
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: Bucket raw (CPF) agora privado (uniform access, PAP enforced, sem binding público), versionado, com lifecycle só de versões antigas e prevent_destroy; dataset sem delete_contents_on_destroy; papel de dono do projeto e chave da SA removidos e trocados por 3 papéis mínimos; labels owner/env/dominio por variável; .gitignore criado. fmt e validate exit 0; checkov 10 aprovados / 2 reprovados (logs de acesso do bucket e CMEK do dataset, que dependem de decisão humana). Lacuna: o `git check-ignore` foi negado pela permissão do ambiente e ficou NÃO VERIFICADO.

ARQUIVOS:
- infra/main.tf (alterado): bucket raw endurecido, binding público removido, IAM mínimo, recurso de chave da SA e output removidos, labels, prevent_destroy.
- infra/variables.tf (alterado): novas variáveis `env` (validação dev/hml/prod), `owner` (sem default, com validação de label GCP) e `raw_noncurrent_retention_days` (default 30).
- infra/dev.tfvars (alterado): `env = "dev"`; `owner` só aparece em comentário com marcação de AÇÃO HUMANA (nenhum valor inventado).
- infra/.terraform.lock.hcl (criado pelo `terraform init`): trava o provider google 6.12.0. Recomendo versionar.
- .gitignore (criado): dev.db, *.db-journal, .env, .env*, *.tfstate, *.tfstate*, .terraform/, *.tfplan, crash.log, __pycache__/, *.pyc.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| infra.format | `terraform -chdir=infra fmt -check -recursive` | 0 | sem saída (nenhum arquivo a reformatar) |
| infra.validate | `terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate` | 0 | "Installed hashicorp/google v6.12.0", "Success! The configuration is valid." (aviso: lock só com checksum linux_amd64) |
| sec.iac | `checkov -d infra --quiet --compact` | 1 | "Passed checks: 10, Failed checks: 2": CKV_GCP_62 (log de acesso do bucket, main.tf:27-53) e CKV_GCP_81 (CMEK no dataset, main.tf:55-65). O aviso de rede da API Prisma (proxy 403) não interferiu no scan local. |
| CA-24..27, CA-14 (grep) | Grep em `infra/` (inclui .terraform/) com `allUsers\|allAuthenticatedUsers\|roles/owner\|roles/editor\|google_service_account_key\|private_key\|force_destroy\s*=\s*true\|delete_contents_on_destroy\s*=\s*true\|salt-de-dev\|(senha\|password\|secret)\s*=`, sem diferenciar maiúsculas | n/a (ferramenta Grep) | "No matches found" |
| infra.plan | não executado | — | é opcional, exige credencial GCP e `owner` preenchido |
| CA-30 | `git check-ignore dev.db .env infra/terraform.tfstate` | — | NEGADO pela permissão do ambiente (o Bash recusou também `git status`). Ver NÃO VERIFICADO |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-25 / BR-006: binding público removido; `uniform_bucket_level_access = true` (infra/main.tf:31) e `public_access_prevention = "enforced"` (infra/main.tf:32). Teste: Grep sem resultado; checkov aprovou as checagens de bucket público e de uniform access.
- CA-26: papel de dono do projeto, recurso de chave e output removidos. A SA `pipeline-vendas` (main.tf:69-72) recebeu só estes papéis:
  - `roles/storage.objectViewer` **no bucket raw** (main.tf:75-79): o pipeline só lê os CSVs, sem gravar nem apagar.
  - `roles/bigquery.dataEditor` **no dataset vendas** (main.tf:82-86): o pipeline recria stg_/int_/fct_/dim_ apenas nesse dataset. Não tem acesso a outros datasets.
  - `roles/bigquery.jobUser` **no projeto** (main.tf:90-94): `bigquery.jobs.create` só existe no nível de projeto. O papel não dá acesso a dados, que continua limitado ao dataset. É o mínimo possível para executar consultas.
  - Fora daqui: a gravação do ERP no bucket (identidade desconhecida) e a autenticação de produção via Workload Identity/ADC são AÇÃO HUMANA.
- CA-27: `force_destroy = false` (main.tf:30) e `delete_contents_on_destroy = false` (main.tf:59), mais `prevent_destroy = true` no bucket (main.tf:50-52) e no dataset (main.tf:62-64). Teste: Grep sem resultado.
- CA-28: `local.labels` com owner = var.owner, env = var.env, dominio = "vendas" (main.tf:16-23), aplicado no bucket (main.tf:33) e no dataset (main.tf:60). `env = "dev"` está em dev.tfvars:2. `owner` não tem default (variables.tf:24-32). O validate passa; o plan vai pedir o valor (AÇÃO HUMANA).
- CA-29: fmt exit 0 e init+validate exit 0 (tabela acima). Nenhum apply, plan, import ou operação de state foi executado.
- CA-30: `.gitignore` criado com os padrões exigidos. A prova por `git check-ignore` está em NÃO VERIFICADO.
- Defesa extra: versionamento do bucket (main.tf:35-37) e lifecycle que apaga só versões não correntes depois de `raw_noncurrent_retention_days` dias (main.tf:40-48). Objetos vigentes nunca são apagados.

IMPACTO NO PLAN (previsto pelo código, plan não executado):
- **DESTROY** `google_storage_bucket_iam_member.raw_leitura` (binding público de leitura). Quem lê o bucket sem autenticação para de conseguir (IMP-006).
- **DESTROY** `google_project_iam_member.pipeline` (papel de dono do projeto). Tudo que usava a SA para algo fora de GCS raw ou BigQuery `vendas` para de funcionar.
- **DESTROY** do recurso de chave da SA: a chave é **revogada** no GCP. Quem usa o JSON exportado (que está no state antigo) perde acesso imediatamente.
- **UPDATE in-place** `google_storage_bucket.raw`: force_destroy, uniform access, PAP, labels, versioning e lifecycle. Não há replace: o nome não mudou. Atenção: com uniform access ativo, as ACLs por objeto deixam de valer.
- **UPDATE in-place** `google_bigquery_dataset.vendas`: delete_contents_on_destroy, labels e description.
- **CREATE** `google_storage_bucket_iam_member.pipeline_raw_leitura`, `google_bigquery_dataset_iam_member.pipeline_vendas_escrita` e `google_project_iam_member.pipeline_job_user`.
- Output `pipeline_key` removido.
- Nenhum replace esperado. Se o plan mostrar `must be replaced` no bucket ou no dataset, `prevent_destroy` faz o plan falhar de propósito. Nesse caso, não remova a proteção sem decisão humana.

ORDEM DE APLICAÇÃO SUGERIDA (IMP-006, AÇÃO HUMANA):
1. Levantar quem lê o bucket hoje (Cloud Audit Logs de Data Access de GCS, se ativos) e quem usa a chave da SA (`gcloud iam service-accounts keys list --iam-account=pipeline-vendas@<projeto>.iam.gserviceaccount.com` e métrica de uso da chave no Policy Analyzer / Activity).
2. Dar acesso nominal (grupo do time de BI/dados, `roles/storage.objectViewer` no bucket) aos leitores legítimos antes do apply. Fazer isso por IaC numa mudança separada, quando o grupo for informado (brief §7 item 1).
3. Configurar Workload Identity / ADC para quem executa o pipeline em produção e migrar os consumidores da chave.
4. Preencher `owner` (dev.tfvars / tfvars de cada ambiente).
5. Rodar e revisar: `terraform -chdir=infra plan -var-file=dev.tfvars -input=false -out=infra.tfplan`. Conferir que só aparecem os 3 destroys listados acima e nenhum replace. Depois: `terraform -chdir=infra apply infra.tfplan` (só humano, primeiro em dev).
6. Depois do apply: o state antigo contém a chave exportada. Tratar o backend/state como comprometido (restringir o acesso e confirmar que a chave aparece como removida no `keys list`).

TICKETS TRATADOS (retrabalho):
- (nenhum; iteração 1)

PEDIDO DE MUDANÇA DE CONTRATO: nenhum. Os nomes `${project_id}-vendas-raw`, `vendas` e `pipeline-vendas` foram mantidos.

NÃO VERIFICADO:
- CA-30 `git check-ignore dev.db .env infra/terraform.tfstate`: o ambiente negou o Bash para `git check-ignore` e `git status`. Pelos padrões do .gitignore, `dev.db` casa com `dev.db`, `.env` com `.env`/`.env*` e `infra/terraform.tfstate` com `*.tfstate`. Comando para o revisor/humano rodar: `git check-ignore -v dev.db .env infra/terraform.tfstate infra/.terraform/x scripts/__pycache__/x.pyc` (esperado: 5 linhas).
- Também não foi verificado se `infra/.terraform/` (criado pelo init) aparece como não rastreado; a confirmação depende do comando acima.
- infra.plan: não executado. Exige credencial GCP e `owner`, e é opcional.
- Leitores reais do bucket e usuários reais da chave (IMP-006): não verificável a partir do repositório.

PENDÊNCIAS / RISCOS:
- CKV_GCP_62 (MÉDIA): o bucket não tem log de acesso. A correção exige um bucket de logs dedicado, ou então ativar os Data Access audit logs de GCS no projeto (`google_project_iam_audit_config`). As duas opções têm custo e escopo de projeto, então são decisão humana e podem entrar num próximo item.
- CKV_GCP_81 (MÉDIA): dataset sem CMEK, só com criptografia padrão do Google. CMEK exige uma chave KMS, o papel de criptografia para o agente de serviço do BigQuery e um custo. Recomendado para dados com CPF; é decisão humana. O mesmo vale para CMEK no bucket raw.
- `owner` sem valor: o plan/apply falha até um humano preencher (comportamento intencional).
- Retenção de 30 dias para versões antigas de CSVs com CPF: é PREMISSA. Confirmar com o DPO/jurídico (LGPD).
- `.env*` também ignora arquivos como `.env.example`. Se o time quiser versionar um exemplo, adicionar `!.env.example`.
- O lock do provider só tem checksum de linux_amd64. Em outras plataformas, rodar `terraform providers lock -platform=...`.
