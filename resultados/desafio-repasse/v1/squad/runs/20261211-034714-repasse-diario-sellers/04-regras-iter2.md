# Auditoria de regras — run 20261211-034714-repasse-diario-sellers — iteração 2

(Resposta do agente `regras-negocio` em modo AUDITAR, salva pelo líder. Auditoria só por leitura; execução vem dos relatórios 03-*-iter2.)

Veredito do auditor: ainda não aprovável por regras. BR-AUD-01 e BR-AUD-02 resolvidos; valores do brief intactos. 1 ALTA novo (BR-AUD-07), que não ocorre no lote.

## Achados
| ID | Sev | Status | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|--------|-----------|---------------|----------|-----------|-------------------|------|
| BR-AUD-01 | ALTA | RESOLVIDO | regra-publicacao | infra/repasse.tf:27-104 | — | View lê `mkt_repasse_pub.pub_repasse_pagafacil` por MAX(data_ref) (:76-77), sem relógio/retido/fct; autorizada só no mkt_repasse_pub (:88-96); PagaFácil só leitura (:107-111); pipeline escreve só no mkt_repasse_pub (:100-104). | — | eng-infra |
| BR-AUD-02 | ALTA | RESOLVIDO (escopo do ticket) | regra-negocio | sql_repasse/02_intermediate/03_int_repasse_publicado.sql:16-27; 04_int_repasse_estorno.sql:51-62; 05_int_repasse_venda.sql:33-59; 06_int_repasse_ajuste.sql; checks/chk_repasse_pago_imutavel.sql | — | Linha paga congelada; tardios → `estorno_apos_repasse` / `ajuste_apos_repasse`; check bloqueia divergência. Cenário: S01/12-15 = 25650, E-02 30000, L09 −50. | — | eng-dados |
| BR-AUD-03 | MÉDIA | ABERTO (humano) | gate-falhando | dags/vendas_diario.py:9 | orq.validate exit 1 pré-existente | "2 DAG(s), 1 erro(s)" | Aceitar exceção (BKL-09) | humano |
| BR-AUD-04 | MÉDIA | ABERTO (Q-4, REV-06) | regra-ambigua | pub_repasse_pagafacil.sql:46-49; infra/repasse.tf:77 | Dia sem publicação mostra a anterior | Sem mudança | Decisão de negócio | humano |
| BR-AUD-05 | MÉDIA | ABERTO (backlog) | dependencia-dado | dags/repasse_diario.py | Sem checagem de frescor das raw | Sem mudança | ExternalTaskSensor / check de frescor | eng-dados |
| BR-AUD-06 | BAIXA | ABERTO | processo | .squad/project.md | data.build literal → 4/24 | 03-dados-iter2 | Atualizar gate | humano (líder) |
| BR-AUD-07 | ALTA | NOVO | regra-negocio | sql_repasse/02_intermediate/04_int_repasse_estorno.sql:56 | Estorno já descontado num repasse pago que depois deixa de ser descontável (PERDIDA → GANHA) ou muda de valor não gera nada na quarentena: pago mantido (correto), mas o valor devido ao seller fica invisível ao Financeiro. | `WHEN ip.item_id IS NOT NULL THEN NULL` ignora estado atual; contraria BR-012 refinada e o motivo de BR-011. Não ocorre no lote. | Registrar `ajuste_apos_repasse` = publicado − devido hoje (positivo = seller a receber), mantendo descontado=1. Teste: E-03 PERDIDA → GANHA após 16/12 mantém S03/12-16 = −945 e gera +9000. | eng-dados |
| BR-AUD-08 | MÉDIA | NOVO | semantica-dado | quarentena_repasse.sql:37-43; 06_int_repasse_ajuste.sql:54-61 | (a) Sinal de `valor_centavos` varia por motivo (+30000 "seller deve" em estorno_apos_repasse vs. −50 na mesma situação em ajuste_apos_repasse); somar por seller engana. (b) `venda_apos_repasse` com estornos não desconta os estornos. | Código e cenário | Documentar semântica por motivo ou coluna de impacto com sinal único; descontar estornos descontáveis | eng-dados |
| BR-AUD-09 | MÉDIA | NOVO | regra-lacuna | 05_int_repasse_venda.sql:54-59; pub_repasse_pagafacil.sql:14-15 | Venda que só fica elegível depois que a data de repasse passou, em chave nunca publicada, entra na fct com data passada, nunca é publicada e não vai à quarentena (aprovação tardia, venda atrasada, liberação de retido BKL-04). | chk só cobre chaves publicadas. Não ocorre no lote. | Depende de Q-5: pagar na próxima publicação (data = D, como BR-015a) ou quarentena; ignorar datas anteriores à 1ª publicação em prod | humano (Q-5) → eng-dados |

## Premissas do eng-dados (registradas na BR-012)
| Premissa | Decisão |
|---|---|
| P1: `ajuste_apos_repasse` = impacto com sinal | ACEITA (ressalva BR-AUD-08) |
| P2: venda paga com bruto/comissão alterado, venda que saiu, venda nova em chave paga → ajuste | ACEITA (valor indicativo; acerto em BKL-05) |
| P3: estorno descontado continua descontado; reversão fora da quarentena | ACEITA EM PARTE → BR-AUD-07 |
| P4: retido nunca publicado não congela | ACEITA (liberação de data passada → BR-AUD-09/Q-5) |

## Status CA
CA-1..3, 5, 6, 9..11 ✔ (24/24 relatado; 8 linhas/88150; publicação 7/77890). CA-4 ✔ lote e cenário; ✘ reversão (BR-AUD-07). CA-7 ✔. CA-8 ✔ dev e BigQuery. CA-12 ✔ (inspeção versionada). CA-13 ✔. CA-14 ✔. CA-15 parcial (BR-AUD-03). CA-16..19 ✔.

## RELATÓRIO regras-negocio | run 20261211-034714-repasse-diario-sellers | iteração 2 (AUDITAR)
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: BR-AUD-01/02 resolvidos; brief intacto; P1, P2, P4 aceitas, P3 em parte. Novos: BR-AUD-07 (ALTA), BR-AUD-08 e BR-AUD-09 (MÉDIA).

ARQUIVOS: .squad/context/regras.md (BR-012 com P1–P4); .squad/context/contexto.md (registro e Q-5).

EXECUÇÃO: contagem do catálogo 34 = 32 ATIVA / 0 PENDENTE / 2 SUBSTITUÍDA; leitura dos arquivos citados.

NÃO VERIFICADO: nenhum gate ou cenário executado pelo auditor; BigQuery, plan e Airflow reais.

PENDÊNCIAS / RISCOS: ticket sugerido para BR-AUD-07 (cenário E-03 PERDIDA → GANHA); sem iteração 3, exige aceitação humana de risco com prazo. Decisões: BR-AUD-03, Q-4, Q-5, BR-AUD-06, avisos pré-deploy.
