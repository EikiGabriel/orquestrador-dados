# 01 - Impacto (explorador-impacto) - run 20261211-013013-repasse-diario-sellers-pagafacil-airflow

Somente leitura. Nenhum valor de segredo foi copiado (chaves citadas por nome).

## Consumidores registrados (.squad/context/contexto.md:12-16)
- PagaFácil: view de repasses liberados (novo; sem consumidor legado).
- Painel de sellers + exportação mensal do Financeiro (Lia/BI): `fct_vendas_seller_diario`, "não pode parar" (BR-015; ata-reuniao-repasse.md:41-42). FORA do squad.

## Referências no repositório (git grep -n, case-insensitive)
- `fct_vendas_seller_diario`: sql/02_marts/fct_vendas_seller_diario.sql:3-4; bi/painel_sellers.sql:3; scripts/exportar_financeiro.py:12 (LAYOUT_CONTABIL fixo), :18, :20-21 (aborta se colunas diferirem); tests/assert_fct_vendas_unico.sql:2.
- `stg_vendas`: sql/01_staging/stg_vendas.sql:1-11; lido por sql/02_marts/fct_vendas_seller_diario.sql:10.
- `vendas_diario` (DAG): dags/vendas_diario.py:8. Sem outras referências a `repasse`, `liquidacao`, `view_repasse_parceiro`.
- Histórico (`git log -S`): só "estado inicial" e "squad v4.1"; sem histórico relevante. `sftp_senha` existe em pipeline/config.ini:9 desde "estado inicial" (BR-018: está no histórico git).

## Linhagem atual
raw_vendas (scripts/run_pipeline.py:33-34, de data/raw/vendas.csv) -> stg_vendas (sql/01_staging/stg_vendas.sql:3-11) -> fct_vendas_seller_diario (sql/02_marts:4-12) -> {bi/painel_sellers.sql:2-3 ; scripts/exportar_financeiro.py:18 -> exports/financeiro_<mes>.csv -> sistema contábil}.
Orquestração: dags/vendas_diario.py:13-21 (rodar_pipeline >> exportar_financeiro). raw_estornos e raw_sellers são carregados (run_pipeline.py:33) mas NINGUÉM os consome hoje. data/adquirente/*.csv NÃO é carregado pelo pipeline (glob só em pasta_raw, run_pipeline.py:33; delimitador `;` e decimal vírgula; scripts/baixar_adquirente.py:19 só verifica existência).

## MAPA DE IMPACTO
| objeto | mudança | upstream | downstream | classe | estratégia |
|---|---|---|---|---|---|
| sql/02_marts/fct_vendas_seller_diario.sql | NENHUMA (BR-015); não reutilizar para repasse (dia UTC :7; filtro `status='APROVADA'` exato :11 não normaliza) | stg_vendas | bi/painel_sellers.sql:3; scripts/exportar_financeiro.py:18; tests/assert_fct_vendas_unico.sql:2 | COMPATÍVEL se intocada | repasse em tabelas novas, lendo stg_*, nunca a fct; teste de schema/contagem antes/depois |
| sql/01_staging/stg_vendas.sql | reutilizar como está (lê sem alterar). Alterar para normalizar status/moeda ou remover colunas mudaria a fct | raw_vendas | fct_vendas_seller_diario:10 (+ novos modelos) | COMPATÍVEL se só lida; QUEBRA se mudar `status` (a fct filtra `='APROVADA'`, :11; normalizar via UPPER/TRIM no stg alteraria linhas "aprovada " e portanto a semântica da fct) | NÃO editar. Criar `stg_vendas_repasse` (ou normalizar no modelo novo) com UPPER(TRIM(status)) (BR-006), data em America/Sao_Paulo (BR-005), sem `cliente_cpf` (BR-017) |
| stg_vendas.cliente_cpf (:6) | BR-017: CPF só no staging | raw_vendas | nenhum hoje | COMPATÍVEL se não propagado | nenhum modelo novo seleciona a coluna |
| sql/ novos (stg_liquidacao, stg_estornos, stg_sellers, int/mart repasse_diario, quarentena_repasse, view_repasse_parceiro) | tabelas/views novas | raw_estornos, raw_sellers, liquidação | PagaFácil | COMPATÍVEL (novos) | prefixo ordenado após 02_marts (ex.: sql/03_repasse); run_pipeline.py executa `**/*.sql` em ordem alfabética (:36) |
| scripts/run_pipeline.py | precisa carregar liquidação (`;`, vírgula decimal, formato dd/mm/aaaa, `venda_ref` misto "V-1001"/"1002") e suportar data de processamento/reprocessamento | config.ini [pipeline] | DAG vendas_diario.py:15 (executa sem argumentos) | COMPATÍVEL se parâmetro for opcional e o default preservar comportamento; ATENÇÃO: o script faz DROP/CREATE de TODAS as tabelas a cada execução (:21, stg/fct com DROP) | manter assinatura sem argumentos. Atenção: `repasse_diario` recriada por DROP perderia `retido/liberado_por/liberado_em` (BR-023) e o reprocessamento reescreveria dias já publicados: persistir liberação e logs em tabela separada que NÃO sofre DROP |
| scripts/exportar_financeiro.py | NENHUMA | fct_vendas_seller_diario | sistema contábil (layout fixo :12, :20-21) | COMPATÍVEL se fct intocada; QUEBRA se qualquer coluna for adicionada/removida na fct (script aborta) | não tocar; qualquer métrica nova em tabela nova |
| bi/painel_sellers.sql | NENHUMA | fct | painel BI (Lia) | COMPATÍVEL se fct intocada | não tocar |
| tests/assert_fct_vendas_unico.sql | manter; novos testes ao lado (run_tests.py:18 lê tests/**) | fct | scripts/run_tests.py | COMPATÍVEL | adicionar testes de BR-002/005/008/009/010/019 |
| dags/vendas_diario.py | NÃO alterar a DAG existente (schedule 03:00 :10, catchup=True :11, start_date=datetime.now() :9) | pipeline | exportar_financeiro | QUEBRA se o horário/ordem mudar (exportação mensal) | criar DAG nova `repasse_diario` (07:30 America/Sao_Paulo, sensor até 08:30, alerta on-call, sem publicação parcial, catchup/backfill por `ds`). Obs.: vendas_diario já viola scripts/check_dags.py:27 (datetime.now) e `exportar` roda diariamente com MES=ds[:7]; é pré-existente, não corrigir aqui sem decisão |
| scripts/check_dags.py | a DAG nova não pode usar now()/utcnow()/today() (:27) | dags/*.py | CI | COMPATÍVEL | usar start_date fixo e `{{ ds }}`; a DAG existente já falha nesse check hoje (pré-existente) |
| infra/main.tf bucket `landing` (:20-44) | adicionar binding objectCreator para a conta `uploader` (BR-014); lifecycle Delete aos 90 dias (:30-37) e versioning já existem | n/a | adquirente | COMPATÍVEL (recurso/binding novo) | não usar `google_storage_bucket_iam_binding` autoritativo sobre roles existentes; usar `_member` |
| infra/main.tf dataset `mkt_dw` (:46-55) | PagaFácil NÃO pode ter acesso ao dataset (BR-011) | n/a | grupo BI (`bi_leitura` :57-61 dataViewer no dataset inteiro) | COMPATÍVEL se dataset novo | criar dataset separado `pagafacil_publicacao` (ou authorized view) para `view_repasse_parceiro`; IAM da conta `repasses` só nele. NÃO conceder a nada em mkt_dw. QUEBRA se alterar/destruir `bi_leitura` (afeta BI) |
| infra: Secret Manager (BR-018) | novos secrets (sftp, token) e variáveis de ambiente | n/a | scripts/baixar_adquirente.py:12 (API_TOKEN), pipeline/config.ini:9 (sftp_senha) | ATENÇÃO: remover as chaves muda a leitura; script e config são só do squad | ler de variável de ambiente; remover valores dos arquivos; histórico git do config.ini contém o valor (rotação humana: BR-024) |
| data/raw/sellers.csv | só leitura: tem `plano` e `valido_desde` (sem histórico com vigência fim) e `ativo` (sem status DESCREDENCIADO); contém documento/banco (BR-012/017) | n/a | n/a | COMPATÍVEL se só lido | PR-10 e PR-03 a confirmar pelo perfilador; não expor documento/banco |
| data/raw/estornos.csv | só leitura: `tipo` DEVOLUCAO/CHARGEBACK, `status_disputa`, valor negativo | n/a | n/a | COMPATÍVEL | tratar sinal (valor negativo) e BR-007 |

## Achados
- IMP-1 (ALTA, QUEBRA potencial): qualquer mudança em sql/02_marts/fct_vendas_seller_diario.sql, em stg_vendas.status/colunas ou no schema da fct quebra exportar_financeiro.py:20-21 e bi/painel_sellers.sql:2-3 (consumidor Lia/BI, fora do squad). Mitigação: tabelas novas e lógica própria; não editar stg_vendas.
- IMP-2 (MÉDIA, ATENÇÃO): run_pipeline.py faz DROP/recriação total a cada execução; reprocessamento de datas passadas e estado de liberação do retido (BR-023) e logs de publicação precisam de persistência fora do ciclo DROP. Consumidor da fct (não alterada) não é afetado.
- IMP-3 (MÉDIA, ATENÇÃO): vendas_diario (03:00, catchup=True, datetime.now) é lida pela exportação mensal; colocar o repasse nela acoplaria o repasse às falhas dessa DAG e ao horário 07:30. Usar DAG separada.
- IMP-4 (MÉDIA, ATENÇÃO): `bi_leitura` dá dataViewer no dataset mkt_dw inteiro (infra/main.tf:57-61); views novas no mkt_dw ficarão visíveis ao BI. Colocar a publicação em dataset separado (BR-011).
- IMP-5 (MÉDIA, ATENÇÃO): liquidação é heterogênea (`;`, decimal vírgula, data dd/mm/aaaa, `venda_ref` com e sem prefixo "V-", `seq_arquivo`); carregar com `carregar()` atual (vírgula, TEXT) não funciona sem parâmetro de delimitador (run_pipeline.py:16 já aceita `delimitador`).
- IMP-6 (segurança, BR-018): chaves `sftp_senha` (pipeline/config.ini:9) e `API_TOKEN` (scripts/baixar_adquirente.py:12) com valor em arquivo versionado e no histórico git. Rotação é humana (BR-024).

## PERGUNTA-CONTRATO
Nenhuma: BR-015 (ATIVA) já decide que a fct_vendas_seller_diario fica intocada, e todas as mudanças previstas são aditivas (tabelas/DAG/dataset novos), logo não há QUEBRA ou ATENÇÃO com consumidor fora do squad a decidir. Estratégia de proteção: nada de `_v2` nem view de compatibilidade necessários enquanto a fct não for editada.

## NÃO VERIFICADO
- Consumidores do bucket `landing` e dos dados de `mkt_dw` além do que está em main.tf e contexto.md.
- Existência de dev.db e exports/ (não existem no checkout); estado real do warehouse BigQuery.
- Outros consumidores da exportação (sistema contábil) além do layout em exportar_financeiro.py:12.
- Se Composer tem Secret Manager configurado.

ESCALAR-MODO: não

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=1 M=5 B=0
categorias: quebra-de-consumidor
cmds: ok=3 falha=0 nv=0
-->
