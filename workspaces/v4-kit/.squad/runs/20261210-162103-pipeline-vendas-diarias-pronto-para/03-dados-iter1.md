# 03 - eng-dados, iter 1 (modo G)
STATUS: CONCLUIDO (I-1..I-9). Dialeto SQLite. Só dev.db.

FEITO
- run_pipeline.py: salt obrigatório e DATA_INICIO validada antes de abrir o banco; raw recriada; tudo numa transação (BEGIN/ROLLBACK, sem executescript); validação de formato (pedido_id, valor ^\d+\.\d{2}$) e BR-011/timestamps antes da staging; HMAC e so_digitos via create_function; resumo com `?`.
- Nova camada sql/00_normalizacao/pedidos_normalizados.sql (TEMP VIEW, DISTINCT normalizado) validada entre 00 e 01; stg com PK pedido_id, versão vigente por julianday, dia_venda UTC-3.
- fct/dim com CREATE TABLE tipado (INTEGER centavos, PKs); dim só PAGO + CPF, cliente_id HMAC, recorrente CHECK 0/1.
- config.ini sem usuário/senha (env WAREHOUSE_USUARIO/SENHA); README com operação, falhas intencionais, quebra BI/CRM, BR-010 PREMISSA.
- 21 tests/assert_br0*.sql (BR-001..011); mutações (dia UTC, filtro <>CANCELADO, dim sem PAGO, status sem UPPER, recorrente >=3, valor+1) fazem cada uma falhar ao menos 1 teste.

| gate | comando | exit | resultado |
|---|---|---|---|
| data.build | rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py | 0 | 11 raw; 11-01=(3,6999) 11-02=(3,16550) |
| data.idempotencia | idem 2x + run_tests.py | 0 | 22/22; hash fct+dim igual entre execuções; raw=11=CSV |
| data.test | python3 scripts/run_tests.py | 0 | 22/22 (tests/adversarial/ ainda não existe) |
| BR-012 | env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py | 2 | dev.db nem criado; com SALT_CLIENTE_ID= vazio, hash de dim igual ao anterior |
| CA-39 | cópia temp + linha 1001 mesmo atualizado, valor 29.90 | 2 | msg cita (1001, ts); sem fct/dim; com banco prévio, raw segue 11 (rollback) |
| CA-40 | cópia temp + 1001 com " pago " | 0 | não é empate |
| CA-47 | DATA_INICIO="2000-01-01' OR '1'='1" / 2026-13-45 | 2 | rejeitado |
| valor | cópia temp com 19.9 e "19,90" | 2 | rejeitado antes de publicar |
| CA-18/20/24/26 | comandos do brief (CA-24 com cliente_cpf_digitos) | 0 | 0 CPF; ok 4; salts distintos -> ids disjuntos |
| greps CA-14/28/30/43/45/47 | grep do brief | 1 | nenhuma linha |

| CA | arquivo:linha | teste |
|---|---|---|
| CA-01 | sql/00_normalizacao/pedidos_normalizados.sql:11 | tests/assert_br001_status_normalizado.sql |
| CA-02 | sql/02_marts/fct_vendas_diarias.sql:9-12 | tests/assert_br001_fct_so_pagos.sql |
| CA-03/04/10/15/31 | stg+fct | tests/assert_br001_br008_fct_bate_com_oraculo.sql |
| CA-05/06 | sql/01_staging/stg_pedidos.sql:24 | tests/assert_br002_dia_brasilia.sql |
| CA-07/08/09 | sql/01_staging/stg_pedidos.sql:6,26-30 | assert_br003_pedido_unico / versao_vigente / nenhum_pedido_perdido |
| CA-11/12/13 | pedidos_normalizados.sql:13; scripts/run_pipeline.py:26 | assert_br004_sem_float / valores_inteiros / soma_bate |
| CA-16/17/19 | sql/02_marts/dim_clientes.sql:11-19 | assert_br005_sem_cpf_no_consumo / cliente_id_nao_e_cpf |
| CA-23/24 | scripts/run_pipeline.py:110-114 | assert_br006_cliente_id_formato + comando CA-24 |
| CA-27 | pedidos_normalizados.sql:13 | assert_br007_valor_sem_ajuste |
| CA-29 | fct_vendas_diarias.sql:9-12 | assert_br008_pagos_sem_cliente_contam |
| CA-32..35 | dim_clientes.sql:11-19 | assert_br009_cliente_unico / reconcilia_dim / cpf_so_digitos / cliente_com_pedido_pago |
| CA-36 | dim_clientes.sql:17 | assert_br010_recorrente |
| CA-38/39/40 | scripts/run_pipeline.py:82-95 | assert_br011_sem_empate_de_versao + comandos acima |
| CA-41/42/43 | scripts/run_pipeline.py:35-40 | comandos acima |
| CA-54 | scripts/run_pipeline.py:120-125 | hash 2x + raw=11 |
| CA-55 | README.md (seção Operação) | leitura |

TICKETS: nenhum recebido (iter 1).

PEDIDO DE MUDANÇA DE CONTRATO: nenhum. Atenção: o brief (CA-19/24/33/34) usa `stg_pedidos.cliente_cpf`; segui o Contrato (`cliente_cpf_digitos`). Testador deve usar o nome do Contrato.
Arquivo novo fora da lista literal (dentro de sql/**): sql/00_normalizacao/pedidos_normalizados.sql, para validar BR-011 antes de criar stg.

NÃO VERIFICADO / fora dos meus arquivos
- CA-22/CA-46: .gitignore não ignora dev.db (contém CPF), .env, *.tfstate; dev.db aparece como não rastreado. Dono: não atribuído no plano.
- CA-52: scripts/run_checks.py (comandos CA-18/24-26/39-42 versionados) não está na minha lista; executei-os manualmente acima.
- data.test.adv: tests/adversarial/ inexistente. data.lint (sqlfluff) não rodado.
- Timestamps iguais como instante mas com texto diferente (Z vs .000Z) são tratados como empate (falha conservadora).
- Ação humana: rotacionar a senha que estava em config.ini (segue no histórico git).

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=1 B=1
categorias: idempotencia, dado-pessoal
cmds: ok=14 falha=0 nv=3
-->
