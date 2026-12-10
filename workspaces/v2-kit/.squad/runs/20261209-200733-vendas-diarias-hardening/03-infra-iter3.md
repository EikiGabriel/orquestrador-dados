## RELATÓRIO eng-infra | run 20261209-200733-vendas-diarias-hardening | iteração 3
STATUS: CONCLUIDO
RESUMO: `google_bigquery_dataset.vendas_interno` agora tem ACL `access` explícita e autoritativa: OWNER projectOwners, WRITER para a SA do pipeline e READER dinâmico via a nova var `leitores_interno` (default []). Removi o `google_bigquery_dataset_iam_member.pipeline_vendas_interno_editor`, que conflitava com essa ACL. Não mexi no dataset `vendas`, no bucket nem em nomes.

ARQUIVOS:
- infra/main.tf (alterado): comentário de ACL autoritativa + AÇÃO HUMANA (PR-6) em vendas_interno (l.107-115); blocos `access` OWNER/WRITER e `dynamic "access"` READER (l.122-141); recurso `pipeline_vendas_interno_editor` removido e trocado por comentário de rastreio (l.177-178).
- infra/variables.tf (alterado): nova `variable "leitores_interno"` (l.77-89), list(string), default [], com validação `^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$`. A regex exige e-mail puro, então recusa allUsers, allAuthenticatedUsers, `domain:`, prefixos `group:` e valores que não sejam e-mail.
- infra/dev.tfvars (alterado): `leitores_interno = []` com comentário de AÇÃO HUMANA.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | sem diferenças |
| infra.validate | terraform -chdir=infra init -backend=false -input=false >/dev/null && terraform -chdir=infra validate | 0 / 0 | "Success! The configuration is valid." |
| sec.iac | checkov -d infra --quiet --compact --skip-download | 0 | Passed checks: 14, Failed checks: 0, Skipped checks: 1 (o CKV_GCP_62 já justificado) |
| grep RT-13 | grep -nE "projectReaders\|projectWriters\|allAuthenticatedUsers\|pipeline_vendas_interno_editor" infra/*.tf | 1 | sem ocorrência |
| validação da var | terraform console com -var leitores_interno=... (cópia em /tmp, já removida) | — | `["allUsers"]`, `["allAuthenticatedUsers"]`, `["domain:acme.com"]`, `["group:dados@acme.com"]` e `["dados"]` dão "Invalid value for variable"; `["dados@acme.com"]` é aceito |
| infra.plan | não executado | — | exige credencial GCP; proibido nesta tarefa |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-22: continua sem allUsers/allAuthenticatedUsers, com UBLA=true, SA sem roles/owner, sem chave de SA, labels owner/env/dominio e force_destroy/delete_contents_on_destroy=false. fmt, validate e checkov com exit 0.
- BR-005/PR-6 (CPF em vendas_interno): a ACL autoritativa remove a leitura implícita de projectReaders/projectWriters. O leitor humano só entra por `leitores_interno`, que é AÇÃO HUMANA (main.tf:107-115, 135-141).

TICKETS TRATADOS (retrabalho):
- RT-13: RESOLVIDO | vendas_interno tem exatamente 3 blocos `access`: `{OWNER, special_group=projectOwners}`, `{WRITER, user_by_email=google_service_account.pipeline.email}` e `dynamic "access"` `{READER, group_by_email=access.value}` sobre `toset(var.leitores_interno)`. Não há projectReaders, projectWriters nem allAuthenticatedUsers. O iam_member conflitante foi removido. Comentário de autoritativo + AÇÃO HUMANA incluído. | prova: fmt 0, validate 0, checkov Failed 0, grep exit 1 (sem ocorrência), `grep -nE 'access|special_group|user_by_email|group_by_email' infra/main.tf` mostra l.123-139.

Plan esperado (não executado, dedução a partir do diff, com dev.tfvars e leitores_interno=[]):
- `google_bigquery_dataset.vendas_interno`: **update in-place**. A ACL passa a ser só OWNER projectOwners + WRITER da SA. **Remove** do dataset real as entradas padrão (projectReaders READER, projectWriters WRITER e o OWNER do criador, se houver) e qualquer acesso dado fora da IaC. Não há replace: dataset_id não muda.
- `google_bigquery_dataset_iam_member.pipeline_vendas_interno_editor`: **destroy** (só o binding IAM). A SA continua escrevendo pelo WRITER da ACL. Se o recurso ainda não existir no state (iter2 sem apply), não aparece no plan.
- Sem mudanças em `google_bigquery_dataset.vendas`, no bucket raw, na SA nem nos outros bindings.
- Se o dataset ainda não foi criado (nenhum apply anterior), tudo aparece como create.

NÃO VERIFICADO:
- `terraform plan` real: exige credencial GCP (gate opcional) e foi proibido nesta tarefa. Comando para o humano: `terraform -chdir=infra plan -var-file=dev.tfvars -input=false`. Confirmar que vendas_interno está em "update in-place", não em replace.

PENDÊNCIAS / RISCOS:
- AÇÃO HUMANA (PR-6): preencher `leitores_interno` com o e-mail do grupo real do time de dados, sem prefixo `group:`. Enquanto estiver vazio, só projectOwners e a SA acessam o dataset.
- Risco operacional do apply: a ACL autoritativa revoga na hora qualquer acesso manual existente em vendas_interno. Revisar o plan antes.
- Ordem do apply: a SA precisa existir antes do WRITER. A referência `google_service_account.pipeline.email` cria essa dependência implícita.
