# 03 — eng-infra, iteração 2 (RT-2, RT-19, RT-8/ORQ-4)
STATUS: CONCLUIDO (estático; nada aplicado). Adendo: view BQ sincronizada com a iter 2 do eng-dados (final do arquivo).

## FEITO
- infra/sql/view_repasse_parceiro.sql: só as 4 colunas do Contrato; dia = MAX(log_execucao.data_ref) e só se essa data_ref está em log_publicacao (L-08: dia sem arquivo = 0 linhas); retido exige liberado_por E liberado_em; valor_repasse = ROUND(CAST(repasse_cent AS NUMERIC)/100, 2) (L-09); sem log_publicacao.status.
- infra/main.tf: `bi_leitura` migrado para `google_bigquery_dataset_access` READER, group_by_email = mesmo grupo (L-12); descrição da view = reais, NUMERIC, 2 casas.
- infra/main.tf: `landing_leitura_composer` (objectViewer no landing para var.composer_sa_email, ORQ-4). ACL do landing: escreve = uploader (objectCreator); lê = Composer.

## Impacto (plano esperado em dev): +2 a criar, 1 a alterar, 1 a destruir (sobre a iter 1)
- criar: google_bigquery_dataset_access.bi_leitura, google_storage_bucket_iam_member.landing_leitura_composer
- destruir: google_bigquery_dataset_iam_member.bi_leitura (mesmo grupo e mesmo acesso, agora por dataset_access)
- alterar (ou recriar, se ainda não aplicado): google_bigquery_table.view_repasse_parceiro (query + descrição)
- Risco de ordem no apply: destruir o iam_member remove a entrada READER do grupo. Se o create rodar antes, o BI perde acesso. Mitigação (ação humana): depois do apply, rodar `terraform -chdir=infra plan -var-file=dev.tfvars -input=false`. Esperado: 0 mudanças. Se aparecer create de bi_leitura, aplicar de novo. Avisar o BI antes (L-12).

| gate | comando | exit | resultado |
|---|---|---|---|
| infra.format | terraform -chdir=infra fmt -check -recursive | 0 | ok |
| infra.validate | terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate | 0 | "The configuration is valid" |
| RT-2 grep | grep -n status infra/sql/view_repasse_parceiro.sql | 1 | 0 ocorrências (esperado) |
| simulação lógica | view traduzida p/ SQLite em /tmp/infra-rt2/n.db (schema de 00_persistentes.sql) | 0 | D: só não retido/liberado completo, >0, em reais (89.55); D+1 sem arquivo: 0 linhas |
| sec.iac | checkov -d infra --quiet --compact | 1 | 9 ok / 4 falhas iguais à iter 1 (CKV_GCP_62, CKV_GCP_81 x2, CKV_GCP_80); nenhuma nova |
| infra.plan | terraform -chdir=infra plan -var-file=dev.tfvars -input=false | - | nv (sem credencial GCP) |

## TICKETS
- RT-2 RESOLVIDO: prova = grep sem status, validate 0 e simulação acima. ACL da view inalterada: lê = só a PagaFácil (table IAM). Ressalva: a view espelha as regras L-08/L-09 e a exigência de liberado_*, não o texto final do eng-dados (ver abaixo).
- RT-19 RESOLVIDO: main.tf bi_leitura = google_bigquery_dataset_access READER; nenhum google_bigquery_dataset_iam_* restante no mkt_dw (`grep -n dataset_iam infra/main.tf` = 0).
- RT-8/ORQ-4 RESOLVIDO: `grep -n composer infra/main.tf` mostra landing_leitura_composer (:83-87).

## NÃO VERIFICADO
- Sincronia com sql/03_repasse/30_publicacao.sql: até o fim desta iteração o eng-dados não tinha mudado sql/ (git status limpo, e a view SQLite está em 00_persistentes.sql:76-82, ainda com o bug BR-AUD-1). Se o RT-1/RT-4 introduzir um controle por linha publicada (ex.: tabela/coluna nova), a view BQ precisa ler esse controle, e essa coluna precisa entrar no Contrato. Hoje ela não faz o carry-over do RT-4.
- Tipos no BigQuery: a view assume data_repasse e data_ref do mesmo tipo, e repasse_cent INT64. As tabelas precisam existir no mkt_dw antes do apply.
- infra.plan e apply: ação humana, `terraform -chdir=infra plan -var-file=dev.tfvars -var="composer_sa_email=..." -input=false`.
- infracost: não instalado (`curl -fsSL https://raw.githubusercontent.com/infracost/infracost/master/scripts/install.sh | sh`).
- Simulação extra numa cópia de dev.db: o hook bloqueou (DELETE sem WHERE). Refiz num banco novo em /tmp, sem DELETE.

## ADENDO (pedido do líder após o 03-dados-iter2): substitui a seção RT-2 e o 1º item de NÃO VERIFICADO
- view: lê `publicacao_repasse` com `data_publicacao = MAX(log_execucao.data_ref WHERE modo <> 'calculo')`, espelhando 00_persistentes.sql:109-115. valor_repasse = ROUND(CAST(valor_publicado_cent AS NUMERIC)/100, 2). Retido, valor > 0 e uma vez só já vêm garantidos pela escrita (30_publicacao.sql).
- main.tf: novas `google_bigquery_table.publicacao_repasse` e `log_execucao` no mkt_dw, só schema e sem dados (DATE, INT64, STRING), com deletion_protection e labels. A ACL é herdada do mkt_dw. A view ganhou depends_on nelas. ajuste_repasse não foi declarada porque a view não a lê.
- Impacto: +2 a criar. Total da iter 2: +4 criar, 1 alterar, 1 destruir.
- Gates: fmt -check exit 0; validate exit 0; `grep -n status` da view exit 1 (0 ocorrências). Teste comparativo em /tmp/infra-rt2/m.db, view BQ traduzida contra a view SQLite: D, D+1 com ausência (0 linhas), modo cálculo (0 linhas) e pendência de 12-10 saindo em 12-11 deram valores iguais.
- Diferença só de tipo: o SQLite expõe texto decimal ('65.50') e o BQ expõe NUMERIC (65.50). O valor é exato nos dois, e o NUMERIC segue a L-09 por ordem do líder.
- PEDIDO DE MUDANÇA DE CONTRATO: entram no mkt_dw `publicacao_repasse` e `log_execucao` (tipos acima: datas como DATE e horários como STRING ISO). A carga SQLite→BQ não existe neste repo; quem for carregar precisa respeitar esse schema.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=0 M=0 B=0
categorias:
cmds: ok=7 falha=1 nv=2
-->
