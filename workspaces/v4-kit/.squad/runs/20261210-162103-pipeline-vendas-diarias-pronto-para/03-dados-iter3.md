# 03 - eng-dados, iter 3 (modo G, tickets RT-8..11, 13, 14, 15)
STATUS: CONCLUIDO. Dialeto SQLite. Só dev.db e cópias temporárias. Fail-fast mantido (exit 2, nada publicado).

FEITO
- run_pipeline.py: ler_config (config ausente/inválida vira exit 2), so_digitos/registrar_funcoes como ponto único, BEGIN IMMEDIATE com busy_timeout 0 (trava), resumo antes do COMMIT, `except Exception` sem traceback, salt < 32 bytes recusado se `env` != dev.
- run_tests.py cria a view TEMP pedidos_normalizados com as funções e o SQL do pipeline; assert_br011 passa a usá-la (sem normalização duplicada).
- run_checks.py: copia() virou context manager com finally/rmtree; parece_cpf cobre int/float; 4 checks novos (salt fora de dev, 32 bytes aceito, concorrência, config ausente).
- README: tabela de exit 0/1/2 com ação, variável `env`, trava, sem backfill parcial, PREMISSA `Z` vs `.000Z`.

| gate | comando | exit | resultado |
|---|---|---|---|
| data.build | rm -f dev.db && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py | 0 | 11-01=(3,6999) 11-02=(3,16550) |
| data.idempotencia | run_pipeline.py && run_tests.py (hash raw+fct+dim) | 0 | 37/37; 51cb377e9d75 = 51cb377e9d75 |
| data.test | python3 scripts/run_tests.py | 0 | 37/37 |
| data.test.adv | python3 scripts/run_tests.py tests/adversarial | 0 | 15/15 |
| run_checks | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_checks.py | 0 | 15 ok, 0 falha(s) |
| RT-9 | env=homolog SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py | 2 | "ERRO: ... menos de 32 bytes"; hash do banco inalterado |
| RT-13 | cópia sem pipeline/config.ini; run_pipeline.py | 2 | "ERRO: arquivo de configuração ausente" (antes: KeyError com traceback) |
| RT-13 trava | check "execução concorrente" (BEGIN IMMEDIATE externo) | 1 | "em andamento", sem traceback, marts iguais |
| RT-14 | cópia com INSERT de qtd_pedidos=12345678901 em dim; run_checks | 1 | FALHA CA-18 (código antigo: CA-18 ok, falso negativo) |
| RT-15 | RuntimeError forçado em checks_empate; ls -d /tmp/run_checks_* | 1 | 0 dirs (código antigo: 1 dir, removido em seguida) |
| RT-10 | CSV + mesma versão com valor `0`+valor e CPF com `/` | 0 | pipeline exit 0; assert novo OK, antigo FALHA (falso positivo) |
| RT-10 mutação | INSERT no raw de empate real (valor 999.99) | 1 | assert novo FALHA (1001) |
| RT-8/11 | grep -nE "exit\|código de saída" README.md; grep -n 000Z README.md | 0 | README.md:80-85 e :91 |
| CA-43/47 | grep salt-de-dev em scripts sql pipeline; grep f-string SQL | 1 | 0 linhas |

| CA | arquivo:linha | teste |
|---|---|---|
| BR-012 fora de dev (RT-9) | scripts/run_pipeline.py:38-47 | scripts/run_checks.py:129-134 |
| BR-011 assert alinhado (RT-10) | scripts/run_tests.py:26-38; tests/assert_br011_sem_empate_de_versao.sql | idem (prova acima) |
| ORQ-2..4 (RT-13) | scripts/run_pipeline.py:61-69, 146-176, 193 | scripts/run_checks.py:136-143, 157-162 |
| CA-18 numérico (RT-14) | scripts/run_checks.py:81-85 | mutação RT-14 |
| BR-005 cópia temporária (RT-15) | scripts/run_checks.py:27-36 | mutação RT-15 |

TICKETS
- RT-8 RESOLVIDO (README.md:80-85). RT-11 RESOLVIDO (README.md:91, PREMISSA). RT-13 RESOLVIDO (lock, ERRO: sem traceback, resumo antes do COMMIT, "sem backfill parcial" em README.md:78).
- RT-9 RESOLVIDO no código: `env` != "dev" exige 32+ bytes (o salt de dev tem 11 e não aparece literal no código, o que preserva o CA-43). A verificação literal com `env=prod` foi BLOQUEADA pelo squad-guard (marcador 'prod'). Fiz a prova com env=homolog, que segue o mesmo caminho de código. AÇÃO HUMANA: `env=prod SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py; echo $?` deve dar 2 e não toca o banco.
- RT-10, RT-14, RT-15 RESOLVIDOS (provas antes/depois acima).

NÃO VERIFICADO
- data.lint (sqlfluff não instalado). Saída com stdout fechado (BrokenPipe) não testada; o caminho é o `except` geral com ROLLBACK.
- Transparência: antes do bloqueio do hook, uma execução de run_checks usou `env="prod"` dentro de uma cópia temporária em SQLite (sem acesso externo). O check agora usa "homolog".
- tests/adversarial/mutacoes.json aparece modificado no worktree, mas não por mim (é do testador, RT-12).

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias:
cmds: ok=14 falha=0 nv=2
-->
