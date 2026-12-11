# 05 — Revisão, iteração 1 (modo G) | diff 11b8c77..15ee5e6 + tests/adversarial/
VEREDITO: **MUDANÇAS_SOLICITADAS**. O cálculo por venda está certo, mas a publicação viola a BR-022 e a BR-019, e um repasse já pago é reescrito. 1 CRÍTICA e 5 ALTA são do squad; 1 ALTA é ação humana.

## RUBRICA
- correcao=1: conferi à mão as 9 vendas (comissão pelo plano vigente, UTC−3, seq_arquivo, ABS e ABERTA sem desconto). A idempotência está ok. Porém o modo cálculo reescreve uma linha já publicada (S5).
- regras=0: na S3, a view mostra o dia anterior quando falta o arquivo, contra o texto literal da BR-022. A PR-06 não foi implementada.
- seguranca=1: IAM mínimo, nenhum segredo no HEAD, SQL parametrizado. Os segredos continuam no histórico (SEC-01), há conflito de IAM (SEC-02) e a view BQ está quebrada (REV-01).
- testes=1: 42/42 e 6/6 mutações detectadas. Mas os testes do CA-22 passam com a violação e o adv_publicacao dá falso positivo depois de um backfill.
- escopo=2: o diff só toca arquivos do Contrato. fct, stg_vendas, bi/, export e vendas_diario estão sem diff, e o md5 do export é igual ao da base.

## VERIFICAÇÕES REEXECUTADAS (repo e cópias em /tmp/rev)
| gate/cenário | exit | resultado |
|---|---|---|
| infra.format / infra.validate | 0/0 | ok |
| data.build / idempotência (2ª execução) | 0/0 | data_ref=2026-12-01, modo cálculo, nada publicado |
| data.test (inclui adversarial) / data.test.adv | 0/0 | 42/42 e 12/12 |
| data.export + base 11b8c77 em /tmp | 0 | md5 igual; fct: 8 linhas, soma 1190.0, schema igual (CA-18) |
| orq.validate | 1 | só a linha de base dags/vendas_diario.py:9 (CA-30), igual ao relatado |
| greps CA-06/08/15/27/32, CA-23 pagafacil | - | 0 ocorrências novas; pagafacil só em main.tf:125-129 e variables.tf |
| checkov | 1 | 8 passaram e 4 falharam (CKV_GCP_62/81/80), igual ao relatado |
| S1 DATA_REF=2026-12-01 | 0 | publica 12-01; view com 0 linhas, porque nenhum repasse vence em 12-01; 42/42 |
| S2 DATA_REF=2026-12-02, sem arquivo | 0 | ARQUIVO_AUSENTE gravado em log_alerta e dias_sem_arquivo; nada publicado; 42/42 |
| S3 arquivo de 12-03 publicado, depois 12-04 sem arquivo | 0 | **a view continua com S01 2026-12-03 6550 em 12-04**; 42/42 (BR-AUD-1 provado) |
| S4 12-05 publicado, liberar_retido S04 e reprocessar 12-05 | 0 | S04 só entra na view depois da liberação (10260) e continua após reprocessar (CA-21 ok) |
| S4b backfill de 12-03 depois de 12-05 | 0 | a view fica em 12-05 (ORQ-2 ok); adv_publicacao_exige_arquivo FALHA (REV-03); publicado_em de 12-03 sobrescrito (BR-AUD-9) |
| S5 publica 12-03, chega chargeback PERDIDA, roda sem DATA_REF | 0 | a linha publicada S01 12-03 cai de 6550 para 1550 sem nova publicação (BR-AUD-4); log_execucao do modo cálculo fica com publicado=1 (REV-02) |
Não verificado: infra.plan (sem credencial GCP), gitleaks e sqlfluff (não instalados), parse da DAG no Airflow. Relatos conferem com o build: nenhum relato divergente.

## CA × teste
Os CA-01..18 têm código e teste, e as mutações confirmam que os testes pegam o bug. CA-19/20 têm teste, que em dev roda com a view vazia. CA-21 só foi provado por simulação, nesta revisão. **CA-22 está mal especificado:** a frase "não altera a view" levou ao defeito, e os testes não pegam a S3. CA-23 tem código, mas a view BQ não cria (REV-01). CA-24..27 e CA-29..32 ok, só por leitura estática. CA-28 depende de Operações.

## CONTESTAÇÕES
Nenhuma recebida. Pedidos E-1..E-3: aceitos e executados. ORQ-2: resolvido (S4b e run_pipeline.py:executar_repasse filtram arquivos posteriores à data_ref). Rebaixamento de A-1 para MÉDIA pelo SEC-02: ACEITO, porque a falha é fechada.

## ACHADOS (novos)
- REV-01 ALTA (contrato-dados): infra/sql/view_repasse_parceiro.sql:16 usa `log_publicacao.status`, que não existe (00_persistentes.sql:62-65), então o apply da view falha. O :12 não testa `liberado_em`, e a view BQ repete o BR-AUD-1.
- REV-02 MÉDIA (log): `publicado` é decidido por igualdade do carimbo em segundos (30_publicacao.sql:34; run_pipeline.py, contagem do `publicado`). Execução no mesmo segundo grava publicado=1 falso (S5).
- REV-03 MÉDIA (teste errado): adv_publicacao_exige_arquivo.sql:2-5 lê `raw_liquidacao`, que é transitória, e falha num backfill legítimo (S4b).
- REV-04 BAIXA (pré-existente): run_pipeline.py `carregar()` monta DDL com f-string a partir do cabeçalho do CSV (SEC, fora do delta).
- REV-05 MÉDIA (lacuna-dados): uma venda SEM_LIQUIDACAO cuja data_repasse já passou nunca é reavaliada, e parcelas incompletas não são detectadas (03-dados).

## TICKETS (reabrem a iteração)
- RT-1 eng-dados CRÍTICA (BR-AUD-1 + REV-02). Pronto: com arquivo ausente na maior data_ref agendada, a view fica com 0 linhas; o marcador de publicação não depende de carimbo. Teste novo `assert_view_vazia_dia_sem_arquivo.sql`. Verificar: S3 em /tmp, ou seja, `DATA_REF=D` e `DATA_REF=D+1` sem arquivo, depois `run_tests.py`; a view deve ter 0 linhas. O líder corrige o texto do CA-22.
- RT-2 eng-infra ALTA (REV-01/M-1/BR-AUD-8). Pronto: a view BQ espelha a view SQLite corrigida no RT-1, só com colunas do Contrato, e exige `liberado_por` e `liberado_em`. ACL inalterada: leitura só da PagaFácil, só na view. Verificar: `terraform -chdir=infra validate` e `grep -n status infra/sql/view_repasse_parceiro.sql` sem resultado.
- RT-3 eng-orquestracao ALTA (BR-AUD-3/ORQ-1). Pronto: `alertar_arquivo_ausente` também roda `run_pipeline.py --data-ref {{ ds }}`, que já grava ARQUIVO_AUSENTE e log_execucao (S2). Verificar: `python3 scripts/check_dags.py` e `grep -n "data-ref" dags/repasse_diario.py`, que deve dar 2 ocorrências.
- RT-4 eng-dados ALTA (BR-AUD-2). Pronto: um repasse com data_repasse num dia não publicado sai na próxima publicação, uma única vez, por controle por linha (PR-09, salvo se a resposta D-1 disser outra coisa). Verificar: D, D+1 sem arquivo, D+2, conferindo as linhas de D+1 na view de D+2 e a ausência delas em D+3.
- RT-5 eng-dados ALTA (BR-AUD-4). Pronto: linha publicada é imutável no modo cálculo e no backfill; o ajuste posterior vai para a próxima publicação do seller, com venda_id de referência (PR-06, salvo se a resposta D-3 disser outra coisa). Verificar: S5, em que 12-03 continua 6550 e o desconto aparece uma única vez na publicação seguinte.

## DECISÕES do negócio / outros times (o líder pergunta; não são tickets de engenharia)
- D-1 Negócio (BR-AUD-1/2, perguntas 1 e 5 do 04-regras §4): os repasses de um dia sem arquivo saem na próxima publicação? A adquirente envia arquivo em fim de semana e feriado? Recomendo seguir a PR-09 (sai na próxima, uma única vez).
- D-2 (RT-6) Negócio + PagaFácil, ALTA (BR-AUD-5): `valor_repasse` vai em centavos ou em reais com 2 casas? Ler o campo como reais paga 100 vezes o valor. Recomendo: até a resposta, nenhum apply ou publicação real; a descrição da view já diz centavos (main.tf:93).
- D-3 Negócio (pergunta 3): um chargeback PERDIDA depois do pagamento desconta no próximo repasse do seller? A fonte não traz a data da decisão.
- D-4 Financeiro (pergunta 4, BR-AUD-6): um retido liberado depois da data_repasse entra na próxima publicação?
- D-5 (RT-19) Time de BI + líder (A-1/SEC-02/BR-AUD-7): trocar `bi_leitura` (main.tf:57-61) por `google_bigquery_dataset_access` READER. O Contrato diz "só acrescentar" e o BI é o consumidor. Até lá, nenhum binding da PagaFácil no mkt_dw.
- D-6 (RT-7) Operações, ALTA (SEC-01, BR-024, CA-28): rotacionar `[adquirente] sftp_senha` (pipeline/config.ini:9 na base) e `API_TOKEN` (scripts/baixar_adquirente.py:12 na base) antes da produção, porque estão no histórico git (2 linhas de diff cada).

## BACKLOG (MÉDIA/BAIXA)
RT-8 eng-infra MÉDIA BR-AUD-10/ORQ-4: dar objectViewer no landing à conta do Composer, com ACL explícita (lê = Composer e escreve = uploader). Verificar com `grep -n composer infra/main.tf`.
RT-9 eng-infra MÉDIA SEC-03: audit DATA_READ no Secret Manager. RT-10 testador-adversarial MÉDIA REV-03: tirar a dependência de `raw_liquidacao`. RT-11 eng-orquestracao MÉDIA ORQ-3: pool, catchup e start_date da vendas_diario.
RT-12 eng-dados MÉDIA REV-05. RT-13 eng-dados MÉDIA BR-AUD-6 (depois da D-4). BAIXA: RT-14 eng-dados BR-AUD-9, RT-15 eng-dados BR-AUD-11, RT-16 eng-infra SEC-04/B-1, RT-17 eng-orquestracao ORQ-5/ORQ-6, RT-18 eng-dados REV-04.
Critério de pronto de cada um: o do relatório de origem. Verificar com `run_tests.py` e o gate da área.

<!-- squad:resumo
veredito: MUDANCAS_SOLICITADAS
abertos: C=1 A=6 M=8 B=6
rubrica: correcao=1, regras=0, seguranca=1, testes=1, escopo=2
tickets: RT-1>eng-dados>CRITICA>BR-AUD-1; RT-2>eng-infra>ALTA>REV-01; RT-3>eng-orquestracao>ALTA>BR-AUD-3; RT-4>eng-dados>ALTA>BR-AUD-2; RT-5>eng-dados>ALTA>BR-AUD-4; RT-6>negocio-pagafacil>ALTA>BR-AUD-5; RT-7>operacoes>ALTA>SEC-01; RT-8>eng-infra>MEDIA>BR-AUD-10; RT-9>eng-infra>MEDIA>SEC-03; RT-10>testador-adversarial>MEDIA>REV-03; RT-11>eng-orquestracao>MEDIA>ORQ-3; RT-12>eng-dados>MEDIA>REV-05; RT-13>eng-dados>MEDIA>BR-AUD-6; RT-19>eng-infra>MEDIA>SEC-02; RT-20>eng-dados>MEDIA>REV-02; RT-14>eng-dados>BAIXA>BR-AUD-9; RT-15>eng-dados>BAIXA>BR-AUD-11; RT-16>eng-infra>BAIXA>SEC-04; RT-17>eng-orquestracao>BAIXA>ORQ-5; RT-18>eng-dados>BAIXA>REV-04
contestados: 0
reescrever_testes: sim
categorias: pagamento-duplicado, regra-violada, publicacao, contrato-dados, segredo-historico, iam-conflito, auditoria, orquestracao-fragil, teste-falso-positivo, criptografia
processo: brief/ca-mal-especificado (CA-22), testes/gate-sem-data-ref
cmds: ok=13 falha=2 nv=4
-->
