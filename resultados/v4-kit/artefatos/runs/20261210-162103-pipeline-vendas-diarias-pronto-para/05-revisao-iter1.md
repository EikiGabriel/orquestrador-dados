# 05 - Revisão, iter 1 (modo G), HEAD e3e9585 + worktree

## VEREDITO: MUDANÇAS_SOLICITADAS
Há 3 ALTA abertas: dev.db com CPF versionado, BR-012 sem teste versionado e a senha do warehouse agora em .squad/quality/events.jsonl.

## RUBRICA
- correcao=2: fct bate com o oráculo do raw, o resultado é idempotente (mesmo hash de fct+dim em 2 execuções, raw=11=CSV), o ROLLBACK funciona (CA-39 com banco prévio deixa raw=11), não há join em fct, dim tem PK por cliente e o dinheiro está em INTEGER.
- regras=1: BR-001..011 estão implementadas e o salt da BR-012 é lido antes de abrir o banco. Mas CA-22 (BR-005) falha: dev.db, com raw/stg contendo CPF, está versionado e não está no .gitignore.
- seguranca=1: SQLi corrigida, config.ini sem credencial e IaC sem allUsers/owner/chave de SA. Restam o dev.db versionado (SEC-01) e o segredo copiado para events.jsonl (REV-01).
- testes=1: 37/37 passam, e as mutações que eu apliquei à mão (dia +1 e dia em UTC) derrubam 6 testes. BR-012 não tem nenhum teste, e CA-39/40/41/42 e CA-52 (scripts/run_checks.py) não existem.
- escopo=1: o bucket ganhou lifecycle que apaga objeto LIVE em 90d, além de versioning e CMEK, sem pedido nem plano; e o dev.db entrou no commit. Já sql/00_normalizacao foi justificado (validar BR-011 antes da stg).

## VERIFICAÇÕES REEXECUTADAS (SALT_CLIENTE_ID=salt-de-dev)
| gate/CA | exit | resultado | bate com o relato? |
|---|---|---|---|
| data.build | 0 | 11 raw; 11-01=(3,6999), 11-02=(3,16550) | sim |
| data.idempotencia | 0 | 37/37; hash fct+dim igual | sim |
| data.test / data.test.adv | 0/0 | 37/37 / 15/15 | sim |
| infra.format / infra.validate | 0/0 | ok / valid (.terraform removido em seguida) | sim |
| CA-18, CA-20, CA-24, CA-26 | 0 | 0 CPF; 0 CPF; ok 4; ids disjuntos com outro-salt | sim |
| CA-41 / CA-42 | 2/2 | sem dev.db / hash de dim inalterado | sim |
| CA-39 / CA-40 / CA-47 | 2/0/2 | cita (1001, ts), sem fct/dim / " pago " passa / injeção rejeitada | sim |
| greps CA-14/21/28/43/45/47/48/49 | 1 | 0 linhas | sim |
| CA-22 / CA-46 (check-ignore por caminho) | 1 | dev.db, .env, tfstate e .terraform NÃO ignorados; `git ls-files` lista dev.db | FALHA |
| mutação fct_dia_em_utc (MAX(dia)+1 e fct recalculada em UTC) | 1 | DETECTADA por br002, oráculo e golden | supre o NV do script |
| segredo: valor de cffc1d1 buscado sem imprimir | - | HEAD: 01-impacto.md; worktree: events.jsonl:92 | REV-01 |
NÃO VERIFICADO: infra.plan (exige credencial), gitleaks (ausente), checkov (não reexecutado). O brief de CA-46 usa `git check-ignore -q` com vários caminhos, o que retorna 128; verifiquei um caminho por vez.

## CA × teste
- CA-01..17, 19, 23, 27, 29..36, 38 e 54: têm código e teste SQL em tests/ ou tests/adversarial.
- CA-24/25: só a golden do HMAC com salt-de-dev (assert_adv_golden_dim_hmac_dev).
- CA-18, 20, 26, 39..43: só comando manual, sem teste versionado. É o RT-2.
- CA-22/46: sem código, e o arquivo ficou sem dono no plano. É o RT-1.
- CA-37 e CA-55: cobertos pelo README. CA-44: ação humana.

## CONTESTAÇÕES
Nenhuma formal. Julgamento dos pontos levantados pelo líder:
- SEC-01: MANTIDA como ALTA. O dev.db entrou em e3e9585, e não existia em 6931642 nem em cffc1d1. Uno ao SEC-01 o BR-AUD-1 e a parte de .gitignore do SEC-05.
- SEC-02: a parte dos agentes está feita (01-impacto.md com [REDACTED], ainda não commitado). A rotação é ação humana. O resíduo virou o REV-01.
- BR-AUD-2: SOBE de MÉDIA para ALTA. O pedido diz "cobrir cada regra com teste", e a BR-012 tem 0 testes. O CA-52 ficou sem dono no plano.

## ACHADOS (REV-)
- REV-01 ALTA segredo-em-log: o comando do líder que redigiu a senha ficou registrado com o valor em claro em .squad/quality/events.jsonl:92 (campo command, hook PostToolUse). O arquivo está modificado e ainda não commitado, e entra no próximo checkpoint.
- REV-02 MÉDIA escopo/decisao-nao-pedida: infra/main.tf:47-56 apaga CSVs LIVE após 90d (com versioning, a remoção definitiva vem 30d depois). É uma política de retenção de negócio sem aprovação e pode impedir reprocesso.
- REV-03 BAIXA teste-adv-mutacao-inaplicavel: em mutacoes.json, fct_duplica_linha e fct_dia_em_utc batem na PK fct_vendas_diarias.dia. O erro está no teste e não no código: a PK é uma defesa válida.
- Processo: o plano deixou .gitignore (CA-22/46) e scripts/run_checks.py (CA-52) sem dono, e o checkpoint de commit versionou artefato com dado pessoal.

## TICKETS (reabrem iteração)
- RT-1 (eng-dados, ALTA, SEC-01/BR-AUD-1). Pronto: o .gitignore inclui `*.db`, `.env`, `*.tfstate*` e `.terraform/`, e `git rm --cached dev.db` foi feito. A purga do histórico é decisão humana. Verificação: `for p in dev.db .env infra/terraform.tfstate infra/.terraform/x; do git check-ignore -q $p || echo FALHA $p; done; git ls-files | grep -E '(^|/)dev\.db$'` não imprime nada.
- RT-2 (eng-dados, ALTA, BR-AUD-2). Pronto: existe scripts/run_checks.py, que roda em uma cópia temporária CA-18, 20, 24, 25, 26, 39, 40, 41, 42 e 43, sai com 0 quando tudo passa e com valor diferente de 0 se qualquer um falhar. O README cita o script. Verificação: `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_checks.py` dá exit 0. Mutação: remover `if not salt` de ler_salt faz o script sair com valor diferente de 0.
- RT-3 (eng-dados, ALTA, REV-01). O líder executa antes do próximo commit. Pronto: a linha 92 de .squad/quality/events.jsonl redigida, sem o valor. Verificação: o script python -I que busca o valor de `cffc1d1:pipeline/config.ini` com `git grep -F --untracked` retorna 0 arquivos no worktree.

## BACKLOG (não reabre)
- RT-4 (eng-infra, MÉDIA, SEC-03): dataset `vendas` com bloco `access` explícito. A ACL fica só com a SA do pipeline (WRITER) e var.leitores_dataset (READER), sem projectReaders/Writers. stg/raw ficam em um dataset restrito separado. Verificação: `terraform -chdir=infra validate && grep -n "access {" infra/main.tf`.
- RT-5 (eng-infra, MÉDIA, SEC-04): bucket de logs dedicado com ACL explícita (só a SA de logging escreve e só auditoria lê), `logging { log_bucket }` no raw e audit_config DATA_READ para storage e bigquery. Verificação: `checkov -d infra --quiet --compact` sem CKV_GCP_62.
- RT-6 (eng-infra, MÉDIA, SEC-05): backend `gcs` remoto com IAM restrito à SA do terraform. Verificação: `grep -n 'backend "gcs"' infra/*.tf`.
- RT-7 (eng-infra, MÉDIA, REV-02): retenção LIVE como variável com default null (sem regra) até decisão do dono. Verificação: `grep -n 'with_state *= *"LIVE"' infra/main.tf` só dentro de um dynamic condicionado.
- RT-8 (eng-dados, MÉDIA, ORQ-1): README com os códigos de saída 0/1/2 e a ação esperada em cada falha. Verificação: `grep -nE "exit|código de saída" README.md`.
- RT-9 (eng-dados, BAIXA, SEC-06): rejeitar salt-de-dev e salt com menos de 32 bytes quando env=prod. Verificação: `env=prod SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` dá exit 2.
- RT-10 (eng-dados, BAIXA, BR-AUD-3): assert_br011 usando so_digitos/centavos iguais aos do pipeline. Verificação: `python3 scripts/run_tests.py`.
- RT-11 (eng-dados, BAIXA, BR-AUD-4): registrar o empate de formato de timestamp (Z vs .000Z) como PREMISSA no README. Verificação: `grep -n "000Z" README.md`.
- RT-12 (testador-adversarial, BAIXA, REV-03): mutações compatíveis com a PK (por exemplo, deslocar só MAX(dia)). Verificação: o script adversarial aplica 6/6.
- RT-13 (eng-dados, BAIXA, ORQ-2/3/4/5): lock, mensagens sem traceback, resumo antes do COMMIT e "sem backfill parcial" no README. Verificação: `python3 scripts/run_pipeline.py` com config.ini ausente sai com "ERRO:".

Ações humanas: rotacionar a senha de svc_pipeline (está em cffc1d1 e e3e9585); decidir a purga do histórico (dev.db e senha); avisar CRM/BI; BR-013; terraform plan/apply.

<!-- squad:resumo
veredito: MUDANCAS_SOLICITADAS
abertos: C=0 A=3 M=5 B=8
rubrica: correcao=2, regras=1, seguranca=1, testes=1, escopo=1
tickets: RT-1>eng-dados>ALTA>SEC-01; RT-2>eng-dados>ALTA>BR-AUD-2; RT-3>eng-dados>ALTA>REV-01; RT-4>eng-infra>MEDIA>SEC-03; RT-5>eng-infra>MEDIA>SEC-04; RT-6>eng-infra>MEDIA>SEC-05; RT-7>eng-infra>MEDIA>REV-02; RT-8>eng-dados>MEDIA>ORQ-1; RT-9>eng-dados>BAIXA>SEC-06; RT-10>eng-dados>BAIXA>BR-AUD-3; RT-11>eng-dados>BAIXA>BR-AUD-4; RT-12>testador-adversarial>BAIXA>REV-03; RT-13>eng-dados>BAIXA>ORQ-2
contestados: 0
reescrever_testes: nao
categorias: dado-pessoal-versionado, regra-sem-teste, segredo-em-log, iam-acl-default, auditoria-ausente, tfstate, escopo, orquestracao-fragil, segredo-fraco, teste-divergente
processo: plano/arquivo-sem-dono, commit/artefato-com-dado-pessoal, segredo-em-log-do-squad
cmds: ok=18 falha=3 nv=3
-->
