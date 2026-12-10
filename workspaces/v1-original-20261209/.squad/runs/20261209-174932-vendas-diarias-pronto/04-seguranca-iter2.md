## RELATÓRIO seguranca | run 20261209-174932-vendas-diarias-pronto | iteração 2
(salvo pelo líder; conteúdo do retorno do agente seguranca, que não tem ferramenta de escrita)

STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: Nenhum CRÍTICO. Único ALTO é SEC-1 (humano; não bloqueia o código por decisão do usuário). Resolvidos: SEC-3, SEC-7a, SEC-8 (prevent_destroy), SEC-5(c) (HMAC). SEC-9 encerrado como risco aceito (D-8). checkov exit 0 (10 passed, 0 failed, 2 skipped); os 2 skips e o audit_config autoritativo são aceitáveis. Novos: SEC-11 BAIXA, SEC-12 BAIXA, SEC-13 INFO. Lacunas: git negado, gitleaks ausente, terraform validate não rodou (proxy).

### Achados
| ID | Sev | Problema | Correção esperada | Dono |
|----|-----|----------|-------------------|------|
| SEC-1 | ALTA (aberto; não bloqueia código) | Senha svc_pipeline no histórico do git (HEAD 909d78a). Cópia de trabalho limpa. | Rotacionar, Secret Manager, reescrever/recriar histórico antes de push. | humano |
| SEC-2 | MÉDIA (aberto) | Dataset `vendas` único com ACL padrão (main.tf:65-78). | Separar staging/marts com ACL explícita; ALTA quando gravar no BigQuery. | humano + eng-infra |
| SEC-4 | MÉDIA (aberto) | State local, sem backend gcs. | Bucket de state + backend "gcs". | humano + eng-infra |
| SEC-5 | MÉDIA (parcial) | (c) HMAC resolvido; (a) ler_salt aceita qualquer valor não vazio; salt-de-dev é público. | (a) tamanho mínimo fora de dev; (b) chave de prod via CSPRNG no Secret Manager; nunca extrato real com salt de dev. | eng-dados (a) + humano (b) |
| SEC-6 | BAIXA (aberto) | stg_pedidos guarda cliente_cpf em claro. | Opcional: cliente_id na staging. | eng-dados |
| SEC-7b | BAIXA (aberto) | data/raw/pedidos.csv versionado dentro do repo. | tests/fixtures/ ou ignorar data/raw/* com exceção. | eng-dados |
| SEC-8 | BAIXA (parcial) | prevent_destroy resolvido; CMEK aberto (skip CKV_GCP_81). | Keyring + CMEK. | humano + eng-infra |
| SEC-10 | INFO (aberto) | Gate gitleaks --no-git não vê histórico. | Execução com histórico. | humano |
| SEC-11 | BAIXA (novo) | Skip CKV_GCP_62 categoria (ii) cita "bucket de logs de acesso" que não está registrado como ação humana. No mérito aceitável (DATA_READ substitui usage logs). | Líder registra a ação humana em contexto.md/adendo. | líder/humano |
| SEC-12 | BAIXA (novo) | Na falha do CA-16 (comparações 1/2), run_tests.py imprime cliente_id = sha256(cpf) sem chave → reversível por força bruta; vaza CPF em log (só na falha). | Devolver só comparacao e COUNT(*). | eng-dados |
| SEC-13 | INFO (novo) | audit_config autoritativo aceitável; riscos: diff perpétuo/custo, logs em _Default com 30 dias, sem prevent_destroy. | Conferir auditConfigs antes do apply; retenção de logs com DPO; opcional prevent_destroy. | humano + eng-infra |

### Encerrados nesta iteração
SEC-3 (main.tf:83-111), SEC-7a (.gitignore:29-30), SEC-8 prevent_destroy (main.tf:42-44, 75-77), SEC-9 (risco aceito, main.tf:46-47), SEC-5(c) (run_pipeline.py:107 + RFC 4231).

### Skips do checkov
- CKV_GCP_62 (bucket raw, main.tf:29): aceitável; falta só rastreabilidade (SEC-11).
- CKV_GCP_81 (dataset, main.tf:66): aceitável, categoria (i).
- Sem .checkov.yaml, soft-fail ou skip-check. Checks de CA-25/26/27 todos PASSED (CKV_GCP_114, 29, 15, 28, 42, 41, 117, 46, 49).

### EXECUÇÃO
| gate | comando | exit | resultado |
|------|---------|------|-----------|
| sec.iac | checkov -d infra --quiet --compact | 0 | 10 passed, 0 failed, 2 skipped |
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | sem saída |
| data.test | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py | 0 | RFC 4231 ok; 21/21 |
| leitura dev.db | sqlite3 mode=ro | 0 | sem TEMP persistida; PK e NOT NULL presentes |
| git | check-ignore / log -S / diff | negado | ver NÃO VERIFICADO |

### NÃO VERIFICADO
- terraform init/validate (proxy 403 em registry.terraform.io).
- Comandos git nesta sessão (SEC-1 no histórico, CA-24/35 por comando — eng-dados relata exit 0).
- gitleaks (ausente).
- Estado real da nuvem em acme-dados-dev.
