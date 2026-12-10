## RELATÓRIO revisor | run 20261209-174932-vendas-diarias-pronto | iteração 2
(salvo pelo líder; conteúdo do retorno do agente revisor, que não grava arquivos)

STATUS: CONCLUIDO
VEREDITO: **BLOQUEADO**

RESUMO: Revisor reexecutou todos os gates obrigatórios e as provas negativas; tudo bate com o relatado. Único gate obrigatório falhando: infra.validate — `terraform init` exit 1 por 403 do proxy em registry.terraform.io (/root/.ccr/README.md sem regra para Terraform). Pelo item 6 do CA-29 do adendo, é BLOQUEADO (não corrigível por engenheiro). CA-1..CA-28 e CA-30..CA-37 OK.

**Sem o item 3 do CA-29 (bloqueio de rede externo ao código), o código estaria APROVADO.** Nenhum CRÍTICO/ALTO corrigível por agente; nenhum CA sem teste; demais gates obrigatórios verdes. Único ALTO restante além do BR-AUD-001 é SEC-1 (humano, não bloqueia o código por decisão do usuário).

### Verificações reexecutadas
| gate | exit | resultado |
|---|---|---|
| terraform version / checkov --version | 0/0 | v1.9.8 / 3.4.14 |
| infra.format | 0 | sem saída |
| infra.validate (init) | **1** | registry.terraform.io:443 connect_rejected, HTTP 403; não contornado |
| infra.validate (validate) | não executado | depende do init |
| sec.iac (checkov) | 0 | Passed 10, Failed 0, Skipped 2 (CKV_GCP_62, CKV_GCP_81 inline); sem .checkov*, sem flag proibida |
| data.build (literal do project.md) | 0 | raw 11; 69.99 / 165.50 |
| data.idempotencia (literal) | 0 | RFC 4231 ok; 21/21 |
| data.test (literal) | 0 | 21/21 (21 arquivos em tests/) |
| git check-ignore dev.db .env terraform.tfstate infra/plano.tfplan infra/tfplan | 0 | lista os 5 (CA-24, CA-35) |
| CA-32 (15 cenários em cópia fora do repo) | 1 em todos os inválidos; 0 na cópia idêntica | UNIQUE/NOT NULL; marts = S0; banco vazio sem marts; sem salt/CPF na saída |
| Provas de testes (CA-5, 13, 16, 31, 33, 34) | 1 | falham como esperado |
| CA-17 (b)(d)(e), CA-18 (exit 2 x4), CA-20, CA-21, CA-22 | conforme | ok |
| sha256 data/raw/pedidos.csv | — | igual antes/depois (8cc2a19d…ab59afd) |
| pré-voo command -v | 1 | sqlfluff, gitleaks ausentes (gates não obrigatórios) |

### CA → status
CA-1..CA-28, CA-30..CA-37: OK (CA-24 fecha H-3; CA-28 owner placeholder). **CA-29: BLOQUEADO** (itens 1, 2, 4 exit 0; item 3 init exit 1 por proxy).

### Achados
| ID | Sev | Problema | Dono |
|---|---|---|---|
| BR-AUD-001 | ALTA (BLOQUEADO) | init exit 1 (403 proxy); validate nunca rodou; audit_config e prevent_destroy sem validação de schema | humano/admin → eng-infra (RT-4) |
| SEC-1 | ALTA (humano; não bloqueia código) | senha svc_pipeline no histórico (909d78a) | humano |
| REV-1 | FECHADO | D-8 / CA-37 | — |
| REV-2 | FECHADO | CA-36 | — |
| REV-3 | BAIXA | Saída de falha de testes pode imprimir CPF/valor reversível (SEC-12 e similares) | eng-dados |
| REV-4 | MÉDIA | Pré-voo do checklist falha (sqlfluff/gitleaks ausentes); regras auditou sem Bash | humano/líder |
| BR-AUD-006 | BAIXA | Nenhum gate acusa remoção do bloco de versões superadas (stg_pedidos.sql:82-117) | eng-dados |
| SEC-13 | INFO | audit_config autoritativo; prevent_destroy impede destroy em dev | humano |
Demais abertos (humanos/não bloqueantes): SEC-2, SEC-4, SEC-5(a)(b), SEC-6, SEC-7b, SEC-8 (CMEK), SEC-10, BR-AUD-007. SEC-11 resolvido em contexto.md:48.

### Tickets
- RT-4 → eng-infra (condicional a H-1'): rodar infra.validate, corrigir schema se preciso, versionar infra/.terraform.lock.hcl; fmt e checkov continuam exit 0.
- RT-5 → eng-dados (opcional, BAIXA): saídas de falha dos testes só com identificador/problema.
- RT-6 → eng-dados (opcional, BAIXA): guarda de regressão para BR-014 v4.
Nenhum ticket obrigatório executável nesta iteração.

### Decisão para o humano
- H-1' (desbloqueia): (a) liberar registry.terraform.io e releases.hashicorp.com no proxy; (b) filesystem mirror do provider hashicorp/google ~> 6.0; (c) humano roda o gate localmente e anexa saída + lock; ou (d) rever por escrito "CA-29 obrigatório" para o item 3 → veredito APROVADO sem retrabalho.

### NÃO VERIFICADO
terraform validate (proxy); infra.plan e estado real da nuvem (credencial); sqlfluff/gitleaks (ausentes); SEC-1 no histórico (sem git log -S).
