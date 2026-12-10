# 04 - Segurança, iter 1 (modo G), commit e3e9585 (delta 6931642e81..HEAD)

ACHADOS:
| ID | Sev | Categoria | Arquivo:linha | Problema | Correção | Dono |
|---|---|---|---|---|---|---|
| SEC-01 | ALTA | dado-pessoal-versionado | dev.db (binário, novo no commit e3e9585) | O commit de build versionou o dev.db. `raw_pedidos.cliente_cpf` e `stg_pedidos.cliente_cpf_digitos` estão nele com 11 e 9 linhas de CPF. A `dim_clientes` foi gerada com o salt público `salt-de-dev` (README). Com esse salt e o espaço pequeno de CPFs, o hash pode ser revertido por força bruta. O 03-dados afirma que o dev.db não era rastreado, mas o commit o incluiu. | Rodar `git rm --cached dev.db`. No .gitignore, incluir `*.db`, `.env`, `*.tfstate*` e `infra/.terraform/` (CA-22/46). Se o dado for real, limpar o histórico (decisão humana). | líder (commit) + eng-dados (.gitignore) |
| SEC-02 | ALTA | segredo-hardcoded | .squad/runs/.../01-impacto.md:39; histórico pipeline/config.ini@cffc1d1 | A senha do warehouse está em claro em artefato do squad commitado no HEAD (e3e9585), e não só no histórico. O config.ini foi corrigido, mas a credencial continua válida até ser rotacionada. | Trocar a senha no 01-impacto.md por `[REDACTED]` e rotacionar a senha de `svc_pipeline` (ação humana). Opcional: purgar o histórico. | líder/analista-impacto + humano |
| SEC-03 | MÉDIA | iam-acl-default / lgpd | infra/main.tf:85-99 (google_bigquery_dataset.vendas) | O dataset não tem bloco `access` explícito, então valem as ACLs padrão do BigQuery (projectReaders=READER, projectWriters=WRITER). Qualquer `roles/viewer` do projeto lê o dataset `vendas`, e a stg com CPF vai morar ali, junto com os marts. | Declarar `access` explícito no dataset ou usar `google_bigquery_dataset_iam_policy` autoritativo. Separar a stg/raw num dataset restrito (ou authorized views para os marts). | eng-infra |
| SEC-04 | MÉDIA | auditoria-ausente | infra/main.tf:26-71 (bucket raw); projeto | Sem access logging no bucket com CPF (checkov CKV_GCP_62) e sem `google_project_iam_audit_config` (DATA_READ) para storage e bigquery. Hoje não há trilha de quem leu dado pessoal. | Criar um bucket de logs dedicado com `logging { log_bucket }` no raw. Adicionar audit_config DATA_READ/DATA_WRITE para storage.googleapis.com e bigquery.googleapis.com. | eng-infra |
| SEC-05 | MÉDIA | tfstate | infra/main.tf:1-9; .gitignore | Não há bloco `backend`, então o state fica local e o .gitignore não ignora `*.tfstate*`. Antes do apply desta iteração, o state continha a private key da SA (recurso `google_service_account_key`), e um `git add` amplo, como o que versionou o dev.db, a publicaria. | Usar backend `gcs` remoto em bucket versionado e com acesso restrito, e ignorar `*.tfstate*` e `.terraform/`. Verificar se algum state antigo com a chave existe fora do repo. | eng-infra |
| SEC-06 | BAIXA | segredo-fraco | scripts/run_pipeline.py:36-41; README.md:61 | BR-012 só exige que o salt não seja vazio. Nada impede usar `salt-de-dev` ou um salt curto em produção, o que tornaria o `cliente_id` reversível. | Rejeitar `salt-de-dev` e salts com menos de 32 bytes quando env=prod, ou exigir um tamanho mínimo. | eng-dados |

Verificados sem achado:
- O resumo usa parâmetro `?` e DATA_INICIO é validada (CA-47); não há SQL montado com f-string ou concatenação em scripts/ nem em sql/.
- fct/dim não têm coluna de CPF. O `cliente_id` é HMAC-SHA256 com salt obrigatório e o pipeline encerra com exit 2 sem ele.
- As mensagens de erro não imprimem CPF.
- O config.ini não tem mais usuário nem senha.
- Infra: allUsers, roles/owner, chave da SA e o output da chave foram removidos. O bucket tem UBLA, PAP enforced, versionamento e lifecycle.
- O IAM é mínimo: objectViewer e dataEditor no recurso, jobUser no projeto. As listas de principais são validadas, sem public/domain.
- prevent_destroy está em bucket e dataset.

SEC- anteriores resolvidos: n/a (iteração 1).

Fora do delta (pré-existente): data/raw/pedidos.csv com CPF já é versionado desde a base. Confirmar se é dado sintético; se for real, vale a mesma correção do SEC-01.

NÃO VERIFICADO:
- sec.secrets: gitleaks ausente. Substituí pela análise manual (grep da senha no HEAD e no histórico) e por `detect-secrets`, que só apontou hashes de SHA e o lock do terraform, ambos falsos positivos. O detect-secrets não pegou a senha do SEC-02, que achei no manual.
- terraform plan: exige credencial GCP, então não confirmei as ACLs padrão efetivas do dataset (SEC-03).
- Não verifiquei se os CPFs do dev.db/CSV são reais ou sintéticos. Se forem reais, o SEC-01 sobe para CRÍTICA.

| gate | comando | exit | resultado |
|---|---|---|---|
| sec.iac | checkov -d infra --quiet --compact | 1 | 12 passed, 1 failed (CKV_GCP_62 → SEC-04); a busca de guidelines prismacloud foi bloqueada pelo proxy, sem efeito no resultado |
| sec.secrets | gitleaks detect ... | - | NÃO VERIFICADO (ausente); detect-secrets scan --all-files: 0 segredos reais |
| manual | git grep / git log -S da senha; inspeção do schema do dev.db (valores mascarados) | 0 | SEC-01, SEC-02 |

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=2 M=3 B=1
categorias: dado-pessoal-versionado, segredo-hardcoded, iam-acl-default, auditoria-ausente, tfstate, segredo-fraco
cmds: ok=7 falha=0 nv=2
-->
