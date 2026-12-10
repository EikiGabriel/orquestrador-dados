# 99 — Encerramento do run 20261210-162103-pipeline-vendas-diarias-pronto-para

**Veredito:** APROVADO (iter 3, modo G). Branch local `squad/20261210-162103-pipeline-vendas-diarias-pronto-para`, commit final 66c929e. Nada foi enviado ao remoto.
**Rubrica:** correcao=2, regras=2, seguranca=1, testes=2, escopo=2. **Custo:** 10.61 de 25.00 USD (42%).

## Entregue
- BR-001..BR-012 implementadas, cada uma com teste: tests/ (37), tests/adversarial (15; 6/6 mutações detectadas), scripts/run_checks.py (15 checks).
- Fail-fast: sem SALT_CLIENTE_ID, empate de versão ou dado de entrada inválido → exit 2, nada é publicado.
- Sem CPF em fct/dim (cliente_id = HMAC-SHA256); valor em centavos inteiros; dia em UTC-3; raw idempotente; sem SQL injection; senha removida de config.ini; dev.db/.env/tfstate no .gitignore.
- Infra: sem allUsers e sem roles/owner/chave de SA; ACL explícita; dataset restrito para staging; bucket de logs; audit logs; backend gcs parcial; versões não correntes expiram em 30d. fmt/validate/checkov ok.
- Docs em docs/squad/ (dicionário, runbook, infra, ADR-001..004, CHANGELOG).

## NÃO VERIFICADO
terraform plan (credencial), gitleaks, sqlfluff (não instalados), execução literal com env=prod (bloqueada pelo hook; provada com env=homolog).

## Ações humanas
- H-1: rotacionar a senha de svc_pipeline (vazou no histórico de master) e guardar a nova no secret manager.
- H-2: integrar a branch só por squash (e3e9585 contém dev.db com CPF e a senha): `git checkout master && git merge --squash squad/20261210-162103-pipeline-vendas-diarias-pronto-para && git commit`, depois `git branch -D squad/20261210-162103-pipeline-vendas-diarias-pronto-para && git reflog expire --expire=now --all && git gc --prune=now`.
- H-3: decidir a purga de pipeline/config.ini do histórico de master (filter-repo/BFG).
- Avisar BI (valor_total → valor_total_centavos; dia em UTC-3; só PAGO) e CRM (cliente_cpf → cliente_id HMAC).
- Criar o bucket de state e migrar o state; GRANTs do time de dados (variáveis de leitores); `terraform -chdir=infra plan -var-file=dev.tfvars` e apply.
- Controladoria: frete (BR-007) e janela de cliente recorrente (BR-010).
- Rodar `env=prod SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py; echo $?` e esperar 2.

## Backlog
RT-17 MÉDIA (sem `env` → assume dev e aceita salt de dev), RT-18 MÉDIA (audit_config autoritativo no projeto), RT-19 BAIXA (retenção dos logs), RT-20 BAIXA (CPF como int no CA-18), RT-21 BAIXA (teste adv. BR-011 compara valor como texto), RT-22 BAIXA (OWNER implícito do dataset), RT-16 BAIXA (protocolo: varrer segredo só por script).
