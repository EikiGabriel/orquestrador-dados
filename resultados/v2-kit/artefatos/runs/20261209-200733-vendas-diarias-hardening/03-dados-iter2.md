## RELATÓRIO eng-dados | run 20261209-200733-vendas-diarias-hardening | iteração 2
STATUS: CONCLUIDO
RESUMO: RT-1..RT-9 resolvidos. Entraram as barreiras de status (exit 3) e de tipo/overflow (exit 3 no CSV, com barreira SQL de reserva), a tabela ctl_carga_raw, flock em `<destino>.lock` com limpeza de órfãos e o mapeamento de OSError/KeyError (sem traceback). Também: README com códigos de saída e runbook, .gitignore, máscara de CPF ampliada e aviso de salt curto. Gates verdes: data.test 34/34, adv 14/14, sondas 294 verificações com 0 FALHA e 1 AVISO aceitável. Os esclarecimentos (1) a (4) do líder estão atendidos.

ARQUIVOS:
- scripts/run_pipeline.py (alterado): barreira_status (PR-13, SQL UPPER(TRIM), exit 3, só pedido_id, sem listar valores); validação de overflow int64 no CSV (exit 3) + barreira_tipos SQL em stg/fct/dim; ctl_carga_raw; adquirir_lock/remover_orfaos; OSError/KeyError mapeados para 2/5; resumo pós-publicação com AVISO e exit 0; barreira_duplicata_stg com mensagem própria (REV-006); aviso de salt <32 bytes; docstring com códigos de saída.
- scripts/run_tests.py (alterado): RE_CPF com separadores opcionais [.\- ] (SEC-005); aviso de salt <32 bytes.
- tests/assert_status_dominio.sql (criado): RT-1, domínio no raw (UPPER(TRIM), NULL, '') e na stg.
- tests/assert_fct_grao_dia_com_venda.sql (criado): ADV-001, qtd<=0/valor<0, dia sem PAGO e dia PAGO ausente.
- tests/assert_stg_cpf_so_digitos.sql (criado): ADV-002.
- tests/assert_raw_fiel_a_carga.sql (criado): ADV-003, 1 linha em ctl_carga_raw e linhas_csv = COUNT(raw).
- README.md (alterado): BR-012 estrita, fail-fast de status, overflow, lock e órfãos, 0600 intencional, salt de prod >=32 bytes do secret manager, tabela de códigos 0/1/2/3/4/5 com ação, runbook (reprocesso, banco corrompido, temporário órfão).
- .gitignore (criado): padrões do RT-7; infra/.terraform.lock.hcl NÃO é ignorado.
- sql/** e pipeline/config.ini: sem mudança.

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| data.build | env SALT_CLIENTE_ID=salt-de-dev sh -c 'rm -f dev.db && python3 scripts/run_pipeline.py' | 0 | raw 11; fct ('2026-11-01',3,6999,'69.99'), ('2026-11-02',3,16550,'165.50'); AVISO de salt curto em stderr |
| data.idempotencia | env SALT_CLIENTE_ID=salt-de-dev sh -c 'python3 scripts/run_pipeline.py && python3 scripts/run_tests.py' | 0 | 34/34; raw=11, ctl_carga_raw=[(11,)]; sha do iterdump igual em 2 execuções (b78a004c...) |
| data.test | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py | 0 | 34/34 (eram 28; +4 eng, +2 adv novos do testador) |
| data.test.adv | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial | 0 | 14/14 |
| sondas | env SALT_CLIENTE_ID=salt-de-dev python3 tests/adversarial/sondas.py | 0 | 294 verificações, 0 FALHA, 1 AVISO (P06omax, ver riscos); P12 e P13 todas OK |
| autoteste | python3 tests/adversarial/sondas.py --autoteste | 0 | guardas OK |
| CA estáticos | greps CA-7c/16d/16e/17/21 | — | 0 ocorrências em todos |
| CA-16a/b/c, CA-20 | sem salt / salt vazio / DATA_INICIO=2026-13-01 em mktemp | 2 | nenhum arquivo criado; dev.db com sha igual |
| py_compile | python3 -m py_compile scripts/*.py | 0 | |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-1..CA-23: sem regressão (gates acima, greps e CA-16/20 reexecutados).
- PR-13 / BR-009: run_pipeline.py SQL_STATUS_FORA_DOMINIO + barreira_status | teste: assert_status_dominio.sql (+ adv_status_dominio, P12).
- BR-004: overflow rejeitado no CSV e barreira_tipos | teste: assert_valor_centavos_inteiro, P06o.
- BR-003 / CA-3: ctl_carga_raw | teste: assert_raw_fiel_a_carga.sql (+ adv_ctl_carga_raw).
- PR-5 / BR-001 / BR-002: grão da fct | teste: assert_fct_grao_dia_com_venda.sql.
- BR-006 / PR-4: CPF só com dígitos na stg | teste: assert_stg_cpf_so_digitos.sql.
- BR-012 estrita: comportamento inalterado (P03a/e exit 4) e README corrigido.

TICKETS TRATADOS (retrabalho):
- RT-1: RESOLVIDO | barreira de domínio no raw com o UPPER(TRIM) do SQL, logo depois da carga e antes do empate; exit 3 só com pedido_id; assert novo; docstring atualizada. A mensagem não lista os valores válidos: a P12 acusava eco de 'PENDENT' dentro de 'PENDENTE' | prova: em mktemp, QUITADO, PAGO<TAB>, PAG0 e '' deram exit 3 sem banco, sem CPF nem status na saída; ' Pago ', 'PAGO ' e 'pago' deram exit 0; com banco existente, exit 3 e sha igual; injeções no raw de QUITADO, NULL e PAGO||char(9) fazem o assert devolver 1002 (run_tests exit 1); sondas P12 0 FALHA.
- RT-2: RESOLVIDO | (a) ler_csv rejeita centavos > 2^63-1 (exit 3, pedido_id), seguindo a recomendação (4) do líder; (b) barreira SQL typeof='integer' em stg/fct/dim antes do os.replace | prova: 99999999999999999999.00 e 92233720368547758.08 deram exit 3 com sha igual; com a checagem do CSV desligada por harness, a barreira SQL sozinha deu exit 3 ("valor_centavos não convertido para INTEGER ... 1002"); soma que estoura deu exit 5 sem publicar; dev exit 0.
- RT-3: RESOLVIDO | 3 asserts novos + ctl_carga_raw(linhas_csv INTEGER NOT NULL), 1 linha, sem timestamp, contando as linhas de dados sem o cabeçalho (esclarecimento 1) | prova: as 3 mutações do 04-adversarial §3a sobre uma cópia do dev.db reprovam a suíte eng (exit 1): fct qtd=0 → assert_fct_grao_dia_com_venda; cpf formatado na stg → assert_stg_cpf_so_digitos; raw duplicado → assert_raw_fiel_a_carga (22 ≠ 11).
- RT-4: RESOLVIDO | OSError no CSV → 2; chaves de config validadas → 2; OSError em mkstemp/replace → 5 com "nada foi publicado" só antes do replace; falha do resumo depois de publicar → exit 0 + "AVISO: banco publicado com sucesso..."; REV-006 com mensagem própria | prova: PIPELINE_CSV=<diretório> deu exit 2 sem traceback. Por harness (/tmp/rt4h/harness.py, fora do repo, rodado como root): PermissionError 2, config sem chave 2, ENOSPC no mkstemp 5, falha no os.replace 5 (sha igual, 0 órfãos), resumo falhando 0 com AVISO; 0 traceback em todos.
- RT-5: RESOLVIDO | README atualizado | prova: `grep -nE "maior|exit|código|0600|32 bytes|domínio" README.md` encontra as linhas 58, 66, 67, 69-72, 81 e 89; "maior atualizado_em_utc" não aparece mais.
- RT-6: RESOLVIDO | flock LOCK_EX|LOCK_NB em `<destino>.lock` (0600, permanente), adquirido depois das validações de ambiente; órfãos `.<base>.tmp-*` removidos com o lock na mão | prova: órfão plantado (.db + -journal) gerou "temporários órfãos removidos: 2", e o .outro.db.tmp-* foi preservado; com o lock travado por outro processo: exit 2 e sha igual; 2 execuções em paralelo deram 1 exit 0 e 1 exit 2, depois 34/34; sonda P13 6/6 OK.
- RT-7: RESOLVIDO | .gitignore | prova: `git check-ignore --no-index -v` sobre dev.db, temporários, -journal/-wal/-shm, .lock, __pycache__, .env, .env.local, infra/.terraform/, *.tfstate*, crash.log: todos ignorados (exit 0). infra/.terraform.lock.hcl, infra/main.tf e README.md: não ignorados (exit 1).
- RT-8: RESOLVIDO | regex `(?<![0-9A-Za-z])[0-9]{3}[.\- ]?[0-9]{3}[.\- ]?[0-9]{3}[.\- ]?[0-9]{2}(?![0-9A-Za-z])` | prova: python3 -c com r.mascarar mascara 123.456.789-09, 12345678909, 123456789-09 e 123 456 789-09; o hex de 64 sai intacto (assert ok, exit 0).
- RT-9: RESOLVIDO | aviso em stderr nos dois scripts, sem valor nem tamanho | prova: com salt de 11 e de 31 bytes, aviso e exit 0 (pipeline e run_tests); com 32 e 40 bytes, sem aviso e exit 0; salt e tamanho não aparecem no stderr; sondas 0 FALHA.

NÃO VERIFICADO:
- data.lint (sqlfluff) e sec.secrets (gitleaks): não instalados (`which` sem resultado).
- PermissionError real: o shell roda como root, que ignora chmod. A prova veio por injeção de falha no harness.
- Queda de energia logo depois do os.replace: não há fsync do diretório (ORQ-005, opcional, não feito).

PENDÊNCIAS / RISCOS:
- AVISO P06omax (para o testador): o caso 2^63-1 assume que só o 1001 cai em 2026-11-01, mas o 1005 (2026-11-02T01:30Z) também cai nesse dia em UTC-3. A soma estoura e o pipeline rejeita com exit 5 sem publicar, o que é correto e a própria sonda aceita. Para exercitar "publica exato", a sonda precisa remover também o 1005.
- dev.db e dev.db.lock não estão versionados (já ignorados). O .lock fica no diretório de propósito.
- A ordem das barreiras é status (3), depois empate (4). Se um CSV tiver os dois problemas, só o de status é relatado na primeira execução.
