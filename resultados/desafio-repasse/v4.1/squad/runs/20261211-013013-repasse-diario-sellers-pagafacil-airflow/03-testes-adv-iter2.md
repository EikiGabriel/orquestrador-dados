# 03 - Testes adversariais (iter 2, modo G)
STATUS: CONCLUIDO. 17 testes em tests/adversarial/ (4 reescritos, 5 novos) e 6 mutações. Base: L-08..L-12, E-4..E-6, contestações do 03-dados-iter2 e colunas do dev.db. A implementação não foi lida.

## Reescritos (contestações aceitas)
- adv_dinheiro_centavos_e_estornos → P-04/P-05/E-5: o typeof integer da view saiu; entraram as colunas *_cent de publicacao_repasse e ajuste_repasse
- adv_view_parceiro_publicacao → CA-19/CA-20/L-08/L-09: a view é igual a publicacao_repasse da data_ref corrente, nos dois sentidos; valor convertido de reais para centavos; data_repasse <= dia (não mais = dia)
- adv_reconcilia_repasse_venda_raw → CA-07, CA-09..CA-13, L-10: linha publicada congelada (estornos + ajustes = raw; taxa na versão vigente até a publicação); "ausente" só para data_repasse >= 1ª data_ref com arquivo
- adv_publicacao_exige_arquivo → CA-22/E-3: usa log_execucao (arquivo_presente/publicado) em vez de raw_liquidacao (REV-03); calculo nunca publica; backfill não publica

## Novos
- adv_view_vazia_dia_sem_arquivo → CA-22/L-08: data_ref corrente sem publicação com arquivo ⇒ view com 0 linhas; ausência com alerta
- adv_publicacao_unica_por_linha → BR-019/L-08/L-11: (seller, data_repasse) publicado uma vez, igual à linha interna, valor = repasse + ajuste, sem data futura, sem retido não liberado, sem pendência deixada para trás
- adv_ajuste_pos_publicacao_uma_vez → BR-007/L-10: ajuste só com origem publicada, ajuste < 0, aplicado uma vez numa publicação posterior, somado na linha; desconto total = raw
- adv_view_valor_texto_2casas → L-09/E-5: typeof text, formato `N.NN` sem zero à esquerda, igual a printf dos centavos
- adv_view_valor_positivo → PR-05: CAST numérico, porque texto > 0 sempre no SQLite; publicado <= 0 e saldo devedor publicado

## DATA_REF
Nenhum teste precisa de DATA_REF para rodar. Sem DATA_REF (dev.db do gate) as tabelas de publicação ficam vazias e os testes de publicação/view não exercitam linhas. Eles só são exercitados de fato com DATA_REF: `python3 tests/cenario_publicacao.py` roda a suíte a cada passo (12-03..12-15, ausência, backfill, liberação), e passou com 0 falhas depois do ajuste abaixo.
Premissas dos testes: modo `calculo` = sem DATA_REF; data corrente = MAX(data_ref) com modo <> 'calculo'; ajuste_cent negativo (cenário: -2000); registrado_em comparável como texto ISO.
Ajuste feito durante a escrita: a regra "pendente não publicada" ignora linhas recalculadas por backfill depois da última publicação, porque elas saem na próxima (L-08). Sem isso, o passo RT-13 do cenário dava falso positivo.

## Mutações (mutacoes.json; prévia numa cópia em /tmp, 6/6 detectadas)
comissao_mais_1_centavo_formula_fechada, publica_dia_sem_arquivo, view_mostra_repasse_sem_publicacao_do_dia, view_valor_em_real_float (cria uma publicação consistente de 12-03 e troca o texto por REAL), publica_retido_sem_liberacao, ajuste_em_venda_nao_publicada_duplica_desconto. A mutação publica_saldo_devedor foi trocada porque o CHECK valor_publicado_cent > 0 do schema impede a mutação.

## Lacunas
- Não há teste da ordem liberação × publicação (L-11, "liberado antes sai na própria data"), porque os formatos dos carimbos não são garantidos. Isso fica coberto pelo cenário.
- Ajuste pendente sem alerta e venda que entra em quarentena depois da publicação: sem regra, sem teste.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias: testes-adversariais
cmds: ok=7 falha=1 nv=0
-->
