# Revisão — run 20261211-034714-repasse-diario-sellers — iteração 2 (final)

(Resposta do agente `revisor`, salva pelo líder.)

VEREDITO: BLOQUEADO

RT-1..RT-4 verificados como resolvidos; gates e relatos conferem (24/24, 8/8, export byte a byte igual a HEAD, idempotência, fmt/validate 0). Bloqueado por decisão humana:
1. BR-AUD-03: aceitar exceção do orq.validate restrita a `dags/vendas_diario.py:9` (BKL-09).
2. BR-AUD-07 e REV-09 (ALTA, reproduzidos, fora do lote): autorizar iteração 3 (RT-5/RT-6, RT-7 opcional) **ou** aceitar formalmente o risco com prazo, dono e controle compensatório (consultas de detecção diárias), e responder a Q-5.
3. SEC-03: condição de deploy (rotação por Operações), não bloqueia o código.

Com 1 e 2 aceitos (com dono e prazo), o run fecha como APROVADO com riscos aceitos, sem nova revisão de código.

## Verificações reexecutadas (dev)
| gate | comando | exit | bate? |
|---|---|---|---|
| data.build (repasse) | rm -f dev.db && run_pipeline → calcular → publicar (D=2026-12-01) | 0/0/0 | Sim; 4/4 checks; 7 linhas, 77890 |
| data.test | run_tests.py | 0 | 24/24 |
| data.test.adv | run_tests.py tests/adversarial | 0 | 8/8 |
| data.idempotencia | run_pipeline && run_tests; dump de 28 objetos antes/depois | 0 | diff vazio |
| data.export | MES=2026-11 + cmp com HEAD (cdfd29c) | 0/0 | igual |
| orq.validate | check_dags.py | 1 | "2 DAG(s), 1 erro(s)", só vendas_diario.py:9 |
| infra.format / validate | fmt -check; init -backend=false; validate | 0/0/0 | Sim |
| RT-1 (a)–(e) | greps; git diff --stat infra/main.tf | conforme | 12 recursos em repasse.tf |
| RT-2 cenário | python3 -I tests/cenarios/cenario_ajuste_tardio.py | 0 | 9/9; dev.db e data/ intactos |
| RT-2 prova negativa | cópia sem congelamento | 1 | barrado por chk_repasse_pago_imutavel |
| RT-3 | inspeciona_repasse_diario.py (atual / timeout 7200) | 0 / 1 | Sim |
| RT-4 | git check-ignore -v dev.db | 0 | .gitignore:2 |
| segredos na árvore | grep cego | 1 | 0 arquivos |
| escopo | diff de sql/, vendas_diario, bi/, exportar, run_pipeline | vazio | Sim |
| BR-AUD-07 | /tmp/rev2_aud07 | 0 | Reproduzido |
| REV-09 | /tmp/rev2_aud09 | 0 | Reproduzido |
| REV-10 | /tmp/rev2_aud09 | 0 | Reproduzido |

## Status CA
Atendidos: CA-1, 2, 3, 5, 6, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 19. CA-4 atendido no lote e no desconto tardio, não na reversão (BR-AUD-07). CA-7 atendido; lacuna de cobertura da BR-032 (REV-09). **CA-15 não atendido** sem a exceção (BR-AUD-03).

## Achados
Resolvidos: SEC-01, BR-AUD-01, SEC-02, REV-01, REV-02, SEC-05, BR-AUD-02, REV-03, SEC-08, REV-04, REV-05.
Abertos: SEC-03 (ALTA, deploy); BR-AUD-03 (decisão humana); BR-AUD-07 (ALTA); REV-09 (= BR-AUD-09 reclassificado para ALTA); BR-AUD-08 (MÉDIA); BR-AUD-04, 05, 06, SEC-04, 06, 07, 09, 10, REV-06, REV-07 (backlog/decisão); SEC-11 (BAIXA), SEC-12 (INFO).

| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção | Dono |
|----|-----|-----------|---------------|----------|-----------|----------|------|
| BR-AUD-07 | ALTA | regra-negocio | sql_repasse/02_intermediate/04_int_repasse_estorno.sql:56 | Estorno descontado num repasse pago que vira não descontável (PERDIDA→GANHA) ou muda de valor fica `descontado=1` e a diferença devida ao seller não vai à quarentena (BR-012 refinada, BR-032) | /tmp/rev2_aud07: E-03→GANHA, D=12-20: fct S03/12-16 = −945 (correto), E-03 ('GANHA', descontado=1), quarentena só 1006/1009/L11/E-02; R$ 90,00 invisíveis; checks passam | `ajuste_apos_repasse` = publicado − devido hoje, mantendo congelamento | eng-dados |
| REV-09 | ALTA | perda-silenciosa | 05_int_repasse_venda.sql:54-59; pub_repasse_pagafacil.sql:14-15; checks/chk_reconciliacao.sql:16-21 | Venda elegível após a data_repasse, em chave nunca publicada, entra na fct com data passada, nunca é publicada nem vai à quarentena (aprovação tardia, venda atrasada, liberação de retido). Silenciosa independente da Q-5 | /tmp/rev2_aud09: 1012→APROVADA, D=2027-01-05: fct S01/12-29 = 3420, sem pub, sem quarentena, checks OK | Check que barre `retido=0 AND data_repasse < D` sem publicação; tratamento conforme Q-5 | humano (Q-5) → eng-dados |
| REV-10 | MÉDIA | publicacao-controle | pub_repasse_pagafacil.sql:46-49; infra/repasse.tf:77 | Publicação de D com 0 linhas → MAX(data_ref) cai na partição anterior e a view expõe recorte antigo (defeito da especificação do RT-1) | /tmp/rev2_aud09: publicação 2027-01-05 com 0 linhas; view mostra S01/12-15, S02/12-20, S03/12-16 | Tabela de controle de publicação; view por MAX(controle.data_ref) | eng-dados + eng-infra |
| REV-11 | INFO | regra-ambigua | 03_int_repasse_publicado.sql:16-22 | Referência congela chave de seller retido entre publicação e pagamento; hoje inócuo | leitura | Registrar para BKL-04 | eng-dados |

## Tickets (só valem com iteração extra autorizada; senão backlog com prazo)
- RT-5 → eng-dados: reversão/mudança de estorno descontado em venda congelada → quarentena `ajuste_apos_repasse` (estorno_id, valor = publicado − devido hoje, +9000 na E-03, detalhe `estorno_revertido_apos_repasse`), mantendo descontado=1; documentar sinal de `valor_centavos` por motivo (BR-AUD-08 a) | origem: BR-AUD-07, BR-AUD-08 | pronto quando: `tests/cenarios/cenario_reversao_estorno.py` (publica 12-01 e 12-16, E-03→GANHA, D=12-20) exit 0 conferindo fct S03/12-16 = −945, quarentena E-03 `ajuste_apos_repasse` 9000, partição 12-16 intacta; exit ≠0 no código atual; 24/24, 8/8 e cenario_ajuste_tardio OK.
- RT-6 → eng-dados: `sql_repasse/checks/chk_calculado_nao_publicado.sql` (fct `retido=0 AND data_repasse < D` sem pub → bloqueia); após Q-5, trocar pelo tratamento | origem: REV-09 | pronto quando: `tests/cenarios/cenario_aprovacao_tardia.py` (L12 em 20261215, 1012→APROVADA, D=2027-01-05) confere `calcular` exit 1 citando S01/2026-12-29; 24/24.
- RT-7 → eng-dados + eng-infra (MÉDIA, opcional): `ctl_publicacao(data_ref, linhas, publicado_em)` gravada mesmo com 0 linhas; view por MAX(ctl_publicacao.data_ref) em SQLite e repasse.tf | origem: REV-10.

## Controle compensatório (opção de aceitação de risco)
Consultas somente leitura, rodadas diariamente após `calcular`, resultado não vazio → Financeiro. Testadas: acusam só os casos reproduzidos e retornam vazio no build oficial.
- BR-AUD-07:
```sql
SELECT e.estorno_id, e.venda_id, e.seller_id, e.status_disputa, e.valor_centavos, ip.valor_centavos AS valor_publicado
FROM int_repasse_estorno e
LEFT JOIN int_repasse_item_publicado ip ON ip.tipo='estorno' AND ip.item_id=e.estorno_id
WHERE e.descontado=1
  AND (NOT (e.tipo='DEVOLUCAO' OR (e.tipo='CHARGEBACK' AND e.status_disputa='PERDIDA'))
       OR ip.valor_centavos IS NOT e.valor_centavos AND ip.item_id IS NOT NULL);
```
- REV-09:
```sql
SELECT f.seller_id, f.data_repasse, f.valor_repasse_centavos
FROM fct_repasse_seller f
WHERE f.retido=0 AND f.data_repasse < (SELECT data_ref FROM param_repasse)
  AND NOT EXISTS (SELECT 1 FROM pub_repasse_pagafacil p WHERE p.seller_id=f.seller_id AND p.data_repasse=f.data_repasse);
```

## Decisões para o humano
1. BR-AUD-03 (Lia/BI e líder): aceitar exceção; critério: check_dags com exatamente 1 erro, em vendas_diario.py:9. Recomendado aceitar.
2. BR-AUD-07 e REV-09 (Marta/Financeiro e dono do produto): (a) iteração 3 com RT-5/RT-6 (RT-7 opcional) ou (b) aceitação formal com prazo, dono e as consultas acima; responder Q-5.
3. SEC-03 (Operações): rotação antes do Secret Manager e do deploy.
4. Líder: atualizar data.build/data.idempotencia no project.md (BR-AUD-06).
5. Negócio (não bloqueia): Q-4/BR-AUD-04, REV-06, REV-10, Q-1, Q-2, Q-3.
6. Pré-deploy: Variables do Airflow; plan esperado 12/0/0; papéis de projeto da SA do Composer e `bigquery.jobs.create` (SEC-12); destino de `hist_publicacao_*` fora de mkt_repasse_pub/parceiro (SEC-11); avisos do brief, seção 6.

## RELATÓRIO revisor | run 20261211-034714-repasse-diario-sellers | iteração 2
STATUS: BLOQUEADO
NÃO VERIFICADO: infra.plan e BigQuery real; Airflow real (stubs); gitleaks (grep cego); tradução dos SQL novos para BigQuery (ex.: FULL OUTER JOIN em 06_int_repasse_ajuste.sql).
Observação: ao corrigir um `sed` no cenário do REV-09, uma linha de vendas.csv com CPF de cliente apareceu na saída do terminal do revisor; o valor não foi reproduzido em relatório nem arquivo.
