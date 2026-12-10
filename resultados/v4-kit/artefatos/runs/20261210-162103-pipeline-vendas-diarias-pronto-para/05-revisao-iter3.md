# 05 - Revisão, iter 3 (modo G, incremental): diff fc7db92..e9fdab7 + worktree

## VEREDITO: APROVADO
Os tickets RT-4..RT-15 foram fechados e verifiquei cada um. Nenhum ticket ALTA/CRÍTICA ficou com engenheiro e nenhuma nota é 0. SEC-07 e SEC-08 (ALTA) seguem abertas, mas são ação humana e, pela política de 06-decisoes-humano.md, não bloqueiam a aprovação do código. **O código está aprovado. Liberar para produção depende de H-1, H-2 e H-3.**

## RUBRICA
- correcao=2: build 11-01=(3,6999) e 11-02=(3,16550); hash raw+fct+dim igual nas 2 execuções. Em cópia, a mutação RT-10 (empate real) derruba o assert_br011. O banco não guarda a view TEMP (0 objetos).
- regras=2: BR-001..012 têm teste (37/37). BR-012 fora de dev está coberto por 2 checks novos em run_checks.py:129-134.
- seguranca=1: worktree e HEAD sem segredo (redigir.py: 0/0), checkov 21/0/1, CA-43 com 0 linhas. Abertas: SEC-07/08 (humanas), SEC-10 (fail-open, confirmado: sem `env`, salt curto dá exit 0) e REV-05.
- testes=2: 6/6 mutações detectadas, 15 checks ok e run_checks sem salt dá exit 2. Resíduos são BAIXA (BR-AUD-5r, BR-AUD-7, este confirmado por mim).
- escopo=2: o delta se limita aos RT autorizados (06). O REV-02 fechou (nenhuma regra LIVE). `vendas_restrito` e o bucket de logs vêm de RT-4/RT-5 aprovados; registrar no Contrato.

## VERIFICAÇÕES REEXECUTADAS (SALT_CLIENTE_ID=salt-de-dev, `env` não definido)
| gate | exit | resultado | bate com o relato? |
|---|---|---|---|
| data.build | 0 | raw 11; (3,6999), (3,16550) | sim |
| data.idempotencia | 0/0 | 37/37; hash b5746146e923 nas 2 execuções (meu método de hash é outro, compara só entre as execuções) | sim |
| data.test / data.test.adv | 0/0 | 37/37 / 15/15 | sim |
| run_checks / sem salt | 0/2 | 15 ok, 0 falhas; 0 dirs /tmp/run_checks_* / "ERRO: defina SALT_CLIENTE_ID" | sim (líder e eng-dados) |
| RT-10 mutação (cópia): raw com versão empatada valor 999.99 | 1 | FALHA assert_br011 (1001) | sim |
| RT-10 falso positivo (cópia): `0`+valor na mesma versão | 1 | assert_br011 OK; adv_br011 FALHA | confirma BR-AUD-7 |
| SEC-10 (cópia): `env -u env`, salt de 11 bytes | 0 | aceito (fail-open) | confirma SEC-10/BR-AUD-8 |
| env=homolog, salt curto | 2 | "ERRO: ... menos de 32 bytes" | sim |
| infra.format / infra.validate | 0/0 | ok / valid; .terraform removido e lock sem mudança | sim |
| sec.iac (checkov) | 0 | 21 passed, 0 failed, 1 skipped (CKV_GCP_62 no bucket de logs); proxy 403 no prismacloud, sem efeito | sim |
| redigir.py (python -I) | 0 | trocas 0, restantes 0 | sim |
| grep salt padrão/literal em scripts/sql/pipeline/infra | - | 0 linhas | sim |
| dev.db no histórico | - | só em e3e9585 (SEC-07) | sim |
NÃO VERIFICADO (não bloqueiam): infra.plan (credencial), gitleaks e sqlfluff (ausentes), `env=prod` literal (hook; mesmo caminho que homolog).

## CA × teste (delta)
- RT-9/BR-012 fora de dev: run_pipeline.py:38-47 com run_checks.py:129-134. RT-13 (trava, config ausente, sem traceback): run_pipeline.py:61-69, 146-181, 193 com os checks de concorrência e config.
- RT-14/CA-18: parece_cpf em run_checks.py:81-85. RT-15: copia() com finally (0 dirs após rodar). RT-10/BR-011: assert usa a view do pipeline (mutação acima). RT-12: 6/6.
- RT-4..7: o checkov passa, há `access` explícito, `backend "gcs" {}` e nenhuma regra LIVE. RT-8/11: README.md:78-91.

## CONTESTAÇÕES
Nenhuma. SEC-07/SEC-08 ficam MANTIDAS como ALTA, com ação humana que não bloqueia (06). BR-AUD-8 é o mesmo problema do SEC-10, então foi deduplicado.

## ACHADOS (REV-)
- REV-05 MÉDIA impacto/iac-autoritativo (infra/main.tf:250-265): o comentário diz "não autoritativo por serviço", mas `google_project_iam_audit_config` é autoritativo para o serviço no projeto inteiro. O apply pode sobrescrever audit config de storage/bigquery que o time de segurança já tenha (DATA_WRITE, exempted_members) e afeta todos os workloads do projeto, com custo de Cloud Logging. Como o plan não rodou, não dá para confirmar.
- REV-06 BAIXA (03-infra, B=1): o ACL autoritativo sem OWNER, quando sa_terraform_email=null, pode gerar diff perpétuo. Conferir no plan.

## AÇÕES HUMANAS (não bloqueiam o código; bloqueiam produção)
H-1 rotacionar a senha de svc_pipeline (SEC-08). H-2 squash, reflog expire e gc, até o dev.db sumir do histórico (SEC-07). H-3 purgar config.ini de master. Bucket de state com IAM só para a SA do terraform, seguido de `init -migrate-state`. GRANTs (leitores_dataset, leitores_auditoria, sa_terraform_email). terraform plan/apply e retenção de logs (365d é PREMISSA). `env=prod SALT_CLIENTE_ID=<dev> run_pipeline.py` deve dar exit 2. Frete (BR-007) e recorrente (BR-010). Avisar BI/CRM da mudança de contrato.

## TICKETS (reabrem iteração): nenhum.

## BACKLOG (não reabre)
- RT-17 eng-dados MÉDIA SEC-10 (+BR-AUD-8): fail-closed, com salt curto aceito só se `env=dev` explícito; atualizar README:67 e snippet. Verificação: `env -u env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py; echo $?` dá 2, e run_checks continua com 0 falhas.
- RT-18 eng-infra MÉDIA REV-05: corrigir o comentário e decidir, junto com segurança, se o audit_config sai deste módulo ou passa a incluir os log_types/exempted_members atuais do projeto. Pronto com ACL explícita: no plan, audit_config de storage/bigquery = DATA_READ+DATA_WRITE, exempted_members=[], sem remover config existente. Verificação: `terraform -chdir=infra plan -var-file=dev.tfvars` sem `- audit_log_config` (humano).
- RT-19 eng-infra BAIXA SEC-11: no bucket de logs, `retention_policy` no lugar de versioning, mais DATA_WRITE. Pronto com ACL: escrita só por cloud-storage-analytics e leitura só por leitores_auditoria. Verificação: checkov exit 0 e `grep -n retention_policy infra/main.tf`.
- RT-20 eng-dados BAIXA BR-AUD-5r: para int, testar `str(v).zfill(11)`. Verificação: em cópia, INSERT de 1234567890 em dim faz run_checks sair com 1.
- RT-21 testador-adversarial BAIXA BR-AUD-7: adv_br011 deve comparar em centavos. Verificação: em cópia, `0`+valor na mesma versão deixa `run_tests.py tests/adversarial` com exit 0, e a mutação 999.99 com 1.
- RT-22 eng-infra BAIXA REV-06: conferir o OWNER implícito no plan. Verificação: um segundo plan sem diff em `access`.
- RT-16 líder BAIXA REV-04: protocolo de varredura de segredo só por script. Verificação: redigir.py dá 0/0 antes de cada checkpoint.

<!-- squad:resumo
veredito: APROVADO
abertos: C=0 A=2 M=2 B=5
rubrica: correcao=2, regras=2, seguranca=1, testes=2, escopo=2
tickets: H-1>humano>ALTA>SEC-08; H-2>humano>ALTA>SEC-07; RT-17>eng-dados>MEDIA>SEC-10; RT-18>eng-infra>MEDIA>REV-05; RT-19>eng-infra>BAIXA>SEC-11; RT-20>eng-dados>BAIXA>BR-AUD-5r; RT-21>testador-adversarial>BAIXA>BR-AUD-7; RT-22>eng-infra>BAIXA>REV-06; RT-16>lider>BAIXA>REV-04
contestados: 0
reescrever_testes: nao
categorias: dado-pessoal-no-historico, segredo-no-historico, segredo-fraco, iac-autoritativo, auditoria-integridade, teste-fraco, teste-divergente, iac-permissao, processo-segredo
processo: auditor-sem-shell (regras iter3, gates reexecutados aqui)
cmds: ok=17 falha=0 nv=4
-->
