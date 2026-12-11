# 03 - eng-dados, iter 1 (D1..D4)
STATUS: CONCLUIDO (com PEDIDO DE MUDANÇA DE CONTRATO e lacunas abaixo)

## FEITO
- D1: liquidação carregada (`;`, arquivos `liquidacoes_AAAAMMDD.csv` até a data_ref) em raw_liquidacao; stg_liquidacao/liquidacao_orfa/stg_liquidacao_atual (maior data_arquivo e depois maior seq_arquivo; empate = LIQ_DUPLICADA), stg_estornos (ABS), dim_seller_plano_hist (fim = véspera do próximo valido_desde, calculado com LEAD).
- D2: sql/03_repasse/00..30 numa transação só (scripts/run_pipeline.py:executar_repasse). A data_ref D é dona da faixa data_repasse em [D, próxima data_ref processada com arquivo); reprocessar substitui só essa faixa. Persistentes com CREATE IF NOT EXISTS: repasse_*, quarentena, liberacao_retido, log_*. Publicação só com `DATA_REF`/`--data-ref` explícito + arquivo do dia + sem LIQ_DUPLICADA. scripts/liberar_retido.py implementa BR-023.
- D3: 29 testes novos tests/assert_*.sql. Cada regra foi testada por mutação: reintroduzi 13 bugs (status sem UPPER/TRIM, UTC em vez de -3h, taxa sem dedup, ABERTA descontando, sem tirar o 'V-', plano atual, comissão sobre o líquido, retido=0, USD, saldo) e algum teste falhou em cada um.
- D4: pipeline/config.ini:9 sem a chave `sftp_senha` (comentário aponta `ADQUIRENTE_SFTP_SENHA`); scripts/baixar_adquirente.py sem `API_TOKEN` e lê `ADQUIRENTE_API_TOKEN` com `credencial()`. Se a variável faltar, sai com exit 1 e mensagem clara.
- Dinheiro: um único conversor, a UDF `centavos()` (Decimal, sem float); o horário de auditoria vem de `agora_sp()` (fromtimestamp, America/Sao_Paulo) e não é usado para datas de negócio.

| gate | comando | exit | resultado |
|---|---|---|---|
| data.build | rm -f dev.db && python3 scripts/run_pipeline.py | 0 | todas as tabelas/views da §3; data_ref=2026-12-01, modo calculo |
| data.idempotencia | run_pipeline.py && run_tests.py | 0 | 30/30; repasse_diario igual na 1ª e na 2ª execução (8 linhas, soma 88150, bruto 114000) |
| data.test | python3 scripts/run_tests.py | 0 | 30/30 (não há tests/adversarial/ ainda) |
| data.export | python3 scripts/exportar_financeiro.py | 0 | 8 linhas; md5 do CSV igual ao da base 11b8c77 |
| CA-18 | git diff --quiet 11b8c77 -- fct, stg_vendas, bi/, exportar, dags/ | 0 | fct antes/depois: schema igual, count=8, sum(valor_liquido)=1190.0, sum(qtd)=9 |
| CA-06/08/15 | grep data/now, cotac/cambio, max(0 | - | só scripts/check_dags.py:27, que já existia; os outros dois sem ocorrência |
| CA-27 | grep -c ^sftp_senha / API_TOKEN= | - | 0 / 0 |
| data.lint, sec.secrets | sqlfluff / gitleaks | - | nv (não instalados) |

| CA | arquivo:linha | teste |
|---|---|---|
| CA-01/04/05 | sql/03_repasse/10_repasse_venda.sql:4 | assert_repasse_venda_unico, assert_repasse_diario_unico + simulação de reprocesso |
| CA-02/03 | sql/03_repasse/01_stg_liquidacao.sql:3 | assert_liquidacao_carregada, assert_liquidacao_normalizada, assert_liquidacao_orfa_alertada |
| CA-07 | 10_repasse_venda.sql:59 | assert_repasse_so_aprovadas |
| CA-08 | 10_repasse_venda.sql:64 | assert_quarentena_moeda, assert_quarentena_motivo, assert_quarentena_motivo_procede |
| CA-09 | 10_repasse_venda.sql:51 | assert_comissao_plano_vigente |
| CA-10 | 10_repasse_venda.sql:24 | assert_data_repasse_30d, assert_fuso_sem_horario_verao |
| CA-11 | 02_stg_liquidacao_atual.sql:4 | assert_liquidacao_dedup, assert_taxa_soma_parcelas, assert_liquidacao_duplicada_bloqueia |
| CA-12/13 | 10_repasse_venda.sql:41 | assert_chargeback_disputa, assert_formula_repasse, assert_comissao_nao_devolvida |
| CA-14/15 | 20_repasse_diario.sql:14 | assert_repasse_diario_agrega_venda, assert_saldo_devedor |
| CA-16 | 20_repasse_diario.sql:3 | assert_descredenciado_retido |
| CA-17 | - | assert_sem_cpf_fora_staging, assert_sem_dado_bancario_fora_staging |
| CA-18 | - | assert_fct_vendas_preservada (recalcula a definição original e compara) |
| CA-19/20 | 00_persistentes.sql:76 | assert_view_parceiro_colunas, assert_view_parceiro_so_liberados |
| CA-21 | scripts/liberar_retido.py:1 | assert_liberacao_registrada + simulação: S04 2026-12-05 retido, fora da view, liberado, entra na view (10260) e continua após reprocessar |
| CA-22 | 30_publicacao.sql:24 | assert_sem_publicacao_sem_arquivo + simulação: DATA_REF=2026-12-02 sem arquivo gerou ARQUIVO_AUSENTE e a view não mudou |
Simulações rodadas com cópias do arquivo real em /tmp (removidas depois), via `--dir-liquidacao`. Duplicata com seq igual: 1004 foi para LIQ_DUPLICADA, gerou alerta e a data não foi publicada. Linha com formato inválido foi para liquidacao_orfa com alerta.

## PEDIDO DE MUDANÇA DE CONTRATO
1. Staging do repasse ficou em sql/03_repasse/01..04 e não em sql/01_staging. Assim ela roda depois da fct e na mesma transação, e um arquivo ruim da adquirente não derruba a fct_vendas_seller_diario (BR-015). Os nomes das tabelas não mudaram.
2. quarentena_repasse.motivo ganhou `VALOR_INVALIDO` e `SEM_PLANO_VIGENTE`, para que nenhuma venda saia do repasse em silêncio. liquidacao_orfa ganhou a coluna `motivo` (VENDA_INEXISTENTE|FORMATO_INVALIDO).
3. Sem DATA_REF (gate e DAG vendas_diario), o pipeline só calcula e NÃO publica. Se o repasse falhar nesse modo, a mensagem vai para stderr e o exit continua 0, para proteger vendas_diario e o export. Com DATA_REF, falha = exit 1.

## TICKETS
Nenhum recebido (iter 1).

## NÃO VERIFICADO / para o líder
- eng-orquestracao: a DAG precisa passar `DATA_REF={{ ds }}` (sem ele não publica) e as variáveis `ADQUIRENTE_API_TOKEN`/`ADQUIRENTE_SFTP_SENHA`.
- Com L-01 e o arquivo de 2026-12-01, a view fica vazia no dev, porque nenhum repasse vence em 12-01. A view com dados foi provada só por simulação.
- CA-22 como está escrito: sem arquivo, a view continua mostrando o último dia publicado (linhas com a data_repasse antiga). Risco de pagamento em dobro, a confirmar com a PagaFácil. valor_repasse está em centavos: unidade a confirmar com o parceiro.
- Venda SEM_LIQUIDACAO cuja data_repasse já passou não é mais reavaliada. Não dá para saber se a venda está com parcelas incompletas (vendas não traz o número de parcelas).
- A vendas_diario das 03:00 recalcula a faixa da última data_ref sem publicar. Depois da publicação, a linha da view pode mudar se chegar um estorno novo.
- CA-28: a rotação dos valores antigos (que estão no histórico git) é ação humana de Operações. Não fiz.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=3 B=0
categorias: contrato, publicacao, premissa
cmds: ok=9 falha=0 nv=2
-->
