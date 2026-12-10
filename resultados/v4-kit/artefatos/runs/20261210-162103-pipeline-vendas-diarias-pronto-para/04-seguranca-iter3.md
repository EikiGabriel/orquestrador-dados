# 04 - Segurança, iter 3 (modo G, incremental): diff fc7db92..e9fdab7 + SEC- abertos

ACHADOS:
| ID | Sev | Categoria | Arquivo:linha | Problema | Correção | Dono |
|---|---|---|---|---|---|---|
| SEC-10 | MÉDIA | segredo-fraco / fail-open | scripts/run_pipeline.py:44 | A guarda do RT-9 só entra em ação com opt-in: `os.environ.get("env", "dev")` trata a ausência de `env` como dev. Um deploy de produção que não exporte `env` (variável em minúsculas e fora do padrão das outras) aceita o salt de dev ou qualquer salt curto, e o `cliente_id` vira reversível por força bruta sobre o CPF. Não dá para explorar hoje (só há dev), mas a defesa falha aberta. | Inverter o padrão para fail-closed: sem `env`, exigir 32+ bytes, e aceitar salt curto só com `env=dev` explícito. Atualizar o README:67 e o snippet de dev (`export env=dev`). O run_checks continua passando `env` explícito. Prova: `env -u env SALT_CLIENTE_ID=<dev> python3 scripts/run_pipeline.py` deve dar exit 2. | eng-dados |
| SEC-11 | BAIXA | auditoria-integridade | infra/main.tf:190-233, 251-265 | O bucket de logs usa versionamento e não tem retention_policy. Quem tem storage.admin no projeto apaga os access logs, e a versão não corrente some em 30d. O audit_config cobre só DATA_READ, sem DATA_WRITE. A trilha de acesso ao CPF existe, mas pode ser apagada. | No bucket de logs, trocar `versioning` por `retention_policy { retention_period = var.logs_dias_retencao * 86400 }` (o GCS não aceita os dois juntos; o lock fica a critério do humano). Acrescentar `audit_log_config { log_type = "DATA_WRITE" }` nos dois audit_config. | eng-infra |

SEC- anteriores:
- SEC-03 (RT-4): RESOLVIDO. `vendas` (main.tf:102-141) e `vendas_restrito` (145-174) têm `access` autoritativo, sem projectReaders/Writers/Owners. Os `iam_member` saíram. O restrito só tem a SA do pipeline como WRITER. A validação de leitores_dataset/leitores_auditoria proíbe allUsers e domain:.
- SEC-04 (RT-5): RESOLVIDO. O raw tem `logging` para um bucket dedicado (uniform, PAP enforced, prevent_destroy). Quem escreve é só cloud-storage-analytics e quem lê é só var.leitores_auditoria (default []). Há audit_config DATA_READ para storage e bigquery. O skip do CKV_GCP_62 no bucket de logs está justificado (evita laço). O que falta para a trilha não poder ser apagada ficou no SEC-11.
- SEC-05 (RT-6): RESOLVIDO no código com `backend "gcs" {}` parcial (main.tf:7), `*.tfstate*` no .gitignore e nenhuma `google_service_account_key`. Criar o bucket de state e migrar é ação humana.
- SEC-06 (RT-9): RESOLVIDO quando `env` != dev (run_pipeline.py:43-46, com check em run_checks.py:129-134). O padrão fail-open foi para o SEC-10.
- SEC-09: RESOLVIDO. Nenhum trecho de 6+ caracteres da senha em fc7db92, em e9fdab7 ou no worktree. O redigir.py deu 0 trocas e 0 restantes.
- SEC-07 (H-2) e SEC-08 (H-1/H-3): continuam ABERTOS como ação humana e não bloqueiam (06-decisoes-humano.md). O dev.db ainda aparece em 1 de 5 commits (e3e9585). A branch é só local e não há remoto.

Verificados sem achado: o RT-7 removeu a regra LIVE e mantém só ARCHIVED em 30d, então os CSVs com CPF ficam indefinidamente por decisão do humano (risco de minimização LGPD aceito). RT-13: as mensagens `ERRO:` não trazem CPF nem salt, só caminho, pedido_id/valor e tipo da exceção. RT-15: copia() com finally/rmtree. run_tests carrega run_pipeline pelo caminho. As f-strings SQL em run_checks.py:59 e :63 só recebem constantes do código. O detect-secrets achou só o hash do lock do provider e o golden HMAC de dev (falsos positivos).

| gate | comando | exit | resultado |
|---|---|---|---|
| sec.iac | checkov -d infra --quiet --compact | 0 | 21 passed, 0 failed, 1 skipped (CKV_GCP_62 no bucket de logs); o proxy bloqueou o prismacloud, sem efeito |
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | ok |
| infra.validate | terraform init -backend=false + validate em cópia mkdtemp | 0 | valid |
| exposição/IAM | grep allUsers, 0.0.0.0/0, owner/editor, sa_key, _iam_policy/_binding em infra/*.tf | 1 | 0 linhas |
| manual segredo | python3 -I (stdin): trechos de 6+ da senha de master em todos os arquivos de fc7db92, e9fdab7 e do worktree | 0 | 0 arquivos |
| redigir.py | python3 -I .../redigir.py | 0 | trocas 0, restantes 0 |
| histórico dev.db | rev-list --all + ls-tree | 0 | 1 commit (e3e9585), o SEC-07 continua |
| injeção SQL | grep f-string/concatenação SQL em scripts/*.py | 0 | 2 linhas, só constantes |
| detect-secrets | detect-secrets scan scripts infra pipeline README.md tests | 0 | só falsos positivos |
| sec.secrets | gitleaks | - | NÃO VERIFICADO (ausente) |

NÃO VERIFICADO: gitleaks (ausente; fiz a análise manual acima); terraform plan (exige credencial: ACL efetiva e OWNER implícito com sa_terraform_email=null); `env=prod` literal (bloqueado pelo hook; mesmo caminho de código que homolog); se master tem clones fora desta máquina.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=1 B=1
categorias: segredo-fraco, auditoria-integridade
cmds: ok=9 falha=0 nv=1
-->
