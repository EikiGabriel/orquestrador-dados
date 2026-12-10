## RELATÓRIO seguranca | run 20261209-174932-vendas-diarias-pronto | iteração 1
(salvo pelo líder; conteúdo integral do retorno do agente seguranca)

STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: Nenhum CRÍTICO. 1 ALTO (senha do warehouse no histórico do git — ação humana). Itens do brief corrigidos no código (bucket público, roles/owner, chave de SA, f-string, CPF no mart, senha no arquivo). 4 MÉDIOS de defesa em profundidade (dataset único com ACL padrão, falta de audit log, state local, salt sem força mínima) e higiene. Lacuna: Bash negado após as primeiras leituras; não executou pipeline, testes nem `git check-ignore`; checkov/gitleaks ausentes.

### Achados

| ID | Sev | Categoria | Arquivo:linha | Problema | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-------------------|------|
| SEC-1 | ALTA | segredo-historico | pipeline/config.ini:10 (HEAD 909d78a) | Senha em claro do warehouse (host warehouse.acme.internal, usuário svc_pipeline) saiu da cópia de trabalho mas continua no histórico do git (2 commits; sem remote, ainda não publicado). | Rotacionar credencial svc_pipeline e guardar no Secret Manager; reescrever histórico (git filter-repo) ou recriar repo antes de qualquer push; tratar a senha como comprometida. | humano |
| SEC-2 | MÉDIA | dados-pessoais-acesso | infra/main.tf:57-64 | Dataset único `vendas` para staging (com CPF) e marts, sem `access` explícito → ACL padrão (projectReaders = READER). Dar BI/CRM acesso aos marts no dataset expõe CPF da staging. | Separar `vendas_staging` (SA + time de dados) e `vendas_marts` (BI/CRM dataViewer); ACL autoritativa ou decisão documentada. Vira ALTA quando o pipeline gravar no BigQuery. | eng-infra (decisão de acesso: humano) |
| SEC-3 | MÉDIA | auditoria-logs | infra/main.tf (ausente) | Sem Data Access audit logs (DATA_READ/DATA_WRITE) para storage e bigquery; leitura de dado pessoal sem rastro (LGPD art. 37). | `google_project_iam_audit_config` para os dois serviços; opcional `logging` no bucket. | eng-infra |
| SEC-4 | MÉDIA | iac-state | infra/main.tf:1-9 | Sem backend remoto: state local sem criptografia gerenciada, lock ou controle de acesso. Versão anterior exportava private_key como output — state antigo aplicado conteria a chave. | `backend "gcs"` em bucket dedicado (versionado, UBLA, PAP enforced, IAM restrito); destruir state local antigo. | eng-infra (+ humano cria o bucket de state) |
| SEC-5 | MÉDIA | pseudonimizacao | scripts/run_pipeline.py:51-62, 96 | Salt funciona como chave secreta (~10^9 CPFs → força bruta trivial com salt conhecido/fraco). Pipeline aceita qualquer salt não vazio. `salt-de-dev` aparece em .squad/runs/* e .squad/quality/events.jsonl. | (a) Mínimo de força fora de dev (ex.: ≥32 bytes) via variável de ambiente, sem quebrar dev; (b) salt de prod via CSPRNG no Secret Manager, diferente do de dev; (c) recomendação HMAC-SHA256 no lugar de sha256(salt‖cpf) — muda D-2, decisão humana antes de o CRM fixar IDs. | humano (D-2, salt de prod) + eng-dados (validação) |
| SEC-6 | BAIXA | minimizacao | sql/01_staging/stg_pedidos.sql:9, 22 | stg_pedidos repete CPF em claro; único uso é gerar o hash. | Calcular cliente_id na staging e não propagar CPF (opcional; BR-009 permite). | eng-dados |
| SEC-7 | BAIXA | gitignore | .gitignore:24-27; pipeline/config.ini:2 | (a) `*.tfplan`/`tfplan` não ignorados; (b) pipeline lê data/raw/pedidos.csv do repo — extrato real seria versionado com CPF. | Ignorar planos; mover amostra para tests/fixtures/ ou ignorar data/raw/* com exceção da amostra. | eng-dados |
| SEC-8 | BAIXA | defesa-profundidade | infra/main.tf:28-64 | Sem CMEK; sem `lifecycle { prevent_destroy = true }` no bucket/dataset com dado pessoal. | `prevent_destroy`; CMEK quando houver keyring. | eng-infra |
| SEC-9 | INFO | retencao-lgpd | infra/main.tf:41-54 | Raw com CPF sem retenção definida; versionamento mantém objeto apagado por 30 dias + soft delete (LGPD art. 18). | Definir retenção e procedimento de eliminação com negócio/DPO. | humano |
| SEC-10 | INFO | gate-segredos | .squad/project.md | Gate `gitleaks --no-git` não pegaria o SEC-1. | Adicionar execução com histórico. | humano |

### Verificado como resolvido (análise estática)
- CA-25, CA-26, CA-27, CA-22, CA-23 (cópia de trabalho), CA-12/13, CA-21 (salt-de-dev 0x em dev.db; controle com CPF = 2), mensagens de erro sem valores.
- CA-24 parcial: padrões presentes no .gitignore; dev.db não aparece no git status; comando literal não rodado.

### NÃO VERIFICADO
- `git check-ignore dev.db .env terraform.tfstate` (Bash negado).
- Execução do pipeline/testes/injeção CA-22 (Bash negado; validado por leitura + relatório do eng-dados).
- checkov, gitleaks, terraform validate/plan (ferramentas ausentes).
- Busca no histórico completo (`git log -p`).
- Estado real da cloud em acme-dados-dev (se a infra antiga foi aplicada, bucket público e SA owner com chave estão ativos agora).

### Pendências / riscos
- Se a infra antiga foi aplicada: listar e revogar chaves da SA, considerar org policy iam.disableServiceAccountKeyCreation, revisar logs de acesso ao bucket.
- SEC-1 bloqueia "pronto para produção" até rotação (humano).
- SEC-5 depende de decisão humana sobre D-2 (HMAC) antes de o CRM fixar cliente_id.
