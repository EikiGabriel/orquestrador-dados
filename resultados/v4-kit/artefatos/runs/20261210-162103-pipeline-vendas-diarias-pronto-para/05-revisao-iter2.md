# 05 - Revisão, iter 2 (modo G, incremental), diff e3e9585..fc7db92 + worktree

## VEREDITO: BLOQUEADO
Do lado dos engenheiros, o código está pronto: RT-1, RT-2 e RT-3 foram fechados e verificados, não há ticket ALTA para engenheiro e nenhuma nota é 0. O pedido, porém, é "pronto para produção", e continuam abertas duas ALTA (SEC-07 e SEC-08) que só se resolvem com decisão e ação humanas. São elas: escolher a forma de merge e a purga do histórico, e rotacionar a credencial. Pela regra, falta de decisão humana dá BLOQUEADO.

## RUBRICA
- correcao=2: o pipeline não mudou. O build dá 11-01=(3,6999) e 11-02=(3,16550), e o hash de raw+fct+dim é 51cb377e9d75 nas 2 execuções. run_checks.py roda em mkdtemp e não deixou /tmp/run_checks_*.
- regras=2: BR-001..012 têm teste versionado. A BR-012 passou a ser coberta pelo CA-41/42/43 em run_checks.py:73-129, e o CA-22 está resolvido (.gitignore:6-9, dev.db fora do tree).
- seguranca=1: o HEAD e o worktree estão limpos de segredo (0 trechos de 6 ou mais caracteres). Em aberto: SEC-07 e SEC-08 (humanas) e SEC-03..06 (backlog).
- testes=2: 37/37, 15/15 e run_checks com 11 ok. A mutação que remove `if not salt` derruba o CA-42 (exit 1). Ficam BR-AUD-5/6 e REV-03 (BAIXA).
- escopo=1: o delta da iter 2 está dentro do pedido. O tests/adversarial passou a ser versionado (veio do testador na iter 1) e o README ganhou 1 linha. Continua no entregável o lifecycle LIVE 90d (REV-02/RT-7), sem aprovação.

## VERIFICAÇÕES REEXECUTADAS (SALT_CLIENTE_ID=salt-de-dev)
| gate | exit | resultado | bate com o relato? |
|---|---|---|---|
| data.build | 0 | raw 11; (3,6999) e (3,16550) | sim |
| data.idempotencia | 0/0 | 37/37; hash 51cb377e9d75 = 51cb377e9d75 | sim |
| data.test / data.test.adv | 0/0 | 37/37 / 15/15 | sim |
| run_checks / sem salt | 0/2 | 11 ok, 0 falhas / "ERRO: defina SALT_CLIENTE_ID" | sim (líder e eng-dados) |
| mutação de ler_salt (cópia em mktemp) | 1 | FALHA CA-42 | sim |
| RT-1: check-ignore em 4 caminhos; ls-files dev.db | -/1 | nada impresso; dev.db local mantido | sim |
| CA-43: grep salt literal em scripts/sql/pipeline/infra | 1 | 0 linhas | sim |
| infra.format / infra.validate | 0/0 | ok / valid (infra sem mudança na iter 2; .terraform removido) | sim |
| varredura de segredo (python -I, valor lido de cffc1d1, sem imprimir) | 0 | worktree 0; fc7db92 limpo; e3e9585: 01-impacto.md inteira + events.jsonl trecho de 6; 6931642/cffc1d1: config.ini inteira; dev.db só em e3e9585; sem remoto | sim (SEC-07/08/09) |
NÃO VERIFICADO: infra.plan (exige credencial), gitleaks (ausente), checkov (não reexecutado, a infra não mudou).

## CA × teste (delta)
- CA-18, 20, 24, 25, 26, 39, 40, 41, 42, 43 e 52: cobertos por scripts/run_checks.py, versionado e com mutação que o derruba. O RT-2 está fechado.
- CA-22/46: cobertos por .gitignore e pelo comando RT-1. A cobertura dos demais CAs é a da iter 1, sem regressão (37/37 e 15/15).

## CONTESTAÇÕES
Nenhuma dos engenheiros. Julgamento do que o líder pediu:
- SEC-09: RESOLVIDO. A varredura no worktree, fora de .git, dá 0 ocorrências, inclusive em events.jsonl. Fecha também a reincidência do REV-01.
- SEC-07: MANTIDA como ALTA, confirmada (dev.db com CPF e a senha só em e3e9585, branch local, sem remoto). Concordo que é ação humana e não ticket de engenheiro: um agente não pode decidir merge nem reescrever refs.
- SEC-08: MANTIDA como ALTA, pré-existente em master. Rotacionar credencial está fora do escopo dos agentes (project.md), então é ação humana. Ela bloqueia produção, porque a credencial continua válida.
- BR-AUD-2 e SEC-01: FECHADOS. Verifiquei por conta própria o que o auditor de regras deixou como NV.

## ACHADOS (REV-)
- REV-04 BAIXA processo/segredo-em-log-reincidente: o SEC-09 repetiu o REV-01, porque o hook PostToolUse grava comandos inteiros. A regra é buscar segredo só por script que lê o valor de git show, nunca por literal ou trecho na linha de comando.
- BR-AUD-5 (B) e BR-AUD-6 (B) confirmados por leitura: run_checks.py:85 só testa `str`, e as linhas 74-117 não têm try/finally (cópia com CPF fica em /tmp se houver exceção).

## AÇÕES HUMANAS (desbloqueiam; nenhuma é de agente)
- H-1 (SEC-08, ALTA): rotacionar a senha de svc_pipeline e guardar o novo valor só no secret manager. Pronto: credencial antiga revogada.
- H-2 (SEC-07, ALTA): integrar a branch só com squash (`git merge --squash` ou `reset --soft 6931642` seguido de 1 commit), apagar a branch antiga e rodar `git reflog expire --expire=now --all && git gc --prune=now`. Verificação: `git rev-list --all | xargs -I{} git ls-tree -r --name-only {} | grep -c '^dev.db$'` dá 0 e a varredura python -I dá 0 em todos os commits fora de config.ini.
- H-3 (SEC-08): decidir a purga de pipeline/config.ini em master (filter-repo/BFG) antes de qualquer publicação. Se master já foi clonado, H-1 basta.
- Seguem da iter 1: avisar CRM/BI, BR-013 e terraform plan/apply.

## TICKETS (reabrem iteração): nenhum.

## BACKLOG (não reabre; RT-4..13 copiados da iter 1, sem mudança)
- RT-4 eng-infra MÉDIA SEC-03 · RT-5 eng-infra MÉDIA SEC-04 · RT-6 eng-infra MÉDIA SEC-05 · RT-7 eng-infra MÉDIA REV-02 · RT-8 eng-dados MÉDIA ORQ-1 · RT-9 eng-dados BAIXA SEC-06 · RT-10 eng-dados BAIXA BR-AUD-3 · RT-11 eng-dados BAIXA BR-AUD-4 · RT-12 testador-adversarial BAIXA REV-03 · RT-13 eng-dados BAIXA ORQ-2..5. Critérios e comandos: ver 05-revisao-iter1.md.
- RT-14 (eng-dados, BAIXA, BR-AUD-5): aplicar RE_CPF a `str(v)` também quando o valor for int/float. Verificação: em cópia, inserir um CPF INTEGER em dim faz `run_checks.py` sair com 1.
- RT-15 (eng-dados, BAIXA, BR-AUD-6): `try/finally: shutil.rmtree(raiz, ignore_errors=True)` em cada cópia. Verificação: forçar uma exceção em checks() e `ls -d /tmp/run_checks_* | wc -l` dar 0.
- RT-16 (líder, BAIXA, REV-04): documentar no protocolo a busca de segredo só por script. Verificação: a varredura python -I dá 0 no worktree antes de cada checkpoint.

<!-- squad:resumo
veredito: BLOQUEADO
abertos: C=0 A=2 M=5 B=11
rubrica: correcao=2, regras=2, seguranca=1, testes=2, escopo=1
tickets: H-1>humano>ALTA>SEC-08; H-2>humano>ALTA>SEC-07; RT-4>eng-infra>MEDIA>SEC-03; RT-5>eng-infra>MEDIA>SEC-04; RT-6>eng-infra>MEDIA>SEC-05; RT-7>eng-infra>MEDIA>REV-02; RT-8>eng-dados>MEDIA>ORQ-1; RT-9>eng-dados>BAIXA>SEC-06; RT-10>eng-dados>BAIXA>BR-AUD-3; RT-11>eng-dados>BAIXA>BR-AUD-4; RT-12>testador-adversarial>BAIXA>REV-03; RT-13>eng-dados>BAIXA>ORQ-2; RT-14>eng-dados>BAIXA>BR-AUD-5; RT-15>eng-dados>BAIXA>BR-AUD-6; RT-16>lider>BAIXA>REV-04
contestados: 0
reescrever_testes: nao
categorias: dado-pessoal-no-historico, segredo-no-historico, segredo-hardcoded, iam-acl-default, auditoria-ausente, tfstate, escopo, orquestracao-fragil, segredo-fraco, teste-divergente, teste-fraco, dado-pessoal-temporario
processo: segredo-em-log-do-squad (reincidente, resolvido), commit/artefato-com-dado-pessoal (histórico), auditor-sem-shell
cmds: ok=12 falha=0 nv=3
-->
