# Contexto do projeto

> Mantido pelo agente `regras-negocio`.

## Fontes de dados
| Fonte | Sistema | Frequência | Volume aproximado | Dono |
|-------|---------|------------|-------------------|------|
| vendas.csv (raw_vendas) | Marketplace (CSV, UTC) | diária (a confirmar) | lote dev: 12 vendas | Operações de marketplace (Rui) |
| sellers.csv | Cadastro de sellers (histórico por `valido_desde`) | não informada | lote dev: 4 sellers, 6 registros | Operações de marketplace (Rui) |
| estornos.csv | Marketplace (devoluções e chargebacks, UTC) | não informada | lote dev: 3 estornos | Financeiro (Marta) |
| liquidacoes_AAAAMMDD.csv | Adquirente XPTO, depositado no bucket landing (SFTP/API) | diária, até 07:00 BRT | lote dev: 12 linhas (1 correção) | Adquirente; contato interno Financeiro (Marta) |

## Consumidores e SLAs
| Consumidor | O que usa | SLA de frescor | Contato |
|------------|-----------|----------------|---------|
| PagaFácil (externo) | vw_repasse_pagafacil (seller_id, data_repasse, valor, qtd_vendas), só não retidos | Publicado até 09:00 America/Sao_Paulo; lote fecha 09:30. Execução 07:30; espera o arquivo até 08:30; sem arquivo: alerta e nada é publicado | Rui (Operações) |
| Painel de sellers (BI) | fct_vendas_seller_diario (dia em UTC) | Não pode parar | Lia (BI) |
| Exportação mensal do Financeiro | fct_vendas_seller_diario via scripts/exportar_financeiro.py (layout contábil fixo) | Não pode parar | Marta (Financeiro) / Lia (BI) |
| On-call de dados | Alertas de falha/atraso do repasse | Imediato | dados-oncall@acme-mkt.example |

## Backlog registrado (fora do escopo desta entrega)
| ID | Item | Origem | Dono sugerido |
|----|------|--------|---------------|
| BKL-01 | Corrigir `dia` de fct_vendas_seller_diario de UTC para BRT (projeto próprio, com impacto no painel e na exportação) | Lia, ata 2026-12-02; reconfirmado em 2026-12-11 | BI (Lia) |
| BKL-02 | Conversão de moeda (USD -> BRL) para repasse e para fct_vendas_seller_diario, com a tesouraria; até lá USD fica em quarentena no repasse e misturado na fct (defeito conhecido) | BR-016, BR-029 | Tesouraria + Financeiro |
| BKL-03 | Rotação da senha do SFTP e do token da API da adquirente (ação humana) | BR-027 | Operações (Rui) |
| BKL-04 | Mecanismo de liberação, pelo Financeiro, de repasse retido de seller descredenciado | BR-025 | Financeiro (Marta) + Dados |
| BKL-05 | Tratamento de estorno ocorrido depois do repasse da venda original já pago (hoje vai para a quarentena `estorno_apos_repasse`) | BR-012 | Financeiro (Marta) |
| BKL-07 | fct_vendas_seller_diario não conta status aprovado em minúsculo/com espaço (ex.: venda 1002, S01, R$ 50,00 em 2026-11-10 UTC); corrigir junto com BKL-01 e BKL-02 numa mudança coordenada com BI e Financeiro, incluindo o tratamento de meses já exportados | BR-033 (substitui BR-028) | BI (Lia) + Financeiro (Marta) |
| BKL-08 | Confirmar com o Financeiro a política de repasse de venda parcelada (hoje é integral em D+30, antecipando parcelas ainda não liquidadas) antes que apareçam parcelamentos longos | BR-009 | Financeiro (Marta) |
| BKL-09 | `dags/vendas_diario.py:9` usa `datetime.now()` em `start_date` (já existia; faz `orq.validate` sair com exit 1). Corrigir numa mudança aprovada por Lia/BI, com `start_date` fixa e sem disparar backfill (`catchup=True` atual + start_date passada reexecutaria a exportação mensal) | auditoria do run 20261211-034714 | BI (Lia) + Dados |
| BKL-06 | Regra de compensação de saldo devedor (repasse negativo) em repasses futuros e o que a PagaFácil faz com valor negativo | BR-007 | Financeiro (Marta) + PagaFácil |
| RT-5 (BKL-10) | Reversão ou mudança de estorno já descontado em venda congelada vai para a quarentena `ajuste_apos_repasse` (estorno_id; valor = publicado − devido hoje, +9000 na E-03; detalhe `estorno_revertido_apos_repasse`), mantendo descontado=1. Documentar o sinal de `valor_centavos` por motivo (BR-AUD-08a) e descontar estornos no `venda_apos_repasse` (BR-AUD-08b). **Pronto quando:** `tests/cenarios/cenario_reversao_estorno.py` (publica 12-01 e 12-16, E-03 → GANHA, D=12-20) sai com exit 0, conferindo fct S03/12-16 = −945, E-03 na quarentena `ajuste_apos_repasse` com 9000 e partição 12-16 intacta; sai com exit ≠0 no código atual; 24/24, 8/8 e cenario_ajuste_tardio OK | BR-AUD-07, BR-AUD-08 (risco aceito 2026-12-11) | **dono e prazo a definir.** Sugestão pela ata: Marta (Financeiro) como dona de negócio, eng-dados na implementação; Carlos (Jurídico) informado, porque envolve cobrança indevida a seller |
| RT-6 (BKL-11) | Implementar a BR-035: redatar para D a venda que fica elegível depois da sua data de repasse, sem redatar datas anteriores a D0 (go-live). Até lá, ou como proteção extra, `sql_repasse/checks/chk_calculado_nao_publicado.sql`: fct com `retido=0 AND data_repasse < D` (e ≥ D0) sem publicação bloqueia. **Pronto quando:** `tests/cenarios/cenario_aprovacao_tardia.py` (L12 em 20261215, 1012 → APROVADA, D=2027-01-05) confere S01/2027-01-05 = 3420 publicado e nada em S01/2026-12-29 (ou, só com o check, `calcular` sai com exit 1 citando S01/2026-12-29); 24/24 | REV-09 / BR-AUD-09, BR-035 (risco aceito 2026-12-11) | **dono e prazo a definir.** Sugestão: Marta (Financeiro) + eng-dados |
| RT-7 / REV-10 (BKL-12) | Tabela `ctl_publicacao(data_ref, linhas, publicado_em)` gravada mesmo com 0 linhas; view por MAX(ctl_publicacao.data_ref) em SQLite e em infra/repasse.tf, para que uma publicação vazia não mostre um recorte antigo | REV-10 (MÉDIA, opcional) | **dono e prazo a definir.** Sugestão: Rui (Operações, contato com a PagaFácil) + eng-dados + eng-infra |
| REV-11 (anexo ao BKL-04) | A referência de congelamento pode congelar uma chave de seller retido entre a publicação e o pagamento; hoje não tem efeito. Revisar quando houver mecanismo de liberação | REV-11 (INFO) | junto com BKL-04 |

## Riscos aceitos
**RA-1 e RA-2: aceitos pelo usuário em 2026-12-11.** Opção (b): "não autorizo iteração extra. Encerrem com backlog, registrando os dois casos como risco com as consultas de detecção". **Dono e prazo: a definir.** O usuário não informou; sugestões na tabela de backlog (RT-5, RT-6).

**Controle compensatório:** as consultas abaixo, copiadas literalmente de 05-revisao-iter2.md, rodam diariamente depois de `calcular`. São somente leitura. Resultado não vazio → Financeiro.

**RA-1 (BR-AUD-07):** reversão ou mudança de estorno já descontado em repasse pago fica invisível. Correção: RT-5.
```sql
SELECT e.estorno_id, e.venda_id, e.seller_id, e.status_disputa, e.valor_centavos, ip.valor_centavos AS valor_publicado
FROM int_repasse_estorno e
LEFT JOIN int_repasse_item_publicado ip ON ip.tipo='estorno' AND ip.item_id=e.estorno_id
WHERE e.descontado=1
  AND (NOT (e.tipo='DEVOLUCAO' OR (e.tipo='CHARGEBACK' AND e.status_disputa='PERDIDA'))
       OR ip.valor_centavos IS NOT e.valor_centavos AND ip.item_id IS NOT NULL);
```

**RA-2 (REV-09):** venda elegível depois da sua data de repasse, numa chave nunca publicada, nunca é publicada nem vai para a quarentena. Correção: RT-6 (BR-035).
```sql
SELECT f.seller_id, f.data_repasse, f.valor_repasse_centavos
FROM fct_repasse_seller f
WHERE f.retido=0 AND f.data_repasse < (SELECT data_ref FROM param_repasse)
  AND NOT EXISTS (SELECT 1 FROM pub_repasse_pagafacil p WHERE p.seller_id=f.seller_id AND p.data_repasse=f.data_repasse);
```

**Nota de operação (não altera a consulta acima):** em produção, toda chave com data_repasse anterior à primeira publicação (D0, go-live) aparece nessa consulta, porque foi paga pela planilha e nunca publicada. O Financeiro deve desconsiderar linhas com `data_repasse < D0`. O ideal é incluir esse filtro quando RT-6 for implementado (BR-035).

**Lembrete:** o revisor condicionou o APROVADO a "aceitos (com dono e prazo)". Dono e prazo seguem em aberto e precisam ser preenchidos por um humano.

## Log de decisões e contexto recebido
- 2026-12-02 — Kickoff do repasse automático aos sellers (Marta/Financeiro, Carlos/Jurídico e DPO, Rui/Operações, Lia/BI). Hoje é planilha e pagamento manual; a partir de jan/2027 a PagaFácil executa os pagamentos. (fonte: ata-reuniao-repasse.md)
- 2026-12-02 — Definidos por Marta: comissão de 12%/8% sobre o bruto; fórmula; comissão não devolvida; negativo mantido; D+30 em BRT; só aprovadas; taxa por parcela da liquidação; linha corrigida prevalece. -> BR-002, BR-005..BR-008, BR-010, BR-013, BR-014
- 2026-12-02 — Conflitos registrados: chargeback (Marta x Carlos), dados bancários (Marta x Carlos), horário 06:00 x 07:00. Lacunas: USD, descredenciados, troca de plano. Restrições: fct_vendas_seller_diario não para e mantém UTC; CPF de cliente não sai do staging. Risco: credenciais no código.
- 2026-12-11 — Primeira ingestão pelo regras-negocio: 27 regras (16 ATIVAS, 11 PENDENTES). Correção: o relatório daquela ingestão dizia 15/12 por erro de contagem; o correto era 16/11.
- 2026-12-11 — Respostas do negócio às pendências:
  - BR-011: vale o Jurídico, e Marta concordou. ABERTA não desconta; PERDIDA desconta no repasse da venda original; GANHA não desconta.
  - BR-003: plano vigente na data da venda, sem retroatividade.
  - BR-004: arredondamento por venda, meio para cima, em centavos.
  - BR-015a: venda sem liquidação vai para a quarentena e entra quando a liquidação chegar.
  - BR-016: USD fica fora, em quarentena, sem cotação nenhuma; conversão será projeto com a tesouraria.
  - BR-019: para a PagaFácil, só seller_id, data_repasse, valor e qtd_vendas opcional. Nenhum documento, razão social ou dado bancário; a PagaFácil cadastra os dados bancários direto com o seller. Só leitura, só esse recorte, nunca mkt_dw (BR-017 complementada).
  - BR-020/BR-021: a PagaFácil fecha o lote às 09:30 e o repasse deve estar disponível às 09:00. Execução às 07:30 SP, espera o arquivo até 08:30; sem arquivo, alerta ao on-call e nada de publicação parcial. BR-020 foi SUBSTITUÍDA por BR-030; criada BR-031.
  - BR-025: descredenciado é calculado e marcado como retido, e não vai para a PagaFácil até o Financeiro liberar.
  - BR-027: credenciais lidas de variável de ambiente (Secret Manager em prod); rotação é ação humana de Operações.
  - BR-024: UTC da fct reconfirmado como fora de escopo (BKL-01).
- 2026-12-11 — Decisões delegadas ("decidam com base no dado"), registradas como PREMISSA e com a regra ATIVA:
  - BR-009: parcelada é repassada inteira em D+30 (1003 traz as duas parcelas no mesmo arquivo).
  - BR-012: estorno é descontado no repasse da venda original; se o repasse já foi pago, vai para a quarentena (todos os estornos do lote são anteriores ao D+30).
  - BR-015b: liquidação sem venda (L11 V-9999) vai para a quarentena.
  - BR-025: saldo devedor de descredenciado é tratado como o positivo, retido (S04 não tem estorno).
  - BR-028: fct passa a aceitar "aprovada " (1 linha afetada: S01 2026-11-10, +50,00). Revertida depois; ver a entrada seguinte de 2026-12-11.
  - BR-029: fct mantém USD como hoje (sem cotação permitida; layout fixo) e vai para BKL-02.
  - BR-032: quarentena única com motivos padronizados, incluindo `chargeback_em_disputa`.
  - BR-013: `venda_ref` normalizado removendo o prefixo `V-`.
- 2026-12-11 — Riscos apresentados ao negócio: (1) BR-009: seller recebe a parcela 2 antes de a adquirente liquidá-la (1003: repasse 2026-12-10, parcela 2 em 2026-12-12); (2) BR-028: se a exportação de nov/2026 já foi enviada, o reprocessamento diverge em R$ 50,00 para S01. Observação para o agente de segurança: scripts/exportar_financeiro.py monta SQL com f-string a partir da variável de ambiente MES (linha 18).
- 2026-12-11 — O negócio, **ciente dos dois riscos acima**, delegou de novo ao squad as decisões de BR-028 e BR-009 ("decidam vocês com base no dado, registrem como premissa e sigam"). Reavaliação:
  - BR-028 REVERTIDA, SUBSTITUÍDA por BR-033: a fct mantém o filtro de status atual, por coerência com BR-023, BR-024 e BR-029 (a fct não muda números neste projeto) e para não alterar um mês possivelmente já exportado ao sistema contábil. Defeito vai para BKL-07. Mitigação: avisar Lia e Marta antes do deploy da divergência conhecida entre repasse e exportação na venda 1002 (S01, R$ 50,00).
  - BR-009 MANTIDA: repasse integral em D+30, leitura literal da regra de Marta. A alternativa por parcela exigiria inventar data por parcela e rateio de comissão e estornos. Exposição no lote: 1 venda, R$ 100,00, 2 dias. Mitigação: `data_ultima_liquidacao` em int_repasse_venda com consulta de acompanhamento, BKL-08 e aviso a Marta antes do deploy.
- 2026-12-11 — Auditoria de regras do run 20261211-034714-repasse-diario-sellers (iteração 1). Premissas de implementação do eng-dados validadas e registradas:
  - D = dia do depósito do arquivo (BR-021).
  - Data de chegada = primeiro arquivo em que a linha apareceu (BR-015c).
  - Dado inválido ou desconhecido bloqueia o dia (nova BR-034).
  - Chargeback GANHA fora da quarentena (BR-011).
  - BR-012 refinada: nenhum repasse já publicado com data passada é alterado em silêncio; diferenças tardias vão para a quarentena (`estorno_apos_repasse` / novo motivo `ajuste_apos_repasse` em BR-032).
  - Conflito CA-10/escopo × CA-15 (orq.validate): prevalecem BR-023 e o escopo (não mexer em vendas_diario); o erro já existia e vai para BKL-09. A exceção precisa ser aceita pelo líder/humano.

- 2026-12-11 — Auditoria de regras da iteração 2 do run 20261211-034714:
  - BR-AUD-01 resolvido: a view lê `mkt_repasse_pub.pub_repasse_pagafacil` por MAX(data_ref).
  - BR-AUD-02 resolvido no escopo do ticket: o pago fica congelado; estorno e liquidação tardios vão para a quarentena.
  - Premissas P1, P2 e P4 do eng-dados aceitas. P3 aceita em parte: a reversão de estorno já descontado deve ir para a quarentena (BR-AUD-07).
  - Novos achados: BR-AUD-08 (semântica de sinal de `valor_centavos` por motivo) e BR-AUD-09 (venda com data_repasse já passada, nunca publicada, some da publicação).

- 2026-12-11 — Encerramento do run 20261211-034714 (respostas do usuário; decisões delegadas registradas como PREMISSA):
  - **BR-AUD-03 (PREMISSA, exceção de validação):** `orq.validate` passa a ser aceito com **exatamente 1 erro, em `dags/vendas_diario.py:9`** (`datetime.now()`, que já existia em HEAD). Qualquer erro a mais, ou em outro arquivo, é falha do gate. Justificativa no dado: a DAG tem `catchup=True` e a tarefa `exportar_financeiro` com `MES={{ ds[:7] }}`. Fixar `start_date` no passado dispararia um backfill e reexecutaria a exportação contábil, o que fere a BR-023. A correção fica no BKL-09; dono sugerido Lia/BI, prazo a definir.
  - **BR-AUD-07 e REV-09:** risco aceito pelo usuário, sem iteração extra, com controle compensatório (seção Riscos aceitos, RA-1 e RA-2). Itens RT-5, RT-6 e RT-7 no backlog. Dono e prazo a definir.
  - **Q-5 → BR-035 (PREMISSA):** a venda que fica elegível depois da sua data de repasse é redatada para D (paga na próxima publicação), por analogia à BR-015a e à BR-032, sem redatar datas anteriores ao go-live (D0). O código atual ainda **não** implementa isso (RT-6). Até lá o controle é a consulta RA-2.

## Perguntas abertas (não bloqueantes)
- Q-5: RESPONDIDA por premissa em 2026-12-11 (BR-035).
- Q-1: a janela de reprocessamento de cerca de 90 dias (lifecycle do bucket landing) é suficiente?
- Q-2 (BKL-06): o que a PagaFácil faz com repasse negativo na view?
- Q-3 (BR-034): dado inválido ou desconhecido deve bloquear o dia inteiro (hoje) ou isolar o item em quarentena com um motivo novo?
- Q-4 (BR-031): num dia sem publicação (arquivo ausente ou bloqueio), a view da PagaFácil continua mostrando a publicação anterior, que inclui linhas com data_repasse = hoje calculadas ontem. Pela BR-019 não há coluna de data de referência, então o parceiro não consegue perceber que os dados são de ontem. O certo é a view ficar vazia nesse dia, ou o parceiro deve ser avisado por outro canal?
