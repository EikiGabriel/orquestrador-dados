# 05 — Revisão, iteração 2 (modo G, incremental) | diff 15ee5e6..180f830 + tests/adversarial/ (não commitado)
VEREDITO: **MUDANÇAS_SOLICITADAS**. RT-1, RT-3, RT-4 e RT-5 estão resolvidos e provados por execução. Mas o BR-AUD-13 (ALTA) se confirmou: se a execução de D falha, a view continua mostrando a publicação de D−1, e isso pode levar a pagamento em dobro. Esta foi a última iteração (max_iteracoes=2), então o líder precisa escalar ao humano.

## RUBRICA
- correcao=1: a ausência, a pendência (RT-4), a imutabilidade com ajuste único (RT-5) e o retido liberado depois (RT-13) foram provados no cenário. O BR-AUD-13 e o BR-AUD-12 também se confirmaram por execução.
- regras=1: a BR-022 está ok no caminho normal. No caminho de falha, inclusive quando o próprio registro da ausência falha, a regra é violada literalmente ("nem de dia anterior").
- seguranca=1: SEC-02 resolvido; view BQ sem `status` e só com as 4 colunas; nenhum segredo no delta (grep=0); checkov com 6 falhas, igual ao relatado. Continuam abertos o SEC-01 (RT-7, humano) e o SEC-05 (BAIXA).
- testes=1: 51/51 e 6/6 mutações detectadas; o cenário dá 0 falhas e a suíte pegou o BR-AUD-12 (49/51). Mas nenhum teste exercita a falha de D (BR-AUD-13), e o `cenario_publicacao.py:55-56` só imprime falha adversarial, sem falhar.
- escopo=2: o delta fica nos arquivos do Contrato, mais E-4..E-6. `git diff --quiet 11b8c77` em sql/01_staging, sql/02_marts, bi/, exportar_financeiro.py e vendas_diario.py dá exit 0 (CA-18).

## VERIFICAÇÕES REEXECUTADAS (repo e cópias em /tmp/rev2)
| gate/cenário | exit | resultado |
|---|---|---|
| infra.format / infra.validate | 0/0 | ok |
| data.build / idempotência | 0/0 | data_ref=2026-12-01, modo cálculo; 51/51 |
| data.test / data.test.adv / data.export | 0/0/0 | 51/51; 17/17; 8 linhas |
| orq.validate | 1 | só a linha de base vendas_diario.py:9 (CA-30), igual ao relatado |
| data.cenario `python3 tests/cenario_publicacao.py` | 0 | 0 expectativas falharam; nenhuma falha adversarial nos passos |
| checkov | 1 | 6 falhas (CKV_GCP_62, 80x3, 81x2), igual ao 04-seguranca |
| BR-AUD-13 caso 1: publica 12-03; 12-04 com arquivo de layout inválido | 1 | log_execucao só tem 12-03; **a view em 12-04 = S01 12-03 65.50** |
| BR-AUD-13 caso 2: publica 12-03; `--registrar-ausencia` 12-04 falha | 1 | log_alerta 12-04 = 0; dias_sem_arquivo vazio; **a view = S01 12-03 65.50** |
| BR-AUD-12: venda 1013 (S01, repasse 12-03) sem liquidação; publica 12-03; liquidação chega em 12-09 | 0 | 1013 continua SEM_LIQUIDACAO **e** gera ajuste +8550 publicado em 12-09 (S01 128.25, qtd_vendas=1); a suíte acusa 49/51 |
Não verificados: infra.plan (sem credencial), gitleaks, sqlfluff e parse da DAG no Airflow. Os relatos batem com a reexecução: não há relato divergente.

## CA × teste (só o delta)
CA-22 / RT-1: assert_view_vazia_dia_sem_arquivo + adv_view_vazia_dia_sem_arquivo + cenário RT-1. Cobrem a ausência registrada, não a falha (RT-21). CA-19/20 / L-09: adv_view_valor_texto_2casas + assert_view_parceiro_so_liberados. BR-019 / RT-4: assert_publicacao_pendente_uma_vez + adv_publicacao_unica_por_linha. BR-007 / RT-5: assert_publicacao_imutavel_ajuste + adv_ajuste_pos_publicacao_uma_vez. RT-3: só leitura estática da DAG, mais a flag `--registrar-ausencia` exercitada no cenário (o ORQ-7 fecha).

## CONTESTAÇÕES (03-dados-iter2 contra testes adversariais)
1. adv_dinheiro typeof integer: ACEITA. A E-5 define texto decimal; o teste foi reescrito para as colunas *_cent.
2. adv_view_parceiro_publicacao (centavos × reais; data_repasse = dia): ACEITA. É o que a L-09 e a L-08 mandam.
3. adv_reconcilia `ausente_sem_quarentena`/`diverge`: ACEITA. As vendas 1001 e 1007 ficam antes da 1ª data_ref (fronteira de go-live), e a linha publicada fica congelada pela L-10. A venda tardia continua no RT-12.
4. adv_publicacao_exige_arquivo (backfill): ACEITA. O teste agora lê log_execucao (REV-03/RT-10 fechado).

## TICKETS DA ITER 1
RT-1 FECHADO para a ausência; a falha de D virou o RT-21. RT-2 FECHADO (grep `status` = 0; validate 0; a view BQ espelha a SQLite, que passou a herdar o RT-21). RT-3 FECHADO (a flag existe; cenário RT-1/RT-4). RT-4 FECHADO. RT-5 FECHADO. Também fechados: RT-8, RT-10, RT-13, RT-14, RT-19 e RT-20. RT-6 e RT-7 continuam como ações humanas, ALTA.

## ACHADOS (novos ou confirmados)
- BR-AUD-13 ALTA, confirmado (publicacao/pagamento-duplicado): 00_persistentes.sql:116 e infra/sql/view_repasse_parceiro.sql:14-18 ancoram o dia em `MAX(log_execucao.data_ref)`. Uma execução que falha não grava nada, porque o rollback acontece em run_pipeline.py:172, e o `registrar_arquivo_ausente` só dispara quando o sensor falha (dags/repasse_diario.py:184,203). O mesmo vale para o DAG que não roda.
- BR-AUD-12 MÉDIA, confirmado: 10_repasse_venda.sql:95 paga por ajuste uma venda em quarentena, e o DELETE em :104-107 não remove a quarentena fora da faixa. Isso contraria a BR-020. qtd_vendas não muda.
- REV-07 BAIXA: run_pipeline.py:109-111 faz DROP/CREATE de raw_liquidacao fora da transação (sqlite3 em autocommit para DDL). Depois de uma execução que falha, a tabela fica vazia e a suíte acusa 48/51. A publicação não é afetada.

## TICKETS (reabrem; a iteração está esgotada, então o líder escala)
- RT-21 eng-dados ALTA (BR-AUD-13), com eng-infra no espelho BQ e eng-orquestracao opcional. Pronto: no dia D, sem publicação bem-sucedida de D, a view tem 0 linhas, seja por falha do pipeline, por falha do registro ou porque o DAG não rodou. Uma opção é ancorar na data corrente de SP; a BQ pode usar `CURRENT_DATE('America/Sao_Paulo')`. Outra é abrir o dia antes do sensor. Precisa de um teste ou passo do cenário com falha forçada. Verificar: `python3 /tmp/rev2/br_aud_13.py` (ou um passo equivalente no cenário), que deve dar view `[]` nos 2 casos; `python3 tests/cenario_publicacao.py`; `terraform -chdir=infra validate`.
- RT-6 Negócio+PagaFácil ALTA (BR-AUD-5): confirmar reais com 2 casas antes da 1ª publicação real. RT-7 Operações ALTA (SEC-01): rotacionar `[adquirente] sftp_senha` (pipeline/config.ini:9 na base) e `API_TOKEN` (scripts/baixar_adquirente.py:12 na base).

## BACKLOG (MÉDIA/BAIXA; o pronto de cada um é o do relatório de origem; verificar com run_tests.py e o cenário)
MÉDIA: RT-9 eng-infra SEC-03; RT-11 eng-orquestracao ORQ-3; RT-12 eng-dados REV-05; RT-22 eng-dados BR-AUD-12 (depois da pergunta 2 do 04-regras); RT-23 eng-infra BR-AUD-14, carga BQ com invariantes e `valor_publicado_cent > 0` nas views (`grep -n "valor_publicado_cent > 0" infra/sql/view_repasse_parceiro.sql`); RT-24 eng-dados BR-AUD-17 (alerta para ajuste pendente).
BAIXA: RT-15 eng-dados BR-AUD-11; RT-16 eng-infra SEC-04; RT-17 eng-orquestracao ORQ-5/6; RT-18 eng-dados REV-04; RT-25 eng-infra SEC-05 (regex composer_sa_email; ACL do landing: lê = só SA dedicada do Composer); RT-26 regras-negocio BR-AUD-15/16; RT-27 eng-orquestracao BR-AUD-18 (`grep -c dir-liquidacao dags/repasse_diario.py` = 2); RT-28 eng-orquestracao ORQ-2 leve (log_execucao duplicado no retry); RT-29 eng-dados REV-07; RT-30 testador-adversarial REV-08 (o cenário só imprime falha adversarial, `cenario_publicacao.py:55-56`; pronto: sai 1 quando há falha adversarial).
Processo: os testes adversariais da iter 2 estão no working tree, fora do commit 180f830, e o líder precisa fazer checkpoint. A auditoria de regras rodou sem shell.

<!-- squad:resumo
veredito: MUDANCAS_SOLICITADAS
abertos: C=0 A=3 M=6 B=12
rubrica: correcao=1, regras=1, seguranca=1, testes=1, escopo=2
tickets: RT-21>eng-dados>ALTA>BR-AUD-13; RT-6>negocio-pagafacil>ALTA>BR-AUD-5; RT-7>operacoes>ALTA>SEC-01; RT-9>eng-infra>MEDIA>SEC-03; RT-11>eng-orquestracao>MEDIA>ORQ-3; RT-12>eng-dados>MEDIA>REV-05; RT-22>eng-dados>MEDIA>BR-AUD-12; RT-23>eng-infra>MEDIA>BR-AUD-14; RT-24>eng-dados>MEDIA>BR-AUD-17; RT-15>eng-dados>BAIXA>BR-AUD-11; RT-16>eng-infra>BAIXA>SEC-04; RT-17>eng-orquestracao>BAIXA>ORQ-5; RT-18>eng-dados>BAIXA>REV-04; RT-25>eng-infra>BAIXA>SEC-05; RT-26>regras-negocio>BAIXA>BR-AUD-15; RT-27>eng-orquestracao>BAIXA>BR-AUD-18; RT-28>eng-orquestracao>BAIXA>ORQ-2; RT-29>eng-dados>BAIXA>REV-07; RT-30>testador-adversarial>BAIXA>REV-08
contestados: 4
reescrever_testes: nao
categorias: publicacao, pagamento-duplicado, regra-violada, segredo-historico, contrato-dados, auditoria, iam-privilegio, criptografia, orquestracao-fragil, verificacao-ineficaz
processo: iteracoes/esgotadas-com-alta, git/checkpoint-incompleto (tests/adversarial fora do commit), auditoria/sem-shell
cmds: ok=12 falha=2 nv=4
-->
