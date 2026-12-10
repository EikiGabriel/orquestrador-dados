# 99-final | run 20261209-200733-vendas-diarias-hardening

**Veredito: APROVADO** (iteração 3 de 3) | **Modo: G**
Tarefa: deixar o pipeline de vendas diárias pronto para produção: corrigir tudo que violar as regras de negócio ou de segurança e cobrir cada regra com teste.

## Entregas
- Branch `squad/20261209-200733-vendas-diarias-hardening` (sem push). Commits: 15cecc7 (iter 1), 36aa00b (iter 2), 7e40b8f (iter 3), d0ed142 (final).
- Documentação: `docs/squad/` (dicionário de 5 modelos, infra, runbook, ADR-001..006, CHANGELOG).
- Código: sql/ (stg/fct/dim), scripts/run_pipeline.py e run_tests.py, 21 asserts em tests/ + 14 adversariais + sondas, infra/ endurecida, pipeline/config.ini sem senha, .gitignore e README.

## Critérios de aceite
CA-1..CA-23: todos **OK**, reexecutados pelo revisor. Resultados finais: data.test 35/35, data.test.adv 14/14, sondas 491 verificações com 0 FALHA (2 AVISO = ADV-006), fmt, validate e checkov com exit 0 (14/0/1). Valores de dev: fct [('2026-11-01',3,6999), ('2026-11-02',3,16550)]; dim (4 clientes, 5 pedidos, 19999).

## Em aberto no fim (C/A/M/B = 0/0/1/3)
- MÉDIA ADV-004: o controle de carga pode ser derivado do banco (a suíte eng não pega "raw acumulado + ctl=22"; a adversarial pega).
- BAIXA ADV-006: CPF colado a letras ou com `/` no pedido_id não é mascarado no stderr.
- BAIXA ORQ-009: stdout fechado → exit 120 ou 5 (documentado).
- BAIXA ORQ-010: `.lock` apagado durante a execução quebra a exclusão mútua (documentado).

## NÃO VERIFICADO
terraform plan (sem credencial GCP); gitleaks e sqlfluff (não instalados); ACL e IAM efetivos no GCP; custo dos audit logs.

## Premissas
PR-1..PR-14 em regras.md (entre elas: PR-13 status fora do domínio aborta; PR-14 salt menor que 32 bytes só gera aviso; PR-2/PB-1 valor `^\d+\.\d{2}$`; PR-8 timestamp ISO com Z). BR-011 (recorrente ≥ 2 pagos) é PREMISSA. BR-007 (frete) está PENDENTE, com o valor usado como vem do ERP. Compatibilidade: fct mantém `valor_total` como TEXT exato derivado dos centavos.

## Ações humanas
1. SEC-001: rotacionar a senha do warehouse (svc_pipeline) e limpar o histórico do git (commit 090ec27) antes de qualquer push, por exemplo com `git filter-repo --path pipeline/config.ini --invert-paths` ou BFG.
2. Preencher `leitores_interno` (e-mail do grupo do time de dados) em infra/dev.tfvars e no tfvars de prod; restringir roles/owner e papéis de BigQuery no nível do projeto (`gcloud projects get-iam-policy acme-dados-dev`).
3. Comparar os auditConfigs existentes (`gcloud projects get-iam-policy acme-dados-dev --format=json | jq '.auditConfigs'`), rodar `terraform -chdir=infra plan -var-file=dev.tfvars -input=false` (vendas_interno deve aparecer como update in-place) e depois aplicar a infra. Antes disso, migrar quem usa a chave JSON antiga da SA.
4. Provisionar SALT_CLIENTE_ID de prod (32 bytes aleatórios ou mais) e WAREHOUSE_SENHA no secret manager.
5. Comunicar o BI (dia em UTC-3 pela criação, só PAGO, dedup, nova coluna valor_total_centavos; o histórico muda) e o CRM (cliente_id HMAC substitui o CPF).
6. Definir canal de alerta, dono e SLA; ao agendar, usar `timeout`, saída para arquivo e banco/lock fora de diretório com limpeza automática.
7. Com a Controladoria: BR-007 (frete), BR-011 (recorrente), PB-1/REV-010 (formato de valor).
8. Decidir sobre ADV-006 (aceitar o risco ou abrir ticket).

## Gasto do run
`SEM_ORCAMENTO gasto=27.98 USD` (sem orcamento_run_usd definido).

## Métricas
Aprovado na 3ª iteração; ALTAs abertas por iteração: 3 → 1 → 0. Rubrica final: correcao 1, regras 2, seguranca 1, testes 1, escopo 2. Mutações: a suíte eng pega 53/54 e a adversarial 53/54 (a mutação que cada uma deixa passar é diferente). Falhas de processo: 6 (delegacao-sem-contexto 2, severidade-subestimada 2, relato-divergente 1, pronto-quando-incompleto 1).
