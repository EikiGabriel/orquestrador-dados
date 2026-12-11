# 03 - eng-dados, iter 2 (RT-1, RT-4, RT-5, RT-13; junto: RT-20/REV-02, RT-14/BR-AUD-9)
STATUS: CONCLUIDO (com PEDIDO DE MUDANÇA DE CONTRATO e CONTESTAÇÕES de testes adversariais)

## FEITO
- Controle de publicação por linha: `publicacao_repasse` (PK seller_id+data_repasse, uma vez só, nunca alterada) e `ajuste_repasse` (L-10, venda_id de referência). A publicação da data D leva toda linha com data_repasse <= D ainda não publicada, positiva, e não retida ou já liberada (L-08, L-11) (30_publicacao.sql:38).
- View (00_persistentes.sql:110): lê a publicação da maior data_ref com modo diferente de cálculo. Se essa data não publicou, a view tem 0 linhas (L-08). `valor_repasse` = texto decimal exato com 2 casas, via printf a partir dos centavos e sem passar por REAL (decisão do líder sobre a L-09; 6550→`65.50`, -2000→`-20.00`).
- Linha publicada imutável: 10_/20_ não apagam nem recalculam grupos publicados. A diferença posterior vira ajuste (10_repasse_venda.sql:80), aplicado uma única vez na próxima linha do seller que continue positiva. Senão fica pendente (PR-02).
- Só a maior data_ref agendada publica (backfill não publica), e uma vez por data_ref (INSERT sem REPLACE: resolve o BR-AUD-9). `publicado` vem de `temp.decisao` e não do carimbo (REV-02). `--registrar-ausencia` grava alerta e log_execucao (modo `ausencia`), não publica, sai com 0 (run_pipeline.py:85,130).
- Bug achado e corrigido nesta iteração: venda em quarentena num grupo publicado perdia a quarentena ao reprocessar.

| gate | comando | exit | resultado |
|---|---|---|---|
| data.build (refeito após a troca para texto) | rm -f dev.db && python3 scripts/run_pipeline.py | 0 | data_ref=2026-12-01, modo cálculo, nada publicado |
| data.idempotencia | run_pipeline.py && run_tests.py | 0 | 46/46 |
| data.test | python3 scripts/run_tests.py | 0 | 46/46 (34 próprios + 12 adversariais) |
| data.test.adv | python3 scripts/run_tests.py tests/adversarial | 0 | 12/12 (no dev.db sem DATA_REF) |
| data.export | python3 scripts/exportar_financeiro.py | 0 | 8 linhas; CA-18: `git diff --quiet 11b8c77` em stg, marts, bi/, export, vendas_diario dá 0 |
| data.cenario | python3 tests/cenario_publicacao.py | 0 | 0 expectativas falharam (refeito com texto decimal, ex.: `65.50`); roda run_tests.py depois de cada passo, com DATA_REF real |
| mutação | 6 bugs reintroduzidos numa cópia | 1 | todos detectados (M1 view do dia anterior, M2 só data_repasse=D, M3 reescrita, M4 sem ajuste, M5 publicado por modo, M6 liberado depois) |
| data.lint, sec.secrets | sqlfluff / gitleaks | - | nv (não instalados) |

| CA / ticket | arquivo:linha | teste |
|---|---|---|
| RT-1 / CA-22 | 00_persistentes.sql:110; 30_publicacao.sql:24 | assert_view_vazia_dia_sem_arquivo.sql (pega M1); cenario_publicacao.py:78 (D=12-03 publica 65.50; D+1 sem arquivo, view com 0; --registrar-ausencia com arquivo tardio, view com 0) |
| RT-20 / REV-02 | 30_publicacao.sql:74 | assert_log_execucao_publicado.sql (pega M5) |
| RT-4 / BR-019 | 30_publicacao.sql:38 | assert_publicacao_pendente_uma_vez.sql (pega M2); cenario:97 (12-09, 12-10 ausente, S02 12-10 172.00 sai em 12-11 e não aparece em 12-12; reprocessar 12-12 dá o mesmo resultado) |
| RT-5 / BR-007 | 10_repasse_venda.sql:80; 20_repasse_diario.sql:14,36 | assert_publicacao_imutavel_ajuste.sql (pega M3) e assert_chargeback_disputa.sql (pega M4); cenario:116 (S5: 12-03 fica em 6550 após cálculo e backfill; -20.00 sai em 12-09 (42.75→22.75) e não se repete em 12-15) |
| RT-13 / BR-023 | 30_publicacao.sql:38 | cenario:138 (S04 12-05 retido; liberado; reprocessar 12-05 não reabre; 12-06 publica 102.60; 12-07 não repete) (pega M6) |
| CA-20 / L-09 | 00_persistentes.sql:110 | assert_view_parceiro_so_liberados.sql (texto `N.NN` sem os pontos = centavos publicados; typeof `text`) |

## TICKETS
- RT-1 RESOLVIDO, RT-4 RESOLVIDO, RT-5 RESOLVIDO e RT-13 RESOLVIDO (prova nas tabelas acima). RT-20 e RT-14 também resolvidos, porque são a mesma lógica.
- CONTESTADO, teste do testador (não editei tests/adversarial/). Os itens abaixo passam no gate e só falham nos cenários com DATA_REF:
  - adv_dinheiro_centavos_e_estornos.sql exige `typeof(valor_repasse)='integer'`, o que contradiz a L-09 e a decisão do líder (texto decimal com 2 casas).
  - adv_view_parceiro_publicacao.sql: `nao_casa_ou_retido` compara centavos com reais (L-09), e `fora_do_dia_publicado` exige data_repasse = dia, o que contradiz a L-08 (pendências saem na próxima).
  - adv_reconcilia_repasse_venda_raw.sql: `ausente_sem_quarentena` já falha com o código da iter 1 (15ee5e6), com DATA_REF=2026-12-09, para as vendas 1001 e 1007 (data_repasse anterior à 1ª data_ref, que nunca é calculada). `diverge` depois da publicação é esperado pela L-10 (linha congelada + ajuste).
  - adv_publicacao_exige_arquivo.sql: falha no backfill (REV-03/RT-10).

## PEDIDO DE MUDANÇA DE CONTRATO
1. Tabelas novas `publicacao_repasse` e `ajuste_repasse` (00_persistentes.sql:77,92), e `log_execucao.modo` ganha o valor `ausencia`. A view passa a ler `publicacao_repasse`, e as colunas continuam as 4 do Contrato.
2. ACEITOS pelo líder: os itens 1 e 3. `valor_repasse` passou a texto decimal exato, por decisão do líder; no BQ continua NUMERIC.
3. Arquivo novo `tests/cenario_publicacao.py`. Proponho o gate `data.cenario: python3 tests/cenario_publicacao.py` (só dev, roda numa cópia em /tmp e não toca dev.db nem data/).
4. Para o RT-2 (infra): a view BQ deve espelhar esta. Ela lê `publicacao_repasse` com `data_publicacao = MAX(log_execucao.data_ref WHERE modo <> 'calculo')`, e `valor_repasse` vem como NUMERIC de `valor_publicado_cent/100`. Retido e liberado já são filtrados na publicação.

## NÃO VERIFICADO
- Venda cancelada ou que entra em quarentena depois da publicação não gera ajuste nem alerta (ligado ao RT-12). Ajuste que não cabe na linha do seller fica pendente sem alerta.
- Liberação no mesmo segundo da publicação conta como posterior (o carimbo é em segundos), então só afeta o teste.
- O parse da DAG no Airflow e o apply da view BQ não foram verificados.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=2 B=1
categorias: publicacao, contrato-dados, teste-falso-positivo
cmds: ok=17 falha=2 nv=2
-->
