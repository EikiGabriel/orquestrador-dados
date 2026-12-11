# 04 — Auditoria de regras, iteração 1 (modo G)

Run: 20261211-013013-repasse-diario-sellers-pagafacil-airflow. Insumos: regras.md (BR-001..BR-024, PR-01..PR-10), 01-brief.md (CA-01..CA-32), 02-plano.md (L-01..L-07, E-1..E-3), 03-dados/infra/orquestracao-iter1.md.
Método: leitura estática do código entregue. Nenhum comando foi reexecutado por mim (sem shell nesta auditoria). Os gates citados como ok vêm dos relatórios do build e estão marcados "(build)".

## 1. Foco pedido pelo líder

### 1.1 Arquivo do dia ausente: a view mostra o dia anterior (ORQ-2 / aberto no 02-plano)
- `view_repasse_parceiro` filtra `data_repasse = (SELECT MAX(data_ref) FROM log_publicacao)` (sql/03_repasse/00_persistentes.sql:80; o espelho BigQuery faz o mesmo em infra/sql/view_repasse_parceiro.sql:13-17). A view não tem nenhuma noção de "dia corrente".
- Cenário: D publicado às 08:3x. Em D+1 o arquivo não chega. O sensor expira (dags/repasse_diario.py:122-132), o pipeline não roda e `log_publicacao` continua com MAX = D. A PagaFácil consulta "os repasses do dia" em D+1 e recebe de novo as linhas de D. Se ela fechar o lote das 09:30 com essas linhas, **paga D duas vezes**.
- Isso viola diretamente a BR-022 ("NÃO publica repasse parcial (nem de dia anterior, ...)"). A simulação do eng-dados ("DATA_REF=2026-12-02 sem arquivo ... a view não mudou", 03-dados-iter1.md:38) prova a violação, não a conformidade. **Defeito do brief:** o CA-22 dizia "não altera a view", o que induziu esse desenho. O texto correto é "a view fica sem linhas do dia".
- Parte (b) do ORQ-2, o backfill de data antiga, **está atendida**: o MAX(data_ref) não regride ao reprocessar D-k. A parte (a), ignorar arquivos posteriores à data_ref, também **está atendida** (scripts/run_pipeline.py:127).
- Agrava o problema: a execução noturna da `vendas_diario` (sem DATA_REF, E-3) usa como data_ref o arquivo mais recente (scripts/run_pipeline.py:123) e recalcula a faixa [D, ...) (sql/03_repasse/10_repasse_venda.sql:5-10, 65-66; 20_repasse_diario.sql:11-12). As linhas de D na view podem mudar depois do lote de D e ser reexpostas em D+1 com valores diferentes.

### 1.2 Desconto único de chargeback (BR-007, L-05, PR-06)
- **Desconto em dobro: não encontrado no código.** As garantias: `repasse_venda.venda_id` é PK (00_persistentes.sql:6); o estorno é agregado por venda (10_repasse_venda.sql:33-37); em `stg_estornos`, `estorno_id` é PK e `DISTINCT` descarta linha repetida idêntica (03_stg_estornos.sql:5,13). ABERTA e GANHA ficam de fora (10_repasse_venda.sql:36), e o status passa por UPPER/TRIM (03_stg_estornos.sql:17). O teste assert_chargeback_disputa cobre o caso (build: 30/30).
- **O risco real é o inverso: desconto zero na prática.** Quando a disputa vira PERDIDA (ou chega uma devolução) depois que o repasse da venda original já foi pago, a única execução que ainda alcança aquela data_repasse é o modo cálculo noturno ou um backfill. Eles reescrevem `repasse_diario` do dia já pago, e a nova data_ref nunca o republica. Resultado: o registro interno mostra o desconto, a PagaFácil pagou o valor cheio e o desconto nunca é cobrado. A PR-06 (descontar no repasse do dia da decisão) não foi implementada, e a L-05 só funciona enquanto a venda ainda não foi paga.
- Duas linhas com `estorno_id` diferente para o mesmo chargeback seriam somadas, e não existe alerta de estornos maiores que o bruto. No dado atual isso não ocorre (3 linhas, 1 chargeback PERDIDA).

## 2. Regra a regra
| BR | Estado | Evidência |
|---|---|---|
| BR-001 | ✔ | 10_repasse_venda.sql:41,45-47,54; 04_dim_seller_plano_hist.sql:11-15 (LEAD, sem sobreposição); sem plano vai para SEM_PLANO_VIGENTE (:61) |
| BR-002 | ✔ | CHECK em 00_persistentes.sql:15,34; 10_repasse_venda.sql:80 |
| BR-003 | ✔ | comissão sobre o bruto original, 10_repasse_venda.sql:54,80 |
| BR-004 | ✔ | 20_repasse_diario.sql:18; CHECK 00_persistentes.sql:28; sem truncamento; view só > 0 (:81, PR-05) |
| BR-005 | ✔ | 10_repasse_venda.sql:22-23 (UTC−3 fixo, P-01) |
| BR-006 | ✔ | 10_repasse_venda.sql:19,50 (`APROVADA`, decidido no perfil) |
| BR-007 | ✘ parcial | regra de status ✔ (:34-37); desconto pós-pagamento não é efetivado (BR-AUD-4) |
| BR-008/BR-009 | ✔ | 02_stg_liquidacao_atual.sql:15-19; 10_repasse_venda.sql:28-32,59 (empate vira LIQ_DUPLICADA e bloqueia a publicação, 30_publicacao.sql:22-30) |
| BR-010/BR-020 | ✔ | 10_repasse_venda.sql:56-57,73-74; CHECK do motivo em 00_persistentes.sql:41-42; sem cotação (build: grep 0) |
| BR-011 | ? | IAM só na view (infra/main.tf:125-129) ✔; a view expõe o dia anterior (BR-AUD-1); bi_leitura pode remover a autorização (BR-AUD-7) |
| BR-012 | ✔ colunas / ✘ unidade | 00_persistentes.sql:78. `valor_repasse` sai em centavos e a unidade não foi combinada com o parceiro (BR-AUD-5) |
| BR-013 | ✔ (DAG) | dags/repasse_diario.py:113,117,160; ressalva BR-AUD-9 |
| BR-014 | ✔ | infra/main.tf:71-72 (só objectCreator, conta por variável) |
| BR-015 | ✔ (build) | CA-18 com diff 0, contagens e md5 iguais (03-dados:16-17); não reexecutado |
| BR-016 | ✔ | 20_repasse_diario.sql:3-9,27 (sem linha vigente também retém) |
| BR-017 | ✔ (build) | assert_sem_cpf_fora_staging |
| BR-018 | ✔ árvore atual | pipeline/config.ini sem a chave `sftp_senha`; scripts/baixar_adquirente.py:16,24 lê do ambiente; gitleaks nv |
| BR-019 | ✘ | dia sem arquivo fica sem log_publicacao e sem log_alerta (BR-AUD-3); repasse de dia não publicado nunca sai (BR-AUD-2) |
| BR-021 | ✔ | dags/repasse_diario.py:113,129 |
| BR-022 | ✘ | BR-AUD-1 e BR-AUD-3 |
| BR-023 | ✔ / ✘ parcial | liberar_retido.py:38-43 grava quem e quando; liberação de data passada nunca chega à view (BR-AUD-6) |
| BR-024 | ? | ação humana de Operações; deve constar no relatório final (CA-28) |

## 3. Achados
- **BR-AUD-1 CRÍTICO (BR-022, BR-019, BR-011): pagamento em dobro.** Quando falta o arquivo do dia, a view continua publicando o dia anterior. Locais: 00_persistentes.sql:80; infra/sql/view_repasse_parceiro.sql:13-17. Correção (dados + infra): a view deve depender de um marcador da execução agendada do dia. Exemplo: mostra linhas somente se a maior data_ref com `modo='agendado'` em `log_execucao` tem `publicado=1`. Assim, uma execução sem arquivo, registrada (BR-AUD-3), esvazia a view. Teste de aceite: publicar D, rodar D+1 sem arquivo e conferir que a view tem 0 linhas. Corrigir também o texto do CA-22.
- **BR-AUD-2 ALTO (BR-019, PR-09): repasse nunca publicado.** Linhas com data_repasse num dia sem publicação (arquivo ausente, arquivo tardio depois de D+1, e fins de semana ou feriados se a adquirente não enviar arquivo) nunca entram na view, que só mostra `data_repasse = MAX`. Correção: controle de publicação por linha (`seller_id, data_repasse, publicado_em`), em que a publicação de D inclui as pendências com data_repasse ≤ D ainda não publicadas, cada uma uma única vez. Teste: D, D+1 sem arquivo, D+2; as linhas de D+1 saem em D+2, uma única vez.
- **BR-AUD-3 ALTO (BR-022, BR-019, ORQ-1):** em produção, um dia sem arquivo não grava `log_execucao` nem `log_alerta`, porque a DAG só manda e-mail (dags/repasse_diario.py:163-174). `dias_sem_arquivo` deriva de `log_execucao` (00_persistentes.sql:86-90), então assert_sem_publicacao_sem_arquivo passa sem verificar nada. Correção: `alertar_arquivo_ausente` chama o pipeline em modo de registro, com `--data-ref D` e arquivo ausente, que grava o alerta e o marcador do BR-AUD-1.
- **BR-AUD-4 ALTO (BR-007, PR-06, L-05):** um chargeback PERDIDA ou uma devolução que chega depois do pagamento da venda original não é descontado na prática. O modo cálculo e o backfill reescrevem `repasse_diario` de um dia já pago (run_pipeline.py:123; 10_repasse_venda.sql:65-66; 20_repasse_diario.sql:11-12), o que deixa o registro interno divergente do que foi pago. Correção: linha publicada vira imutável, e o ajuste posterior entra como estorno no próximo repasse a publicar do seller (PR-06), com referência ao venda_id. Teste: um chargeback PERDIDA depois da publicação desconta uma única vez no dia seguinte.
- **BR-AUD-5 ALTO (BR-012): unidade de `valor_repasse`.** O valor sai em centavos (00_persistentes.sql:78). Se a PagaFácil ler o campo como reais, paga 100 vezes o valor. Isso não está combinado (03-dados:52). Correção: publicar em reais com 2 casas, ou renomear para `valor_repasse_cent`; nos dois casos é preciso confirmar com o negócio e o parceiro (pergunta 2).
- **BR-AUD-6 MÉDIO (BR-023):** uma liberação feita depois que a data_repasse passou nunca chega à view (liberar_retido.py:7; 00_persistentes.sql:80). Resolve-se junto com BR-AUD-2.
- **BR-AUD-7 MÉDIO (BR-011, A-1 da infra):** `google_bigquery_dataset_iam_member.bi_leitura` (infra/main.tf:57-61) convive com `google_bigquery_dataset_access` no mkt_dw e pode remover a autorização da view. A troca exige o aceite do líder e do BI.
- **BR-AUD-8 MÉDIO (BR-011/BR-023, M-1 da infra):** a view BigQuery usa a coluna `log_publicacao.status`, que não existe no contrato (infra/sql/view_repasse_parceiro.sql:16 contra 00_persistentes.sql:62-65), então o apply falha. A liberação lá testa só `liberado_por` (:12). Alinhar com a view SQLite depois da correção do BR-AUD-1.
- **BR-AUD-9 BAIXO (BR-013):** `INSERT OR REPLACE` em `log_publicacao` (30_publicacao.sql:26) sobrescreve `publicado_em` no reprocessamento. Perde-se a evidência da publicação original, e um reprocesso depois das 09:00 passa a acusar violação.
- **BR-AUD-10 MÉDIO (BR-019, ORQ-4):** a conta do Composer não tem leitura no landing (infra/main.tf não tem binding para ela). Sem esse acesso, o sensor falha todo dia, nada é publicado e o alerta dispara diariamente.
- **BR-AUD-11 BAIXO (BR-007):** não há guarda para o mesmo chargeback vir com dois `estorno_id`, nem alerta para estornos maiores que o bruto (10_repasse_venda.sql:35-37).

## 4. Perguntas ao negócio (viram PENDENTE se não forem respondidas)
1. Quando o arquivo falta, a view do dia deve ficar vazia, e os repasses daquele dia saem na próxima publicação junto com os do dia? (BR-AUD-1/2)
2. `valor_repasse` vai à PagaFácil em reais (2 casas) ou em centavos? (BR-AUD-5)
3. Um chargeback perdido depois do repasse pago desconta no próximo repasse do seller (PR-06)? A fonte não tem a data da decisão. (BR-AUD-4)
4. Um retido liberado depois da data_repasse entra na próxima publicação? (BR-AUD-6)
5. A adquirente envia arquivo em fins de semana e feriados? (BR-AUD-2)

## 5. Premissas registradas
L-01..L-07 e E-1..E-3 foram aceitas como premissas. A L-01 ("última publicação com sucesso") é a origem do BR-AUD-1 e precisa ser revista. A E-3 está correta, mas o modo cálculo não pode reescrever linhas já publicadas (BR-AUD-4).

<!-- squad:resumo
status: CONCLUIDO_COM_LACUNAS
achados: C=1 A=4 M=4 B=2
categorias: regra-violada, pagamento-duplicado, publicacao, contrato-dados, iam-conflito
cmds: ok=0 falha=0 nv=1
-->
