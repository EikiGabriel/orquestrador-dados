# 05-revisao-iter2 (revisor, iteração 2)
VEREDITO: MUDANÇAS_SOLICITADAS
Bloqueio: SEC-008 = BR-AUD-04, reclassificado de MÉDIA para ALTA (REV-009). vendas_interno sem `access` cai no ACL padrão do BigQuery (projectReaders lê CPF), o que viola PR-6 e contradiz o comentário de main.tf:108. Pela §5 do protocolo, regra violada é ALTA.

## Rubrica
| dimensão | nota | evidência |
|---|---|---|
| correcao | 1 | dev correto; idempotência provada (iterdump igual, raw=11, ctl=11). Bordas: ORQ-008 (symlink) e REV-007 (valor com mais de 4300 dígitos dá traceback e exit 1); nada errado publicado |
| regras | 0 | PR-6 violada pela IaC (vendas_interno sem access) |
| seguranca | 0 | SEC-008 ALTA aberto; SEC-001 = AÇÃO HUMANA; SEC-002..006 resolvidos; SEC-009 BAIXA |
| testes | 1 | gates verdes; RTs com teste que falha na regressão; pontos fracos ADV-004 e ADV-005 |
| escopo | 2 | só arquivos dos donos |

## Gates reexecutados (todos batem)
data.build 0 | data.idempotencia 0 (34/34) | data.test 0 (34/34) | data.test.adv 0 (14/14) | sondas 0 (297/0/0) | autoteste 0 (77 checagens; o relatório dizia 103, REV-008) | fmt 0 | validate 0 | checkov 0 (14/0/1) | sondas contra 15cecc7: 67 FALHA (discriminam) | greps sem ocorrência | env inválido exit 2 com sha igual. gitleaks/sqlfluff/plan: NÃO VERIFICADO.
RT-1..RT-12: todos OK pelo "pronto quando" (RT-11 com resíduo = SEC-008).

## Achados
| ID | Sev | Problema | Destino |
|----|-----|----------|---------|
| SEC-008/BR-AUD-04 | ALTA | ACL padrão do vendas_interno | RT-13 |
| ORQ-008 | MÉDIA | PIPELINE_DB symlink substitui o link | RT-14 |
| SEC-010 | INFO | lock sem O_NOFOLLOW | RT-14 |
| ORQ-009/ORQ-010 | BAIXA | stdout quebrado / .lock apagado | doc no RT-14; código = recomendação |
| SEC-009/BR-AUD-05 | BAIXA | pedido_id cru no stderr | RT-15 |
| REV-007 | BAIXA | int() de mais de 4300 dígitos dá traceback | RT-15 |
| ADV-005 | BAIXA | schema de ctl sem assert eng | RT-16 |
| ADV-004 | MÉDIA | controle derivável do banco | recomendação, sem ticket (exige duas regressões; data.test com adv pega) |
| REV-008 | BAIXA | relato de "103" vs 77 no autoteste | líder corrige o relatório |
| BR-AUD-06 | INFO | dev não grava em vendas_interno | humano (deploy) |
Continuam como AÇÃO HUMANA: SEC-001, ORQ-006, ORQ-007, plan/apply, auditConfigs, GRANT de leitura, BR-007, BR-011, salt de prod.

## Tickets
- RT-13 → eng-infra: vendas_interno com `access` explícito e autoritativo: OWNER special_group projectOwners; WRITER user_by_email = e-mail da SA do pipeline; dynamic access READER group_by_email para a nova var `leitores_interno` (list(string), default [], validação que proíbe público e domain:). Sem projectReaders/projectWriters/allAuthenticatedUsers. Remover google_bigquery_dataset_iam_member.pipeline_vendas_interno_editor. Comentário: bloco autoritativo; preencher leitores = AÇÃO HUMANA. Não mexer em vendas, bucket nem nomes | pronto quando: fmt/validate 0; checkov Failed 0; blocos access exatos; grep projectReaders|projectWriters|allAuthenticatedUsers|pipeline_vendas_interno_editor sem ocorrência; plan esperado relatado.
- RT-14 → eng-dados: (a) realpath no destino; (b) lock com O_NOFOLLOW, exit 2 se o lock for symlink; (c) README: PIPELINE_DB pode ser link (o alvo é atualizado), rodar com saída para arquivo (exit 120 = stdout fechado), lock e banco fora de diretório com limpeza automática | pronto quando: link.db continua link, a.db atualizado (inode mudou), só a.db.lock existe; lock como link dá exit 2 sem criar o alvo; gates verdes; sondas 0 FALHA.
- RT-15 → eng-dados: (a) pedido_id nas mensagens com caracteres de controle escapados e tamanho limitado (~40); (b) máscara de CPF no print final de ERRO; (c) valor com mais de 22 caracteres antes do ponto rejeitado sem int(), com exit 3 e pedido_id | pronto quando: pedido_id CPF → `***CPF***`; `"1002\nERRO: falso"` → uma linha com \n escapado; `'9'*5000+'.00'` → exit 3 sem traceback; dev exit 0; sondas 0 FALHA.
- RT-16 → eng-dados: assert eng de schema de ctl_carga_raw (pragma_table_info: INTEGER, notnull=1), retornando só rótulos | pronto quando: ctl sem NOT NULL reprova um assert eng; dev verde.
Iteração 3: o testador só roda EXECUTAR (o contrato não muda).
