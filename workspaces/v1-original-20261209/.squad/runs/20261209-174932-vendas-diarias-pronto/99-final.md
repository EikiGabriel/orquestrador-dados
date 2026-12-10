# 99 — Final do run
run: 20261209-174932-vendas-diarias-pronto | líder | 2026-12-09 (atualizado após o desbloqueio do CA-29)

## Veredito
**APROVADO** em 2 iterações (de 3).

Histórico do veredito:
- Iteração 1: BLOQUEADO. Faltavam decisões humanas (H-1..H-8).
- Iteração 2: BLOQUEADO. Só o CA-29 item 3 falhava: `terraform init` recebia 403 do proxy em registry.terraform.io.
- Reavaliação da iteração 2 (`05-revisao-iter2-desbloqueio.md`): **APROVADO**. O usuário instalou o provider hashicorp/google 6.12.0 como filesystem mirror implícito em ~/.terraform.d/plugins. O revisor rodou o init (exit 0, sem acesso ao registry) e o validate ("Success! The configuration is valid."). fmt deu exit 0 e checkov deu 10/0/2. Nenhum arquivo de código mudou desde a iteração 2: a prova veio de datas de modificação e git status, e a linha de base SHA256 foi registrada no relatório.

O código está aprovado. A ida para produção continua dependendo das ações humanas listadas abaixo, sobretudo do SEC-1.

## Entregue
- SQL:
  - `sql/01_staging/stg_pedidos.sql`: 1 linha por pedido, status normalizado, centavos INTEGER, PK em pedido_id, NOT NULL em valor_centavos, validação de versões superadas.
  - `sql/02_marts/fct_vendas_diarias.sql`: só PAGO, dia em UTC-3, valor exato.
  - `sql/02_marts/dim_clientes.sql`: cliente_id HMAC-SHA256, sem CPF, só pedidos válidos, coluna recorrente.
- Scripts:
  - `scripts/run_pipeline.py`: salt obrigatório, HMAC, fail-fast com ROLLBACK, raw idempotente, DATA_INICIO validado e parametrizado.
  - `scripts/run_tests.py`: HMAC independente, vetor RFC 4231, exige salt.
- Testes: 21 arquivos `tests/assert_*.sql` cobrindo BR-001..BR-015.
- Config:
  - `pipeline/config.ini` sem senha.
  - `.gitignore` com dev.db, .env*, *.tfstate*, .terraform/, *.tfplan e tfplan.
  - `README.md`.
  - `.squad/project.md`: gates de dados com `env SALT_CLIENTE_ID=salt-de-dev`; sec.iac obrigatório.
- Infra (`infra/main.tf`, `variables.tf`, `dev.tfvars`):
  - bucket raw sem acesso público (UBLA, PAP enforced), sem force_destroy, com versionamento de 30d (risco aceito);
  - SA com papéis mínimos e sem chave;
  - dataset sem delete_contents_on_destroy;
  - prevent_destroy no bucket e no dataset;
  - audit logs ADMIN_READ/DATA_READ/DATA_WRITE;
  - labels owner/env/dominio.
- Gerado na reavaliação, ainda **não versionado**: `infra/.terraform.lock.hcl` (google 6.12.0, só com o hash h1 de linux_amd64).
- Contexto: `.squad/context/regras.md` (BR-001..BR-015), `glossario.md`, `contexto.md`.

## CA → status
| CA | status |
|----|--------|
| CA-1..CA-28 | OK. CA-25..28 verificados por checkov e grep; CA-28 tem owner placeholder |
| CA-29 | **OK**: versões ok, fmt exit 0, init exit 0 via mirror, validate "Success!", checkov 10 passed / 0 failed / 2 skips inline justificados |
| CA-30..CA-37 | OK. Gates literais com exit 0 e 21/21; fail-fast provado em 15 cenários; git check-ignore exit 0 |

## NÃO VERIFICADO
- SHA256 e assinatura do binário do provider no mirror. O revisor não tinha acesso a /root/.terraform.d. A conferência com o SHA256SUMS foi feita pelo usuário. O provider aparece como "unauthenticated" (REV-6).
- Comparação criptográfica com o estado da iteração 2. Não havia linha de base antes; ela existe agora.
- `terraform plan` e o estado real da nuvem em acme-dados-dev (exigem credencial).
- sqlfluff e gitleaks (não instalados; gates não obrigatórios).
- Senha no histórico do git: só conferida pelo diff contra HEAD, sem `git log -S`.

## Premissas e riscos aceitos
- BR-013 (recorrente = 2+ pedidos pagos, sem janela) é PREMISSA até a Controladoria confirmar.
- BR-008 (frete) está PENDENTE e não bloqueia: o valor é usado como vem do ERP.
- D-8: versões antigas com CPF ficam retidas 30 dias no bucket raw. Risco aceito pelo usuário.
- O fail-fast também aborta por problema numa versão superada do pedido (BR-014 v4).
- Todos os cliente_id mudaram com o HMAC. O CRM ainda não tinha fixado IDs.
- Recomendações MÉDIA/BAIXA abertas:
  - SEC-2: separar datasets staging/marts.
  - SEC-4: state remoto.
  - SEC-5a: tamanho mínimo do salt fora de dev.
  - SEC-6: CPF na staging.
  - SEC-7b: CSV de amostra dentro do repo.
  - SEC-8: CMEK.
  - SEC-12/REV-3: saída dos testes em caso de falha.
  - BR-AUD-006.
  - REV-4: pré-voo.
  - REV-5: lock incompleto e não versionado.
  - REV-6: procedência do provider.
  - BR-AUD-007: project.md diz "Terraform >= 1.5".

## Ações humanas
1. **SEC-1 (ALTA):**
   - Rotacionar a credencial `svc_pipeline` do warehouse e guardar a nova no Secret Manager.
   - Reescrever o histórico antes de qualquer push: `git filter-repo --path pipeline/config.ini --invert-paths` ou recriar o repo.
2. **Lock do provider (RT-4 / REV-5):**
   - Gerar os hashes para as plataformas do time e do CI com acesso ao registry ou a um mirror delas: `terraform -chdir=infra providers lock -platform=linux_amd64 -platform=darwin_arm64`.
   - Versionar `infra/.terraform.lock.hcl`.
   - Registrar o SHA256 conferido do provider (REV-6).
3. **Salt de produção:**
   - Gerar por CSPRNG, por exemplo `python3 -c "import secrets;print(secrets.token_hex(32))"`.
   - Guardar no Secret Manager e injetar como `SALT_CLIENTE_ID`.
   - Nunca rodar extrato real com `salt-de-dev`.
4. **Antes do apply:**
   - Migrar o runtime da chave de SA para impersonação ou Workload Identity.
   - Conferir os auditConfigs existentes: `gcloud projects get-iam-policy acme-dados-dev --format=json`.
   - Confirmar a label owner.
   - Criar o bucket de state remoto.
   - Decidir a separação de datasets e os GRANTs do time de dados.
   - Criar o bucket de logs de acesso e o keyring KMS.
   - Rodar `terraform -chdir=infra plan -var-file=dev.tfvars -input=false` com credencial e fazer o `apply` revisado.
5. **Controladoria e DPO:** a Controladoria responde sobre frete (BR-008) e recorrente (BR-013). O DPO define a retenção do raw e dos logs de auditoria.
6. **Guardrails:** ajustar `.squad/guardrails.json` para casar "prod" só como palavra inteira. Hoje há falso positivo com "pronto" e "produção".
7. **Pré-voo (REV-4):** instalar sqlfluff e gitleaks, ou limitar o pré-voo aos gates obrigatórios.

## Métricas
- Iterações até aprovar: 2. Aprovação de primeira: não (0%).
- Achados abertos: 0 CRÍTICO, 1 ALTA (SEC-1, humano), 1 MÉDIA (REV-4), 4 BAIXA (REV-3, REV-5, REV-6, BR-AUD-006), além de recomendações humanas MÉDIA/BAIXA.
- Fechados:
  - Iteração 2: SEC-3, SEC-5c, SEC-7a, SEC-8 (prevent_destroy), SEC-9 (risco aceito), SEC-11, BR-AUD-002..005, REV-1, REV-2, H-3.
  - Reavaliação: BR-AUD-001.
- Testes: de 1 para 21.
- Gates no scorecard: 26 ok / 2 falha / 35 não verificados.
- Scorecard: `.squad/quality/scorecard.md`. O ledger só aceita novas linhas, então a reavaliação entrou como linhas novas de `revisao` e `final`. As somas por estágio no scorecard contam a iteração 2 em dobro.
