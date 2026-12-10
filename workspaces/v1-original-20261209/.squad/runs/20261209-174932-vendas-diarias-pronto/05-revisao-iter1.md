## RELATÓRIO revisor | run 20261209-174932-vendas-diarias-pronto | iteração 1
(salvo pelo líder; conteúdo do retorno do agente revisor)

STATUS: CONCLUIDO_COM_LACUNAS
VEREDITO: **BLOQUEADO**

RESUMO: Gates de dados e comandos dos CAs de dados reexecutados pelo revisor; batem com o relatado (data.build 0, idempotência 0 com raw=11, data.test 18/18, seção 3 do brief confere, CA-17b idêntico, CA-18 exit 2 x4 sem criar dev.db, CA-21 0 ocorrências, CA-22 injeção exit 2, prova negativa CA-5 exit 1, mutações B e C detectadas). CA-1..CA-23, CA-25..CA-28 e CA-30 OK. CA-24 NÃO VERIFICADO (comando literal negado). CA-29 NÃO ATENDIDO (terraform ausente). Não há CRÍTICO/ALTO corrigível por agente → sem ciclo de retrabalho; o que falta é humano.

### CA → status
| CA | status |
|----|--------|
| CA-1..CA-12, CA-14..CA-23, CA-25..CA-28, CA-30 | OK (CA-25..28 por análise estática; CA-23 OK na cópia de trabalho, histórico = SEC-1) |
| CA-13 | OK com lacuna BR-AUD-002 (lista fixa de colunas) |
| CA-24 | NÃO VERIFICADO → H-3 |
| CA-29 | NÃO ATENDIDO → BR-AUD-001 / H-1 |

### Achados novos
| ID | Sev | Problema | Dono |
|----|-----|----------|------|
| REV-1 | MÉDIA | Versionamento + lifecycle 30 dias no bucket raw (fora do plano I1-I4) mantém objetos apagados com CPF sem decisão de retenção (liga SEC-9) | humano |
| REV-2 | MÉDIA | Gates de dados no .squad/project.md:32-34 falham com exit 2 sem prefixo `env SALT_CLIENTE_ID=...` | humano/líder |
| BR-AUD-003 (evidência) | MÉDIA | Com conflito do 1006 o build publica ('2026-11-02', 4, 28650, '286.50'); com 19.9 em 1001 publica ('2026-11-01', 3, 5009, '50.09'); só os testes acusam | humano (H-4) |

ALTOS abertos: SEC-1 (humano), BR-AUD-001 (humano).

### Tickets de retrabalho (MÉDIA/BAIXA, não bloqueantes)
- RT-1 → eng-dados: `tests/assert_marts_colunas_texto_cobertas.sql` — falha se houver coluna TEXT em fct_*/dim_* fora da lista coberta por assert_marts_sem_valor_cpf.sql (hoje dim_clientes.cliente_id, dim_clientes.valor_total, fct_vendas_diarias.dia, fct_vendas_diarias.valor_total). Pronto: 19/19 OK em dev.db; em banco temporário com `ALTER TABLE dim_clientes ADD COLUMN email TEXT` falha citando dim_clientes.email. (origem BR-AUD-002)
- RT-2 → eng-dados: `tests/assert_timestamp_formato.sql` — criado_em_utc e atualizado_em_utc em raw casam com `YYYY-MM-DDTHH:MM:SSZ` (GLOB). Pronto: OK em dev.db; falha em banco temporário com '2026-11-02 12:00:00'. (origem BR-AUD-004)
- RT-3 → eng-dados: `*.tfplan` e `tfplan` no .gitignore. (origem SEC-7a)

### Decisões / ações humanas
- H-1 (CA-29, ALTA): instalar Terraform >= 1.5 e rodar `terraform -chdir=infra fmt -check -recursive` e `terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate` (exit 0), ou aceitar o risco por escrito.
- H-2 (SEC-1, ALTA): rotacionar credencial svc_pipeline; Secret Manager; reescrever histórico (git filter-repo) ou recriar repo antes de push.
- H-3 (CA-24): `git check-ignore dev.db .env terraform.tfstate` deve listar os três.
- H-4 (BR-AUD-003): (a) só expor marts após run_tests.py exit 0, ou (b) fail-fast: PK/UNIQUE em stg_pedidos.pedido_id e NOT NULL em valor_centavos.
- H-5 (SEC-5/D-2): manter sha256(salt‖cpf) ou trocar por HMAC-SHA256 antes de o CRM fixar IDs; salt de prod via CSPRNG no Secret Manager.
- H-6 (REV-2): prefixar gates de dados no project.md com `env SALT_CLIENTE_ID=<salt>`.
- H-7 (REV-1/SEC-9): manter ou não versionamento + retenção 30 dias no bucket raw.
- H-8 (antes de apply): migrar runtime da chave de SA para impersonação/Workload Identity; confirmar owner; decidir separação staging/marts (SEC-2); bucket de state (SEC-4); plan com credencial.

### NÃO VERIFICADO
- CA-24 literal (git check-ignore / git status --ignored negados); verificação Python do .gitignore bloqueada pelo hook squad-guard (falso positivo) — não contornado.
- CA-29, checkov, gitleaks, sqlfluff (ferramentas ausentes).
- Estado real da nuvem em acme-dados-dev.
