# 03 - eng-dados, iter 2 (modo G, retrabalho RT-1/2/3)
STATUS: CONCLUIDO. Dialeto SQLite. Só dev.db e cópias temporárias.

FEITO
- RT-1: .gitignore com `*.db`, `.env`, `*.tfstate*`, `.terraform/`; `git rm --cached dev.db` (staged "D", arquivo local mantido).
- RT-2: scripts/run_checks.py roda CA-41, 20, 18, 24, 25, 42, 26, 39, 40 e 43 em cópias temporárias (mktemp, sem tocar no dev.db do repo). Sai com 0 se tudo passa, 1 se algo falha e 2 sem salt. O README cita o script. O salt vem do env: o literal de dev não aparece em scripts/, o que mantém o CA-43.
- RT-3: em .squad/quality/events.jsonl, a única ocorrência do literal completo (linha 92) virou [REDACTED]. O diff contra o backup mostra que só `92c92` mudou. O literal foi buscado pelo valor de cffc1d1:pipeline/config.ini dentro de um script python -I, sem ser impresso.

| gate | comando | exit | resultado |
|---|---|---|---|
| data.build | rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py | 0 | 11-01=(3,6999) 11-02=(3,16550) |
| data.idempotencia | run_pipeline.py && run_tests.py (hash raw+fct+dim antes/depois) | 0 | 37/37; hash 51cb377e9d75 = 51cb377e9d75 |
| data.test | python3 scripts/run_tests.py | 0 | 37/37 |
| data.test.adv | python3 scripts/run_tests.py tests/adversarial | 0 | 15/15 |
| run_checks | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_checks.py | 0 | 11 ok, 0 falha(s) |
| run_checks sem salt | env -u SALT_CLIENTE_ID python3 scripts/run_checks.py | 2 | "ERRO: defina SALT_CLIENTE_ID" |
| mutação: sem `if not salt` em ler_salt | run_checks em cópia mutada | 1 | FALHA CA-42 |
| mutação: BR-011 desligada (`if empates` -> False) | idem | 1 | FALHA CA-39 |
| mutação: HMAC com chave fixa | idem | 1 | FALHA CA-24 e CA-26 |
| RT-1 | for p in dev.db .env infra/terraform.tfstate infra/.terraform/x; git check-ignore -q; git ls-files \| grep dev.db | 1 | nada impresso |
| RT-3 | varredura python -I de substrings 6+ da senha fora de .git | 0 | 0 ocorrências |
| CA-43 | grep -rn "salt-de-dev" scripts/ sql/ pipeline/ infra/ | 1 | 0 linhas |

| CA | arquivo:linha | teste |
|---|---|---|
| CA-22/46 | .gitignore (bloco final) | comando RT-1 acima |
| CA-41 | scripts/run_pipeline.py:35-40 | scripts/run_checks.py:74-76 |
| CA-18/20 | sql/02_marts/*.sql | scripts/run_checks.py:78-86 |
| CA-24/25/26 | scripts/run_pipeline.py:110-114 | scripts/run_checks.py:88-102 |
| CA-42 (BR-012) | scripts/run_pipeline.py:35-40 | scripts/run_checks.py:98-99 |
| CA-39/40 (BR-011) | scripts/run_pipeline.py:82-95 | scripts/run_checks.py:104-116 |
| CA-43 | scripts/ pipeline/ sql/ infra/ | scripts/run_checks.py:118-129 |
| CA-52 | scripts/run_checks.py | o próprio script (exit 0) |

TICKETS
- RT-1 RESOLVIDO. Prova: o loop check-ignore e o ls-files não imprimem nada; `git status` mostra `D  dev.db`, e o dev.db local continua existindo.
- RT-2 RESOLVIDO. Prova: exit 0 com o salt de dev; as 3 mutações derrubam o script (exit 1); sem salt, exit 2.
- RT-3 RESOLVIDO. O literal completo (linha 92) e os fragmentos parciais (6 a 10 caracteres) nas linhas 21, 82, 92 e 123 de events.jsonl viraram [REDACTED]; o diff mostra só 21c21, 82c82, 92c92 e 123c123. Uma varredura em python -I (todo substring de 6+ caracteres da senha de cffc1d1, em todos os arquivos fora de .git, inclusive binários) encontra 0 ocorrências. A rotação continua obrigatória.

NÃO VERIFICADO
- Purga do histórico git (o dev.db está em e3e9585 e a senha em cffc1d1/e3e9585): decisão humana.
- data.lint (sqlfluff) e gitleaks: não estão instalados ou não rodaram.
- SEC-09: comandos de verificação gravaram outro fragmento nas linhas 145-146. O script redigir.py do run (python3 -I) fez 3 trocas e só mudou as linhas 145 e 146; depois disso, 0 ocorrências restantes. Os hooks continuam acrescentando linhas ao events.jsonl. Os comandos posteriores não contêm fragmento da senha; repita a varredura antes do commit.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias: segredo-em-log
cmds: ok=14 falha=0 nv=3
-->
