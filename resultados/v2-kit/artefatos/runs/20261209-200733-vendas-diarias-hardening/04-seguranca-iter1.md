# 04-seguranca-iter1 (seguranca, iteração 1)
Sem CRÍTICA. Único ALTA = AÇÃO HUMANA (não bloqueia, política item 7). ALTA da base no código todos resolvidos (allUsers, roles/owner, chave SA, f-string DATA_INICIO, senha no config.ini, CPF na dim).

| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| SEC-001 | ALTA (AÇÃO HUMANA) | segredo-hardcoded | pipeline/config.ini:10 @090ec27 | senha do warehouse no histórico git | git log -S → 090ec27, 15cecc7; árvore limpa | rotacionar senha svc_pipeline + filter-repo/BFG antes de push | humano |
| SEC-002 | MÉDIA | lgpd-dado-pessoal | infra/main.tf:29-58 | bucket raw com CPF sem log de acesso a dados | checkov CKV_GCP_62 FAILED (12/13) | Data Access audit logs (google_project_iam_audit_config, autoritativo) ou logging{log_bucket} | eng-infra |
| SEC-003 | MÉDIA | lgpd-dado-pessoal | .gitignore ausente | dev.db (CPF), temporários do build, tfstate, .env sem proteção versionada | git check-ignore exit 1 | .gitignore versionado (*.db, .*.db.tmp-*, *.db-journal, __pycache__/, .env*, infra/.terraform/, *.tfstate*, crash.log) | eng-dados (+ eng-infra) |
| SEC-004 | MÉDIA | lgpd-dado-pessoal | infra/main.tf:70-82 | um só dataset `vendas` para raw/stg (CPF) e consumo; GRANT por dataset exporia CPF | só google_bigquery_dataset.vendas | dataset restrito separado (ex. vendas_interno) para raw/stg; `vendas` só consumo | eng-infra / líder (contrato) |
| SEC-005 | BAIXA | teste-fraco | scripts/run_tests.py:29 | máscara de CPF não pega 123456789-09 / 123 456 789-09 | sonda em cópia temporária | mascarar 11 dígitos com separadores opcionais | eng-dados |
| SEC-006 | BAIXA | segredo-hardcoded | run_pipeline.py:133-138; run_tests.py:63-66 | salt curto aceito (força bruta reverte dim) | leitura | entropia mínima (conflita com salt de dev de 11 bytes) | eng-dados |
| SEC-007 | INFO | segredo-hardcoded | tests/adversarial/sondas.py:46 | salt de dev nas sondas | permitido (CA-16d não cobre tests/) | nenhuma | — |

Gates: sec.iac checkov exit 1 (12/13, CKV_GCP_62); infra.format exit 0; gitleaks NÃO INSTALADO (grep manual); CA-9c/16/20/21 provados por execução em cópia temporária; data.test em cópia 28/28.
NÃO VERIFICADO: gitleaks; infra.plan; auditoria completa das mudanças não commitadas do testador.
STATUS: CONCLUIDO_COM_LACUNAS
