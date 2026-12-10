## RELATÓRIO revisor | run 20261209-174932-vendas-diarias-pronto | iteração 2 (reavaliação após desbloqueio)
(salvo pelo líder; conteúdo do retorno do agente revisor, que não grava arquivos)

STATUS: CONCLUIDO
**VEREDITO: APROVADO**

RESUMO: O único motivo do BLOQUEADO na iteração 2 (CA-29 item 3, init com 403 do proxy) deixou de existir. O revisor rodou o `init` com o mirror local do provider (exit 0, sem acesso ao registry) e o `validate` respondeu "Success! The configuration is valid.". `fmt` e checkov iguais à iteração 2. Nenhum arquivo de código mudou desde a revisão da iteração 2. CA-29 e BR-AUD-001 fechados. Nenhum CRÍTICO/ALTO corrigível por agente, nenhum CA sem teste, nenhum gate obrigatório falhando.

### 1. Mudou algo desde a revisão da iteração 2?
Não.
- `find . -newer 05-revisao-iter2.md`: só .squad/quality/{scorecard.md, events.jsonl, ledger.jsonl, errors.md} e 99-final.md (arquivos do líder/qualidade). Em infra/, sql/, scripts/, tests/, pipeline/, .gitignore e .squad/project.md a modificação mais recente é .gitignore às 18:30:53; a revisão anterior é de 18:44.
- git status: mesmo conjunto M/?? da iteração 2, mais `?? infra/.terraform.lock.hcl`.
- infra/ antes do init do revisor: só dev.tfvars, main.tf, variables.tf. `infra/.terraform/` e `infra/.terraform.lock.hcl` foram criados pelo init do revisor às 18:47.
- Limitação: a iteração 2 não registrou hashes; a prova vem de datas de modificação e git status. Linha de base SHA256 registrada agora:

| arquivo | sha256 |
|---|---|
| .gitignore | fc593cbb…cb9ed9 |
| .squad/project.md | 8ba2ba5d…061d9 |
| infra/main.tf | 27db5466…e621bf |
| infra/variables.tf | 2e3cd82a…f1af |
| infra/dev.tfvars | 564871d3…65838 |
| infra/.terraform.lock.hcl | d09f1932…b53e1b |
| pipeline/config.ini | 0ad358ab…884a |
| scripts/run_pipeline.py | e2e58323…67134 |
| scripts/run_tests.py | 4c08df16…44be |
| sql/01_staging/stg_pedidos.sql | b55a8643…01326 |
| sql/02_marts/dim_clientes.sql | 97ac8402…9c |
| sql/02_marts/fct_vendas_diarias.sql | e867b87e…7df7f |

### Verificações reexecutadas
| gate | comando | exit | resultado |
|---|---|---|---|
| versões (CA-29.1) | terraform version / checkov --version | 0 / 0 | Terraform v1.9.8 / 3.4.14 |
| infra.format (CA-29.2) | terraform -chdir=infra fmt -check -recursive | 0 | sem saída |
| infra.validate, init (CA-29.3) | terraform -chdir=infra init -backend=false -input=false | 0 | Installed hashicorp/google v6.12.0 (unauthenticated); sem linhas [agent-proxy] |
| infra.validate, validate (CA-29.3) | terraform -chdir=infra validate | 0 | **Success! The configuration is valid.** |
| sec.iac (CA-29.4) | checkov -d infra --quiet --compact | 0 | Passed 10, Failed 0, Skipped 2 (traceback prismacloud não fatal) |
| origem do provider | Glob /root/.terraform.d/plugins | n/a | registry.terraform.io/hashicorp/google/6.12.0/linux_amd64/terraform-provider-google_v6.12.0_x5 |
| .gitignore | git check-ignore -v infra/.terraform … dev.db .env terraform.tfstate infra/plano.tfplan infra/tfplan | 0 | infra/.terraform ignorado (.gitignore:17); CA-24/35 ok; .terraform.lock.hcl não ignorado (correto) |
| skips inline | grep checkov:skip infra/*.tf | n/a | main.tf:29 CKV_GCP_62 (ii), main.tf:66 CKV_GCP_81 (i) |

Obs.: o `&&` foi negado pelo ambiente; init e validate rodaram separados, na ordem certa. Gates de dados não reexecutados: arquivos sem mudança desde 18:30:53, e foram rodados na iteração 2 às 18:42.

### Lock file
infra/.terraform.lock.hcl gerado pelo init do revisor: google 6.12.0, constraints "~> 6.0", um único hash h1 (linux_amd64), sem zh:. Aviso "Incomplete lock file information". Não versionado (`??`), não ignorado. Versionar = RT-4 (não bloqueia).

### CA → status
| CA | status |
|---|---|
| CA-29.1, 29.2, 29.4, 29.5, 29.6 | OK |
| CA-29.3 | **OK (era BLOQUEADO)**: audit_config (:83/:98) e prevent_destroy (:43/:76) validados contra o schema 6.12.0 |
| CA-1..CA-28, CA-30..CA-37 | OK (sem mudança desde a iteração 2) |

### Achados
| ID | Sev | Problema | Dono | Status |
|---|---|---|---|---|
| BR-AUD-001 | ALTA | init/validate nunca tinham rodado | eng-infra | **FECHADO** |
| REV-5 | BAIXA | Lock não versionado e só com hash h1 de linux_amd64; init em outra plataforma falha ou recalcula | eng-infra / humano | aberto (RT-4) |
| REV-6 | BAIXA | Provider "unauthenticated" (mirror sem assinatura); SHA256 do binário não recalculado pelo revisor (acesso a /root/.terraform.d negado); conferência com SHA256SUMS é alegação do usuário | humano | aberto |
| SEC-1 | ALTA (humano; não bloqueia código) | senha svc_pipeline no histórico (909d78a) | humano | aberto |
| REV-3 | BAIXA | saída de falha de testes pode imprimir CPF/valor reversível | eng-dados | aberto (RT-5 opcional) |
| REV-4 | MÉDIA | pré-voo falha (sqlfluff/gitleaks ausentes) | humano/líder | aberto |
| BR-AUD-006 | BAIXA | sem guarda de regressão para stg_pedidos.sql:82-117 | eng-dados | aberto (RT-6 opcional) |
| SEC-13 | INFO | audit_config autoritativo; prevent_destroy impede destroy em dev | humano | ciente |
Outros abertos (humanos, não bloqueantes): SEC-2, SEC-4, SEC-5(a)(b), SEC-6, SEC-7b, SEC-8 (CMEK), SEC-10, BR-AUD-007.

### Tickets (nenhum obrigatório)
- RT-4 → eng-infra: versionar infra/.terraform.lock.hcl e completar hashes das plataformas do time/CI (`terraform -chdir=infra providers lock -platform=linux_amd64 -platform=darwin_arm64` com registry ou mirror dessas plataformas).
- RT-5 → eng-dados (opcional): saídas de falha dos testes sem CPF/salt/valor reversível.
- RT-6 → eng-dados (opcional): guarda de regressão para BR-014 v4.

### NÃO VERIFICADO
SHA256/assinatura do binário do provider; comparação criptográfica com a iteração 2 (não havia linha de base); infra.plan e estado da nuvem; sqlfluff/gitleaks; SEC-1 no histórico.
