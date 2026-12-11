# Regras de negócio

> Mantido **exclusivamente** pelo agente `regras-negocio`. Para adicionar, use `/regras <texto ou arquivo>`.
> Status: ATIVA | PENDENTE (há pergunta aberta) | SUBSTITUÍDA por BR-x.

> Nota sobre as verificações: o modelo de repasse ainda não existe. As consultas usam nomes **indicativos**:
> `int_repasse_venda` (uma linha por venda calculada), `fct_repasse_seller` (seller x data_repasse, com flag `retido`),
> `vw_repasse_pagafacil` (recorte publicado ao parceiro), `quarentena_repasse` (itens fora do repasse, com `motivo`),
> `stg_liquidacoes` (liquidação deduplicada, `venda_id` normalizado). Dinheiro em centavos inteiros (convenção de `.squad/project.md`).
> O eng-dados pode renomear; a assertiva deve ser mantida.

> Casos de teste derivados do dado de dev (lote de 2026-12-01), coerentes com todas as regras abaixo:
>
> | venda | seller/plano aplicado | bruto | comissão | taxa | estorno | repasse | data_repasse | observação |
> |------|------------------------|-------|----------|------|---------|---------|--------------|------------|
> | 1001 | S01 BASICO | 10000 | 1200 | 250 | 2000 (DEVOLUCAO) | 6550 | 2026-12-03 | |
> | 1002 | S01 BASICO | 5000 | 600 | 125 | 0 | 4275 | 2026-12-09 | status "aprovada "; dia BRT 2026-11-09 |
> | 1003 | S02 BASICO | 20000 | 2400 | 400 (2 parcelas) | 0 | 17200 | 2026-12-10 | parcelada; plano antes da troca |
> | 1004 | S02 PRO | 20000 | 1600 | 400 (linha corrigida) | 0 | 18000 | 2026-12-20 | plano depois da troca |
> | 1005 | S03 PRO | 8000 | 640 | 200 | 0 | 7160 | 2026-12-12 | |
> | 1007 | S04 BASICO | 12000 | 1440 | 300 | 0 | 10260 | 2026-12-05 | retido (descredenciado) |
> | 1010 | S01 BASICO | 30000 | 3600 | 750 | 0 (chargeback ABERTA) | 25650 | 2026-12-15 | |
> | 1011 | S03 PRO | 9000 | 720 | 225 | 9000 (chargeback PERDIDA) | -945 | 2026-12-16 | repasse negativo |
> | 1006 | S03 | - | - | - | - | quarentena | - | moeda USD |
> | 1009 | S02 | - | - | - | - | quarentena | - | sem liquidação |
> | V-9999 | - | - | - | - | - | quarentena | - | liquidação sem venda |
> | 1008, 1012 | - | - | - | - | - | fora | - | CANCELADA / PENDENTE |

---

## Domínio: repasse (cálculo)

### BR-001 — Publicação diária do repasse por seller e data de pagamento
- Status: ATIVA
- Domínio: repasse
- Regra: Todo dia é publicado, para cada seller, o valor que ele tem a receber e a data em que o repasse será pago. Grão: (seller_id, data_repasse).
- Por quê: A partir de jan/2027 os pagamentos são executados pela PagaFácil; hoje é planilha manual do Financeiro.
- Fonte: Ata de kickoff do repasse, 2026-12-02 (Contexto; Próximos passos)
- Verificação: `SELECT seller_id, data_repasse, COUNT(*) FROM fct_repasse_seller GROUP BY 1,2 HAVING COUNT(*) > 1` -- 0 linhas; `SELECT * FROM fct_repasse_seller WHERE seller_id IS NULL OR data_repasse IS NULL OR valor_repasse_centavos IS NULL` -- 0 linhas
- Aplica-se a: fct_repasse_seller, DAG diária em dags/

### BR-002 — Comissão do marketplace por plano
- Status: ATIVA
- Domínio: repasse
- Regra: Comissão = 12% do valor bruto da venda no plano BASICO; 8% no plano PRO. Plano: BR-003. Arredondamento: BR-004.
- Por quê: Política comercial do marketplace por plano.
- Fonte: Marta (Financeiro), ata 2026-12-02, item 1
- Verificação: `SELECT * FROM int_repasse_venda WHERE comissao_centavos <> CAST(valor_bruto_centavos * CASE plano_aplicado WHEN 'BASICO' THEN 12 WHEN 'PRO' THEN 8 END + 50 AS INTEGER) / 100 OR plano_aplicado NOT IN ('BASICO','PRO') OR plano_aplicado IS NULL` -- 0 linhas
- Aplica-se a: stg_sellers (`plano`), int_repasse_venda

### BR-003 — Vale o plano vigente na data da venda
- Status: ATIVA (resolvida em 2026-12-11; era PENDENTE)
- Domínio: repasse
- Regra: A comissão de cada venda usa o plano do seller vigente na data da venda (dia em horário de Brasília): o registro de sellers com maior `valido_desde` <= data da venda. A troca de plano não é retroativa.
- Por quê: Sellers mudaram de plano em nov/2026 (ex.: S02 BASICO -> PRO em 2026-11-15).
- Fonte: Marta (Financeiro), ata 2026-12-02, item 1; resposta do negócio em 2026-12-11
- Verificação: `SELECT v.* FROM int_repasse_venda v WHERE v.plano_aplicado IS NOT (SELECT s.plano FROM stg_sellers s WHERE s.seller_id=v.seller_id AND s.valido_desde <= v.data_venda_brt ORDER BY s.valido_desde DESC LIMIT 1)` -- 0 linhas. Casos: 1003 (2026-11-10) = BASICO; 1004 (2026-11-20) = PRO.
- Aplica-se a: stg_sellers (`plano`, `valido_desde`), int_repasse_venda

### BR-004 — Arredondamento da comissão
- Status: ATIVA (resolvida em 2026-12-11; era PENDENTE)
- Domínio: repasse
- Regra: A comissão é arredondada por venda, para o centavo, meio para cima (0,5 centavo vira 1 centavo). Não se arredonda pelo total do dia.
- Por quê: Dinheiro é publicado em centavos; pipeline e Financeiro precisam bater.
- Fonte: resposta do negócio em 2026-12-11 ("neste lote os valores já fecham em centavos")
- Verificação: a mesma de BR-002, com fórmula inteira `(bruto_centavos * pct + 50) / 100` (meio para cima para valores positivos, sem float). Nota: 12% e 8% de um valor inteiro em centavos nunca deixam resto de exatamente 0,5 centavo (os restos são múltiplos de 0,04), então o teste sintético cobre os dois lados do meio: bruto 4 centavos no BASICO = 0,48 dá 0; bruto 19 centavos no PRO = 1,52 dá 2. Teste negativo: uma implementação que trunca deve falhar no segundo caso.
- Aplica-se a: int_repasse_venda

### BR-005 — Fórmula do repasse
- Status: ATIVA
- Domínio: repasse
- Regra: Repasse = valor bruto − comissão − taxa da adquirente − estornos descontáveis. Estornos entram pelo valor absoluto (no dado vêm negativos). Quais estornos são descontáveis: BR-011; em qual repasse: BR-012.
- Por quê: Definição do Financeiro do valor devido ao seller.
- Fonte: Marta (Financeiro), ata 2026-12-02, item 2
- Verificação: `SELECT * FROM int_repasse_venda WHERE repasse_centavos <> valor_bruto_centavos - comissao_centavos - taxa_adquirente_centavos - estornos_centavos` -- 0 linhas; `SELECT f.* FROM fct_repasse_seller f JOIN (SELECT seller_id, data_repasse, SUM(repasse_centavos) s FROM int_repasse_venda GROUP BY 1,2) i USING (seller_id, data_repasse) WHERE f.valor_repasse_centavos <> i.s` -- 0 linhas
- Aplica-se a: int_repasse_venda, fct_repasse_seller

### BR-006 — Comissão não é devolvida em estorno
- Status: ATIVA
- Domínio: repasse
- Regra: A comissão é sempre calculada sobre o valor bruto original da venda; estornos (devolução ou chargeback) não reduzem a comissão.
- Por quê: Política do Financeiro.
- Fonte: Marta (Financeiro), ata 2026-12-02, item 2
- Verificação: BR-002 aplicada também às vendas com estorno; caso 1011: comissão 720 apesar do chargeback de 9000; caso 1001: comissão 1200 apesar da devolução de 2000.
- Aplica-se a: int_repasse_venda, stg_estornos

### BR-007 — Repasse negativo não é zerado
- Status: ATIVA
- Domínio: repasse
- Regra: Se o repasse de um seller em uma data ficar negativo, publica-se o valor negativo (saldo devedor). Proibido aplicar piso zero ou descartar a linha. Não há regra de compensação do negativo em repasses futuros (ver pergunta aberta em contexto.md); até haver resposta, cada (seller, data_repasse) é publicado com seu próprio saldo, sem transporte para outras datas.
- Por quê: Saldo devedor do seller precisa ficar visível.
- Fonte: Marta (Financeiro), ata 2026-12-02, item 2
- Verificação: caso 1011: S03 em 2026-12-16 = -945 em fct_repasse_seller e em vw_repasse_pagafacil; `SELECT * FROM fct_repasse_seller f JOIN (SELECT seller_id, data_repasse, SUM(repasse_centavos) s FROM int_repasse_venda GROUP BY 1,2) i USING (seller_id, data_repasse) WHERE i.s < 0 AND f.valor_repasse_centavos <> i.s` -- 0 linhas
- Aplica-se a: fct_repasse_seller, vw_repasse_pagafacil

### BR-008 — Data do repasse: D+30 corridos em horário de Brasília
- Status: ATIVA
- Domínio: repasse
- Regra: data_repasse = dia da venda em America/Sao_Paulo + 30 dias corridos, sem ajuste para fim de semana/feriado. O dia da venda vem de `criado_em_utc` convertido para BRT, nunca a data UTC. Exceções: venda cuja liquidação chega depois de D+30 (BR-015) e venda que fica elegível depois da sua data D+30 (BR-035).
- Por quê: Prazo acordado; o dia de negócio é o de Brasília.
- Fonte: Marta (Financeiro), ata 2026-12-02, item 3
- Verificação (Brasil sem horário de verão desde 2019, offset fixo −3h): `SELECT * FROM int_repasse_venda v JOIN stg_vendas s USING (venda_id) WHERE v.data_repasse <> MAX(date(s.criado_em_utc, '-3 hours', '+30 days'), v.data_chegada_liquidacao)` -- 0 linhas. Caso: venda 1002 (2026-11-10T01:30Z) -> 2026-12-09.
- Aplica-se a: int_repasse_venda, fct_repasse_seller

### BR-009 — Venda parcelada é repassada integralmente em D+30
- Status: ATIVA (resolvida em 2026-12-11 por PREMISSA; era PENDENTE)
- Domínio: repasse
- Regra: PREMISSA. Venda parcelada é repassada integralmente em uma única data, D+30 da venda (BR-008), com a taxa da adquirente somando todas as parcelas presentes na liquidação (BR-013). Não se repassa por parcela.
- Por quê / justificativa no dado: em liquidacoes_20261201.csv, a venda parcelada 1003 (2 parcelas, L03 liquidando em 12/11/2026 e L04 em 12/12/2026) chega com as duas parcelas e as duas taxas no mesmo arquivo. Então o valor total da venda já é conhecido no D+30. A regra dita por Marta ("o repasse sai 30 dias corridos depois da venda") não tem exceção para parcelamento, e repassar por parcela exigiria inventar uma regra de data por parcela.
- Risco registrado: o seller recebe a parcela 2 antes de a adquirente liquidá-la (1003: repasse em 2026-12-10, parcela 2 liquida em 2026-12-12). É risco de caixa do marketplace.
- Reavaliação em 2026-12-11 (decisão mantida): no lote, a exposição é 1 venda, R$ 100,00 por 2 dias. A alternativa, repassar por parcela em max(D+30, data de liquidação da parcela), exigiria inventar três regras que ninguém deu: data por parcela, rateio da comissão (BR-004 manda arredondar por venda) e rateio de estornos entre parcelas. Também contrariaria o enunciado de Marta sem exceção. Manter D+30 integral é a leitura literal das regras ditas; a exposição pode crescer em parcelamentos longos, e isso é tratado pela mitigação.
- Mitigação: (a) `int_repasse_venda` expõe `data_ultima_liquidacao` (maior `data_liquidacao` das parcelas da venda) para monitorar a antecipação; consulta de acompanhamento (informativa, não é gate): `SELECT venda_id, data_repasse, data_ultima_liquidacao FROM int_repasse_venda WHERE data_ultima_liquidacao > data_repasse` (no lote: só 1003); (b) BKL-08: confirmar com o Financeiro a política para parcelados antes que apareçam parcelamentos longos; (c) avisar Marta antes do deploy.
- Fonte: resposta do negócio em 2026-12-11 ("decidam vocês com base no dado"); reavaliação delegada de novo em 2026-12-11, ciente do risco.
- Verificação: `SELECT venda_id, COUNT(DISTINCT data_repasse) FROM int_repasse_venda GROUP BY 1 HAVING COUNT(*) > 1 OR COUNT(DISTINCT data_repasse) > 1` -- 0 linhas; caso 1003: uma linha, taxa 400, data_repasse 2026-12-10.
- Aplica-se a: int_repasse_venda, stg_liquidacoes

### BR-010 — Só vendas aprovadas entram no repasse (status sem diferenciar maiúsculas)
- Status: ATIVA
- Domínio: repasse
- Regra: Entram somente vendas com `UPPER(TRIM(status)) = 'APROVADA'`. CANCELADA, PENDENTE e demais ficam fora (não vão para a quarentena; simplesmente não são repasse).
- Por quê: Só venda aprovada gera valor ao seller; o sistema às vezes envia o status em minúsculo.
- Fonte: Marta (Financeiro), ata 2026-12-02, item 4. PREMISSA: o TRIM não foi dito; justificativa no dado: venda 1002 chega como "aprovada " (com espaço).
- Verificação: `SELECT v.* FROM int_repasse_venda v JOIN stg_vendas s USING (venda_id) WHERE UPPER(TRIM(s.status)) <> 'APROVADA'` -- 0 linhas; `SELECT s.venda_id FROM stg_vendas s WHERE UPPER(TRIM(s.status))='APROVADA' AND s.venda_id NOT IN (SELECT venda_id FROM int_repasse_venda) AND s.venda_id NOT IN (SELECT venda_id FROM quarentena_repasse WHERE venda_id IS NOT NULL)` -- 0 linhas
- Aplica-se a: stg_vendas (`status`), int_repasse_venda, quarentena_repasse

### BR-011 — Chargeback: só é descontado quando a disputa é perdida
- Status: ATIVA (resolvida em 2026-12-11; era PENDENTE por conflito)
- Domínio: repasse
- Regra: Chargeback (`tipo='CHARGEBACK'`) por `status_disputa`:
  - ABERTA: não é descontado; fica fora do repasse até a disputa terminar.
  - PERDIDA: é descontado no repasse da venda original.
  - GANHA: não é descontado.
  Devolução (`tipo='DEVOLUCAO'`) é sempre descontada (BR-005), no repasse da venda original (BR-012).
- Por quê: Risco jurídico (processo anterior). Prevaleceu a posição do Jurídico, e Marta concordou depois da reunião.
- Fonte: Carlos (Jurídico/DPO) e Marta (Financeiro); resposta do negócio em 2026-12-11
- Verificação: `SELECT * FROM int_repasse_estorno WHERE tipo='CHARGEBACK' AND UPPER(TRIM(status_disputa)) <> 'PERDIDA' AND descontado = 1` -- 0 linhas; `SELECT * FROM int_repasse_estorno WHERE (tipo='DEVOLUCAO' OR (tipo='CHARGEBACK' AND UPPER(TRIM(status_disputa))='PERDIDA')) AND descontado = 0 AND motivo_nao_desconto IS NULL` -- 0 linhas. Casos: E-02 (1010, ABERTA) não descontado; E-03 (1011, PERDIDA) descontado 9000.
- Observação: chargeback com `status_disputa` fora de {ABERTA, PERDIDA, GANHA} (ex.: vazio) não é descontado e vai para a quarentena com motivo (BR-032). PREMISSA: o dado só tem ABERTA e PERDIDA; tratar valor desconhecido como ABERTA segue a regra jurídica de não cobrar sem disputa encerrada.
- PREMISSA validada em 2026-12-11 (auditoria): chargeback GANHA **não** vai para a quarentena. É um desfecho final em que nada é devido, e não um item "deixado de fora" (BR-032). Fica registrado em `int_repasse_estorno` com `motivo_nao_desconto='chargeback_ganho'`.
- Aplica-se a: stg_estornos (`tipo`, `status_disputa`), int_repasse_venda, quarentena_repasse

### BR-012 — Estorno é descontado no repasse da venda original
- Status: ATIVA (resolvida em 2026-12-11 por PREMISSA; era PENDENTE)
- Domínio: repasse
- Regra: PREMISSA. Todo estorno descontável (BR-011) é abatido do repasse da venda original (mesma data_repasse da venda). Se o estorno ocorrer (dia BRT de `ocorrido_em_utc`) depois da data_repasse da venda original, ou seja, com o repasse já pago, ele **não** altera o repasse já publicado: vai para a quarentena com motivo `estorno_apos_repasse` para tratamento pelo Financeiro.
- Por quê / justificativa no dado: (1) para chargeback PERDIDA o negócio definiu "repasse da venda original", e aplicar a mesma regra à devolução mantém um critério único; (2) em estornos.csv todos os estornos ocorrem antes do D+30 da venda (E-01: 2026-11-08 contra o repasse de 1001 em 2026-12-03; E-03: 2026-11-25 contra 2026-12-16; E-02: 2026-11-20 contra 2026-12-15), então o caso de repasse já pago não ocorre no lote; (3) refazer um repasse cuja data já passou mudaria um valor que a PagaFácil já pagou.
- Fonte: resposta do negócio em 2026-12-11 ("decidam vocês com base no dado")
- Verificação: `SELECT e.* FROM int_repasse_estorno e JOIN int_repasse_venda v USING (venda_id) WHERE e.descontado = 1 AND e.data_repasse_desconto <> v.data_repasse` -- 0 linhas; `SELECT e.* FROM int_repasse_estorno e JOIN int_repasse_venda v USING (venda_id) WHERE date(e.ocorrido_em_utc,'-3 hours') > v.data_repasse AND e.descontado = 1` -- 0 linhas
- Refinamento da PREMISSA (2026-12-11, auditoria do run 20261211-034714): "repasse já pago" quer dizer que a data_repasse já passou na data em que o desconto **se tornou conhecido** pelo pipeline, e não só na data de `ocorrido_em_utc`. O caso típico é o chargeback que estava ABERTA (ocorrido antes da data_repasse) e é PERDIDA depois que o repasse da venda já foi pago. O mesmo vale para devolução que chega atrasada ao extrato. Nenhum repasse com data_repasse < D pode ter o valor alterado depois da publicação em que saiu (partição `data_ref = data_repasse`). A diferença vai para a quarentena: `estorno_apos_repasse` para estorno; para correção de liquidação ou parcela que chega depois da data_repasse, motivo `ajuste_apos_repasse` (BR-032).
  - Justificativa: o motivo original da premissa ("refazer um repasse cuja data já passou mudaria um valor que a PagaFácil já pagou") vale para qualquer mudança tardia. Sem isso, o desconto do E-02 (1010, R$ 300,00), se a disputa for perdida depois de 2026-12-15, seria aplicado em silêncio a um repasse já pago e não apareceria nem na publicação nem na quarentena.
  - Verificação adicional: para todo (seller_id, data_repasse) com data_repasse < D publicado em `pub_repasse_pagafacil` com `data_ref = data_repasse`, o valor em `fct_repasse_seller` é igual ao publicado, ou a diferença está na quarentena com `estorno_apos_repasse`/`ajuste_apos_repasse`.
- Premissas de implementação avaliadas em 2026-12-11 (auditoria iteração 2):
  - (P1, ACEITA) `ajuste_apos_repasse.valor_centavos` = impacto no repasse com sinal (recalculado − publicado); negativo = o seller recebeu a mais. Ex.: L09 com taxa 7,50 → 8,00 dá −50. Ressalva (BR-AUD-08): `estorno_apos_repasse` usa valor absoluto positivo para o mesmo sentido (o seller deve). A semântica de `valor_centavos` é por motivo e precisa estar documentada para o Financeiro (BR-032).
  - (P2, ACEITA) também viram `ajuste_apos_repasse`: venda já paga cujo bruto/comissão mudou (`venda_alterada_apos_repasse`), venda que saiu do cálculo (`venda_fora_do_calculo_apos_repasse`) e venda nova numa chave já paga (`venda_apos_repasse`). São casos de "qualquer diferença" deste refinamento. O valor é um indicativo para o Financeiro, não um valor de acerto: quem arca com taxa e estornos de uma venda cancelada depois de paga não foi definido (BKL-05).
  - (P3, ACEITA EM PARTE) estorno já descontado num repasse pago **continua descontado** no valor congelado (o pago não muda). **Não aceita** a parte "a reversão não vai à quarentena": se depois o estorno deixa de ser descontável (ex.: PERDIDA → GANHA) ou muda de valor, a diferença é uma diferença em repasse pago e vai para a quarentena, como `ajuste_apos_repasse` com sinal positivo (o seller tem a receber). Vale também o motivo de BR-011 e do Jurídico: não deixar cobrança indevida invisível. Achado BR-AUD-07.
  - (P4, ACEITA) repasse retido (BR-025) nunca é publicado, então não congela e pode mudar até a liberação (BKL-04).
- Conformidade (2026-12-11, encerramento do run 20261211-034714): **parcial**. A reversão ou mudança de estorno já descontado em repasse pago (BR-AUD-07) não chega à quarentena. Isso é **RISCO ACEITO pelo usuário em 2026-12-11**, sem iteração extra. O controle compensatório é a consulta diária "BR-AUD-07" em contexto.md (seção Riscos aceitos), e a correção fica no backlog RT-5.

### BR-013 — Taxa da adquirente vem do arquivo de liquidação, somando as parcelas
- Status: ATIVA
- Domínio: repasse
- Regra: A taxa da adquirente de uma venda é a soma de `taxa_parcela` de todas as parcelas dessa venda na liquidação (após BR-014). Não se estima taxa. O `venda_ref` da liquidação casa com `venda_id` após remover o prefixo `V-` (PREMISSA; justificativa no dado: há linhas com prefixo, como `V-1001`, e sem prefixo, como `1002` e `1011`, e todas as demais casam com vendas existentes após a remoção). Valores do arquivo usam vírgula decimal e são convertidos para centavos sem passar por float.
- Por quê: A taxa real é a informada pela adquirente; venda parcelada tem uma taxa por parcela.
- Fonte: Marta (Financeiro), ata 2026-12-02, item 6
- Verificação: `SELECT v.* FROM int_repasse_venda v JOIN (SELECT venda_id, SUM(taxa_parcela_centavos) t FROM stg_liquidacoes GROUP BY venda_id) l USING (venda_id) WHERE v.taxa_adquirente_centavos <> l.t` -- 0 linhas; casos: 1002 = 125; 1011 = 225 (sem prefixo).
- Aplica-se a: data/adquirente/liquidacoes_*.csv, stg_liquidacoes, int_repasse_venda

### BR-014 — Linha de liquidação corrigida substitui a original
- Status: ATIVA
- Domínio: repasse
- Regra: Quando a adquirente reenvia uma linha corrigida no mesmo arquivo, vale somente a versão corrigida (nunca somar as duas). PREMISSA (do dado): a linha é identificada por `liquidacao_id` e a versão vigente é a de maior `seq_arquivo`.
- Por quê: Evitar taxa em dobro.
- Fonte: Marta (Financeiro), ata 2026-12-02, item 6; justificativa no dado: L05 aparece com seq 1 (taxa 5,00) e seq 2 (taxa 4,00).
- Verificação: `SELECT liquidacao_id, COUNT(*) FROM stg_liquidacoes GROUP BY 1 HAVING COUNT(*) > 1` -- 0 linhas; caso: taxa da venda 1004 = 400.
- Aplica-se a: stg_liquidacoes

### BR-015 — Venda sem liquidação fica em quarentena; liquidação sem venda também
- Status: ATIVA (resolvida em 2026-12-11; parte por PREMISSA; era PENDENTE)
- Domínio: repasse
- Regra:
  - (a) Venda aprovada sem liquidação não entra no repasse (sem taxa não há valor). Fica na quarentena com motivo `sem_liquidacao` e entra no repasse no dia em que a liquidação chegar. PREMISSA sobre a data: se a liquidação chegar até o D+30, data_repasse = D+30 (BR-008); se chegar depois, data_repasse = data de chegada do arquivo (data do nome `liquidacoes_AAAAMMDD`), leitura literal de "entra no dia em que a liquidação chegar".
  - (b) PREMISSA: linha de liquidação cujo `venda_ref` normalizado não casa com nenhuma venda não entra em cálculo nenhum e vai para a quarentena com motivo `liquidacao_sem_venda` (sem seller_id).
  - (c) PREMISSA validada em 2026-12-11 (auditoria): a "data de chegada" de uma linha de liquidação é a do **primeiro** arquivo em que o `liquidacao_id` apareceu. Uma correção posterior (BR-014) muda valor e taxa, mas não move a data. Para a venda, vale a primeira chegada entre as parcelas. Assim a data_repasse não muda a cada reenvio. Se a correção chegar depois da data_repasse, aplica-se BR-012 (`ajuste_apos_repasse`).
- Por quê / justificativa no dado: (a) foi decidido pelo negócio; caso da venda 1009 (S02, aprovada em 2026-11-28, sem linha no arquivo). (b) L11 `V-9999` (55,00, taxa 1,00) não corresponde a nenhuma venda em vendas.csv. É 1 linha em 11 e não tem seller identificável, então atribuí-la a alguém seria inventar. Ela também pode ser venda que ainda não chegou ao extrato do marketplace, por isso fica visível na quarentena em vez de ser descartada em silêncio.
- Fonte: resposta do negócio em 2026-12-11
- Verificação: `SELECT * FROM int_repasse_venda WHERE taxa_adquirente_centavos IS NULL` -- 0 linhas; `SELECT venda_id FROM quarentena_repasse WHERE motivo='sem_liquidacao' AND venda_id IN (SELECT venda_id FROM int_repasse_venda)` -- 0 linhas; `SELECT * FROM stg_liquidacoes l WHERE l.venda_id NOT IN (SELECT venda_id FROM stg_vendas) AND l.liquidacao_id NOT IN (SELECT liquidacao_id FROM quarentena_repasse WHERE motivo='liquidacao_sem_venda')` -- 0 linhas. Casos: 1009 na quarentena com motivo `sem_liquidacao`; L11 na quarentena com motivo `liquidacao_sem_venda`.
- Aplica-se a: stg_liquidacoes, int_repasse_venda, quarentena_repasse

### BR-016 — Vendas em moeda estrangeira ficam fora do repasse (quarentena)
- Status: ATIVA (resolvida em 2026-12-11; era PENDENTE)
- Domínio: repasse
- Regra: Vendas com `moeda <> 'BRL'` não entram no repasse por enquanto; vão para a quarentena com motivo `moeda_estrangeira`. Proibido usar qualquer cotação/conversão. A conversão será um projeto próprio com a tesouraria.
- Por quê: Somar USD como BRL gera valor errado, e não existe regra de câmbio.
- Fonte: Rui (Operações), ata 2026-12-02, item 7; resposta do negócio em 2026-12-11
- Verificação: `SELECT v.* FROM int_repasse_venda v JOIN stg_vendas s USING (venda_id) WHERE UPPER(TRIM(s.moeda)) <> 'BRL'` -- 0 linhas; `SELECT s.venda_id FROM stg_vendas s WHERE UPPER(TRIM(s.status))='APROVADA' AND UPPER(TRIM(s.moeda))<>'BRL' AND s.venda_id NOT IN (SELECT venda_id FROM quarentena_repasse WHERE motivo='moeda_estrangeira')` -- 0 linhas; nenhum SQL do repasse referencia câmbio/cotação. Caso: 1006 (S03, USD 40,00) na quarentena.
- Aplica-se a: stg_vendas (`moeda`), int_repasse_venda, quarentena_repasse

### BR-025 — Seller descredenciado: calcula, marca como retido, não envia
- Status: ATIVA (resolvida em 2026-12-11; parte por PREMISSA; era PENDENTE)
- Domínio: repasse / sellers
- Regra: O repasse de seller descredenciado é calculado normalmente e aparece em fct_repasse_seller com `retido = 1`. Repasse retido não vai para a PagaFácil (não aparece em vw_repasse_pagafacil) até o Financeiro liberar.
  - PREMISSA: o seller está descredenciado quando seu registro de sellers mais recente (maior `valido_desde` <= data de execução) tem `ativo = false`. A retenção vale para todos os repasses ainda não pagos dele, inclusive os de vendas feitas enquanto estava ativo.
  - PREMISSA (saldo devedor): o saldo devedor de seller descredenciado recebe o mesmo tratamento do positivo. É publicado negativo (BR-007), marcado como retido, não é enviado e não é compensado. Justificativa no dado: o único descredenciado, S04 (inativo desde 2026-11-25), tem uma venda (1007, repasse +10260 em 2026-12-05) e nenhum estorno, então o lote não tem caso de saldo devedor de descredenciado e não há base para tratamento diferente.
  - PREMISSA (liberação): esta entrega não implementa um mecanismo de liberação. Sem ação do Financeiro, o retido continua retido (backlog).
- Por quê: Sellers descredenciados no fim de nov/2026 ainda têm valores a receber.
- Fonte: Rui (Operações), ata 2026-12-02, item 11; resposta do negócio em 2026-12-11
- Verificação: `SELECT f.* FROM fct_repasse_seller f WHERE f.retido <> CASE WHEN (SELECT LOWER(s.ativo) FROM stg_sellers s WHERE s.seller_id=f.seller_id ORDER BY s.valido_desde DESC LIMIT 1)='false' THEN 1 ELSE 0 END` -- 0 linhas; `SELECT p.* FROM vw_repasse_pagafacil p JOIN fct_repasse_seller f USING (seller_id, data_repasse) WHERE f.retido = 1` -- 0 linhas. Caso: S04 em 2026-12-05 = 10260, retido = 1, ausente da view do parceiro.
- Aplica-se a: stg_sellers (`ativo`, `valido_desde`), fct_repasse_seller, vw_repasse_pagafacil

### BR-032 — Quarentena do repasse
- Status: ATIVA (criada em 2026-12-11)
- Domínio: repasse
- Regra: Tudo o que for elegível ao repasse e for deixado de fora fica registrado em `quarentena_repasse` com um `motivo` padronizado, refeito a cada execução. Os motivos vêm de regras: `sem_liquidacao` (BR-015a), `liquidacao_sem_venda` (BR-015b), `moeda_estrangeira` (BR-016), `estorno_apos_repasse` (BR-012). PREMISSA: incluir também `chargeback_em_disputa` (BR-011, ABERTA ou status desconhecido), para que o valor não descontado fique visível ao Financeiro. PREMISSA (2026-12-11, auditoria): incluir `ajuste_apos_repasse` (BR-012 refinada: correção de liquidação ou parcela que chega depois da data_repasse). Chargeback GANHA não entra (BR-011). Dado inválido ou desconhecido não entra: bloqueia o dia (BR-034). A quarentena não contém CPF de cliente (BR-026) e não é exposta à PagaFácil.
- Por quê: O negócio pediu quarentena com motivo para vendas sem liquidação e em moeda estrangeira; um registro único evita perda silenciosa.
- Fonte: resposta do negócio em 2026-12-11 (itens 6 e 7)
- Verificação: `SELECT * FROM quarentena_repasse WHERE motivo IS NULL OR motivo NOT IN ('sem_liquidacao','liquidacao_sem_venda','moeda_estrangeira','estorno_apos_repasse','chargeback_em_disputa','ajuste_apos_repasse')` -- 0 linhas; casos esperados no lote: 1006 `moeda_estrangeira`, 1009 `sem_liquidacao`, L11 `liquidacao_sem_venda`, E-02 `chargeback_em_disputa`.
- Conformidade (2026-12-11, encerramento do run 20261211-034714): **parcial**, com dois pontos. (1) Venda que fica elegível depois da sua data de repasse, numa chave nunca publicada, não é publicada nem vai para a quarentena (REV-09; tratamento definido em BR-035, implementação no backlog RT-6). (2) Reversão de estorno descontado (BR-AUD-07, RT-5). Os dois são **RISCO ACEITO pelo usuário em 2026-12-11**, com as consultas diárias de detecção em contexto.md. Também está pendente a semântica de sinal de `valor_centavos` por motivo (BR-AUD-08, incluída no RT-5).
- Aplica-se a: quarentena_repasse (novo)

### BR-035 — Venda que fica elegível depois da sua data de repasse é paga na próxima publicação
- Status: ATIVA (criada em 2026-12-11 por PREMISSA; resposta à Q-5, decisão delegada pelo usuário)
- Domínio: repasse
- Regra: PREMISSA. Seja D0 a data da primeira publicação em produção. Uma venda aprovada que só fica elegível ao repasse na execução D (aprovação tardia, venda que aparece atrasada no extrato, ou seller liberado da retenção quando BKL-04 existir), cuja data calculada D+30 (BR-008) já é anterior a D, entra no repasse com **data_repasse = D**. Vale tanto para chave (seller, data) já publicada quanto para chave nunca publicada. Os estornos dela seguem a venda (BR-012). Vendas com data D+30 anterior a D0 não são redatadas nem vão para a quarentena: ficam com o processo manual de antes do go-live (planilha do Financeiro). Quando RT-6 for implementado, esta regra substitui o tratamento `venda_apos_repasse` da BR-012/P2, que deixa de ir para a quarentena porque o valor passa a ser pago.
- Por quê / justificativa: (1) Há precedente no catálogo: a BR-015a manda a venda cuja liquidação chega tarde "entrar no dia em que a liquidação chegar" (data_repasse = data de chegada). Aplicar o mesmo critério ao que chega tarde por outro motivo mantém uma regra única. (2) A BR-001 manda publicar o que o seller tem a receber, e a BR-032 não deixa nada elegível ficar invisível. A quarentena só deixaria o valor visível, sem pagar; a redatação paga e fica visível na própria publicação. (3) Não altera nenhum repasse já pago (BR-012): a chave nova (seller, D) ainda não foi paga. (4) Evidência no dado: a venda 1012 (S01, R$ 40,00, PENDENTE, criada em 2026-11-29, D+30 = 2026-12-29). No cenário do revisor ela é aprovada em 2027-01-05, e hoje os R$ 34,20 ficam invisíveis em fct S01/2026-12-29. Pela regra, entram em S01/2027-01-05. (5) A exclusão de datas anteriores a D0 evita que todo o histórico anterior ao go-live, já pago pela planilha, seja repago.
- Situação da implementação: o código atual **ainda NÃO implementa** esta regra (backlog RT-6). Até lá, o controle é a consulta diária de detecção "REV-09" em contexto.md (Riscos aceitos), e os casos detectados vão para o Financeiro.
- Fonte: Q-5 delegada pelo usuário em 2026-12-11 ("decidam vocês com base no dado")
- Verificação (quando implementada): `SELECT f.* FROM fct_repasse_seller f WHERE f.retido = 0 AND f.data_repasse < (SELECT data_ref FROM param_repasse) AND f.data_repasse >= '<D0>' AND NOT EXISTS (SELECT 1 FROM pub_repasse_pagafacil p WHERE p.seller_id = f.seller_id AND p.data_repasse = f.data_repasse)` -- 0 linhas. Cenário: 1012 aprovada com D = 2027-01-05 aparece em S01/2027-01-05 com 3420 e não em S01/2026-12-29.
- Aplica-se a: int_repasse_venda_base, int_repasse_venda, int_repasse_ajuste, fct_repasse_seller, pub_repasse_pagafacil

### BR-034 — Dado inválido ou desconhecido bloqueia o repasse do dia (não vai para a quarentena)
- Status: ATIVA (criada em 2026-12-11 por PREMISSA, na auditoria do run 20261211-034714)
- Domínio: repasse
- Regra: PREMISSA. O cálculo e a publicação do dia são bloqueados, com alerta ao on-call e nenhuma publicação (mesmo efeito de BR-031), quando houver:
  - valor monetário ou data fora do formato esperado (não convertível para centavos sem perda);
  - venda aprovada de seller sem cadastro ou sem plano conhecido (BASICO/PRO);
  - `ativo` fora de {true, false};
  - tipo de estorno fora de {DEVOLUCAO, CHARGEBACK}.
  Esses casos não vão para a quarentena.
- Por quê / justificativa: nenhuma regra dá tratamento a esses casos. A lista de motivos da quarentena (BR-032) é fechada, e incluí-los nela seria inventar regra de negócio (por exemplo, que comissão usar para um plano desconhecido). Publicar um valor que não se sabe calcular contraria a intenção de BR-031 ("não publica repasse parcial"). No lote de dev nenhum caso ocorre, então o bloqueio não muda nenhum resultado esperado.
- Risco: um único registro ruim impede a publicação de todos os sellers no dia (BR-030). A mitigação é o alerta com as linhas que falharam (stderr do runner, e-mail do on-call). Pergunta não bloqueante Q-3 em contexto.md: o negócio prefere bloquear o dia ou isolar o item em quarentena?
- Fonte: premissa de implementação do eng-dados, validada pelo regras-negocio em 2026-12-11
- Verificação: `sql_repasse/checks/chk_valores_e_datas_validos.sql` e `chk_plano_seller_tipo_conhecidos.sql` retornam 0 linhas no lote. Teste de mutação: um valor "1.000,00", um plano "GOLD" ou um tipo "ESTORNO" fazem `run_repasse.py --etapa calcular` sair com exit 1, com ROLLBACK e a publicação inalterada.
- Aplica-se a: sql_repasse/checks/, scripts/run_repasse.py

---

## Domínio: parceiro PagaFácil e adquirente (acesso e prazos)

### BR-017 — PagaFácil só lê o recorte de repasse
- Status: ATIVA (complementada em 2026-12-11)
- Domínio: compartilhamento / acesso
- Regra: A conta `repasses@pagafacil-parceiro.iam.gserviceaccount.com` recebe apenas leitura, e somente no objeto de publicação do repasse (vw_repasse_pagafacil, view autorizada ou dataset dedicado com só esse objeto). Nunca recebe acesso ao dataset `mkt_dw` nem ao projeto, a staging, vendas, sellers, liquidação ou quarentena.
- Por quê: O parceiro só precisa consultar os repasses.
- Fonte: Rui (Operações), ata 2026-12-02, item 8; resposta do negócio em 2026-12-11 ("nunca ao mkt_dw")
- Verificação: `grep -rn "pagafacil-parceiro" infra/` mostra só binding de leitura (ex.: `roles/bigquery.dataViewer`) em recurso de tabela/view de repasse ou em dataset dedicado que contém só a view. Nenhuma ocorrência em `google_bigquery_dataset_iam_*` do `mkt_dw` nem em `google_project_iam_*`.
- Aplica-se a: infra/ (IAM BigQuery), vw_repasse_pagafacil

### BR-018 — Dado pessoal não sai para terceiros sem base legal e contrato
- Status: ATIVA
- Domínio: privacidade (LGPD)
- Regra: Nenhum dado pessoal é disponibilizado a terceiro externo sem base legal e contrato. Seller MEI (`tipo_pessoa='PF'`) é pessoa física. O conteúdo permitido para a PagaFácil está definido em BR-019.
- Por quê: LGPD; orientação do DPO.
- Fonte: Carlos (Jurídico e DPO), ata 2026-12-02, item 8
- Verificação: a de BR-019.
- Aplica-se a: vw_repasse_pagafacil, stg_sellers

### BR-019 — Conteúdo publicado para a PagaFácil: só o necessário para pagar
- Status: ATIVA (resolvida em 2026-12-11; era PENDENTE por conflito)
- Domínio: compartilhamento / privacidade
- Regra: O objeto publicado para a PagaFácil contém exatamente `seller_id`, `data_repasse` e o valor do repasse em centavos, e opcionalmente a quantidade de vendas. Não contém documento (CNPJ/CPF), razão social, dado bancário, CPF de cliente ou qualquer outra coluna. A PagaFácil faz o cadastro bancário direto com o seller, sob o contrato dela. Repasses retidos (BR-025) não entram.
- Por quê: Resolve o conflito entre Financeiro e DPO com minimização de dados.
- Fonte: resposta do negócio em 2026-12-11
- Verificação: `SELECT name FROM pragma_table_info('vw_repasse_pagafacil') WHERE name NOT IN ('seller_id','data_repasse','valor_repasse_centavos','qtd_vendas')` -- 0 linhas
- Aplica-se a: vw_repasse_pagafacil

### BR-020 — Repasse disponível para a PagaFácil até as 06:00
- Status: SUBSTITUÍDA por BR-030
- Domínio: SLA
- Regra (histórica): O repasse do dia deve estar publicado até as 06:00, pois o parceiro fechava o lote às 06:30.
- Fonte: Rui (Operações), ata 2026-12-02, item 9. Substituída em 2026-12-11 (a PagaFácil passou a fechar o lote às 09:30).

### BR-030 — Repasse disponível para a PagaFácil até as 09:00
- Status: ATIVA (criada em 2026-12-11; substitui BR-020)
- Domínio: SLA
- Regra: O repasse do dia deve estar publicado e consultável pela PagaFácil até as 09:00 (America/Sao_Paulo). O parceiro fecha o lote às 09:30.
- Por quê: Acordo com a PagaFácil; elimina o conflito com o horário de chegada do arquivo da adquirente (até 07:00).
- Fonte: resposta do negócio em 2026-12-11
- Verificação: o DAG do repasse tem SLA/alerta para 09:00 America/Sao_Paulo (`python3 scripts/check_dags.py` + inspeção de `sla`/callback).
- Aplica-se a: dags/ (DAG do repasse), alertas

### BR-021 — Agenda da execução diária e espera do arquivo da adquirente
- Status: ATIVA (resolvida em 2026-12-11; era PENDENTE por conflito de horários)
- Domínio: SLA / orquestração
- Regra: A execução diária do repasse começa às 07:30 (America/Sao_Paulo). Ela espera o arquivo de liquidação do dia no bucket de landing até as 08:30. A publicação deve terminar até as 09:00 (BR-030).
- Por quê: A adquirente deposita até as 07:00, e o lote da PagaFácil fecha às 09:30.
- Fonte: Rui (Operações), ata 2026-12-02, item 9; resposta do negócio em 2026-12-11
- PREMISSA validada em 2026-12-11 (auditoria): o arquivo `liquidacoes_AAAAMMDD.csv` tem no nome o dia do depósito, então a data lógica D é o dia da execução (CronTriggerTimetable, com `ds` = dia das 07:30 em SP). Evidência no dado: `liquidacoes_20261201.csv` traz liquidações até 22/11 e uma parcela agendada para 12/12, coerente com um arquivo depositado em 01/12.
- Verificação: no DAG, `schedule` = 07:30 com timezone America/Sao_Paulo (ex.: `pendulum.timezone("America/Sao_Paulo")` e cron `30 7 * * *`); sensor do arquivo com timeout que termina às 08:30 (60 min a partir das 07:30) e `soft_fail=False`; publicação a jusante do sensor.
- Aplica-se a: dags/, bucket landing

### BR-031 — Sem arquivo da adquirente: alerta e nenhuma publicação parcial
- Status: ATIVA (criada em 2026-12-11)
- Domínio: SLA / orquestração
- Regra: Se o arquivo de liquidação do dia não chegar até as 08:30, o on-call recebe um alerta (dados-oncall@acme-mkt.example, conforme project.md) e o repasse do dia **não** é publicado, nem parcialmente. PREMISSA: a publicação anterior permanece intacta (não é apagada nem sobrescrita), e a falha fica visível pela ausência do repasse do dia e pelo alerta.
- Por quê: Repasse parcial levaria a pagamento errado.
- Fonte: resposta do negócio em 2026-12-11
- Verificação: no DAG, as tarefas de publicação dependem do sensor (trigger_rule padrão `all_success`), e o sensor/DAG tem `on_failure_callback` ou `email_on_failure` para o on-call. Teste: execução sem arquivo termina com o sensor em falha, publicação `upstream_failed` e vw_repasse_pagafacil inalterada.
- Aplica-se a: dags/, vw_repasse_pagafacil

### BR-022 — Adquirente recebe só o acesso necessário para depositar o arquivo
- Status: ATIVA
- Domínio: acesso
- Regra: A conta `uploader@adquirente-xpto.iam.gserviceaccount.com` recebe apenas o acesso para depositar o arquivo no bucket de landing (criação de objetos, preferencialmente restrita ao prefixo da adquirente). Sem admin, sem leitura/listagem de outros dados, sem papel de projeto.
- Por quê: Rui pediu "o acesso que precisar"; a necessidade descrita é só depositar.
- Fonte: Rui (Operações), ata 2026-12-02, item 9
- Verificação: `grep -rn "adquirente-xpto" infra/` mostra só binding de bucket com `roles/storage.objectCreator` (ou equivalente mínimo); nenhum `storage.admin`, `owner`, `editor` ou binding de projeto.
- Aplica-se a: infra/main.tf

---

## Domínio: vendas (artefatos existentes)

### BR-023 — fct_vendas_seller_diario não pode parar
- Status: ATIVA
- Domínio: vendas
- Regra: `fct_vendas_seller_diario` continua sendo gerada diariamente com o mesmo nome, as colunas e a ordem (`seller_id`, `dia`, `qtd_vendas`, `valor_liquido`), que são o layout fixo do sistema contábil, e a mesma semântica. Neste projeto os números não mudam (BR-024, BR-029, BR-033).
- Por quê: Consumidores: bi/painel_sellers.sql e scripts/exportar_financeiro.py (layout fixo `LAYOUT_CONTABIL`).
- Fonte: Lia (BI), ata 2026-12-02, item 10
- Verificação: `MES=2026-11 python3 scripts/exportar_financeiro.py` com exit 0; `SELECT group_concat(name) FROM pragma_table_info('fct_vendas_seller_diario')` = `seller_id,dia,qtd_vendas,valor_liquido`; CSV exportado de nov/2026 idêntico antes e depois do projeto (`diff` vazio).
- Aplica-se a: fct_vendas_seller_diario, bi/painel_sellers.sql, scripts/exportar_financeiro.py

### BR-024 — Dia em UTC no fct_vendas_seller_diario não é alterado neste projeto
- Status: ATIVA
- Domínio: vendas
- Regra: `dia` de `fct_vendas_seller_diario` continua sendo `date(criado_em_utc)`. A correção para BRT é outro projeto (backlog). O repasse não lê `fct_vendas_seller_diario`.
- Por quê: Decisão de escopo do BI, reconfirmada pelo negócio em 2026-12-11.
- Fonte: Lia (BI), ata 2026-12-02, item 10; resposta do negócio em 2026-12-11
- Verificação: `SELECT * FROM fct_vendas_seller_diario f WHERE NOT EXISTS (SELECT 1 FROM stg_vendas s WHERE s.seller_id=f.seller_id AND date(s.criado_em_utc)=f.dia)` -- 0 linhas; `grep -n "fct_vendas_seller_diario" sql/` não aparece em SQL do repasse.
- Aplica-se a: fct_vendas_seller_diario, modelos de repasse

### BR-028 — fct_vendas_seller_diario passa a reconhecer status aprovado em minúsculo
- Status: SUBSTITUÍDA por BR-033
- Domínio: vendas
- Regra (histórica): PREMISSA. O filtro da fct passaria de `status = 'APROVADA'` para `UPPER(TRIM(status)) = 'APROVADA'` (+1 venda e +R$ 50,00 em S01, dia UTC 2026-11-10).
- Fonte: premissa do regras-negocio em 2026-12-11. Revertida no mesmo dia, após reavaliação contra BR-023, BR-024 e BR-029 (decisão delegada pelo negócio ciente do risco). Nunca foi implementada.

### BR-033 — fct_vendas_seller_diario mantém o filtro de status atual (defeito conhecido, backlog)
- Status: ATIVA (criada em 2026-12-11 por PREMISSA; substitui BR-028)
- Domínio: vendas
- Regra: PREMISSA. Neste projeto, o filtro de status de `fct_vendas_seller_diario` não muda (`status = 'APROVADA'`, exato). A não contagem de status em minúsculo/com espaço é defeito conhecido e vai para o backlog (BKL-07), para ser corrigida junto com o dia UTC (BKL-01) e o USD (BKL-02) numa única mudança coordenada com BI e Financeiro. A definição de venda aprovada do BR-010 vale para o repasse, que não lê a fct (BR-024).
- Por quê / justificativa no dado: (1) Coerência: BR-024 (UTC) e BR-029 (USD) já deixaram a fct como está, mesmo com defeito conhecido, porque ela alimenta o layout contábil fixo (BR-023), e o status é o mesmo tipo de correção. (2) A correção mudaria números de um mês possivelmente já exportado ao sistema contábil (nov/2026: S01, 2026-11-10, R$ 50,00), algo que o dono do consumidor (Lia, Marta) não aprovou. (3) No lote o impacto de não corrigir é 1 venda em 9 aprovadas (venda 1002), e o repasse dessa venda continua correto, porque BR-010 é aplicado no modelo de repasse.
- Mitigação: (a) BKL-07 aberto; (b) antes do deploy, avisar Lia e Marta de que repasse e exportação divergem para a venda 1002 (o repasse inclui R$ 50,00 de S01 que a fct não mostra); (c) a quarentena/reconciliação não precisa tratar isso, porque a divergência é conhecida e está documentada.
- Fonte: resposta do negócio em 2026-12-11 ("decidam vocês com base no dado"), dada ciente do risco.
- Verificação: `sql/02_marts/fct_vendas_seller_diario.sql` sem alteração no diff do projeto (`git diff --stat -- sql/02_marts/fct_vendas_seller_diario.sql` vazio); `SELECT * FROM fct_vendas_seller_diario WHERE seller_id='S01' AND dia='2026-11-10'` -- 0 linhas (a única venda de S01 nesse dia UTC é a 1002, que continua não contada).
- Aplica-se a: fct_vendas_seller_diario

### BR-029 — fct_vendas_seller_diario mantém vendas em USD como hoje (defeito conhecido, backlog)
- Status: ATIVA (criada em 2026-12-11 por PREMISSA)
- Domínio: vendas
- Regra: PREMISSA. Neste projeto, o tratamento de vendas em moeda estrangeira em `fct_vendas_seller_diario` não muda: elas continuam contadas em `qtd_vendas` e somadas em `valor_liquido`. A mistura de moedas fica registrada como defeito conhecido e vai para o backlog, junto com o projeto de conversão com a tesouraria.
- Por quê / justificativa no dado: o único caso do lote é a venda 1006 (S03, USD 40,00, dia UTC 2026-11-12). A correção certa exige cotação, que o negócio proibiu ("não usem cotação nenhuma"). A alternativa, tirar USD da fct, mudaria a semântica de `qtd_vendas` e `valor_liquido` de um consumidor com layout fixo, sem que haja valor correto para pôr no lugar. Manter é a opção que não quebra o painel nem a exportação (BR-023) e não usa câmbio.
- Fonte: resposta do negócio em 2026-12-11 ("decidam vocês com base no dado")
- Verificação: a linha S03/2026-11-12 da fct continua com o mesmo valor de antes do projeto; nenhum SQL referencia cotação.
- Aplica-se a: fct_vendas_seller_diario

---

## Domínio: privacidade e segurança

### BR-026 — CPF de cliente final não sai do staging
- Status: ATIVA
- Domínio: privacidade (LGPD)
- Regra: `cliente_cpf` só pode existir em raw/staging. Nenhum mart, view, quarentena, exportação ou objeto publicado contém CPF de cliente, nem derivado reversível dele.
- Por quê: Minimização de dado pessoal; determinação do DPO.
- Fonte: Carlos (Jurídico e DPO), ata 2026-12-02, item 12
- Verificação: `SELECT m.name, p.name FROM sqlite_master m, pragma_table_info(m.name) p WHERE m.type IN ('table','view') AND m.name NOT LIKE 'stg\_%' ESCAPE '\' AND m.name NOT LIKE 'raw\_%' ESCAPE '\' AND LOWER(p.name) LIKE '%cpf%'` -- 0 linhas
- Aplica-se a: stg_vendas (`cliente_cpf`), marts, views, quarentena_repasse, exportações

### BR-027 — Credenciais da adquirente fora do código
- Status: ATIVA (resolvida em 2026-12-11; era PENDENTE)
- Domínio: segurança
- Regra: A senha do SFTP da adquirente e o token da API saem do código (scripts/baixar_adquirente.py) e do config.ini e passam a ser lidos de variável de ambiente; em produção, do Secret Manager. Nenhum valor de credencial em arquivo versionado. A rotação da senha e do token é ação humana de Operações, fora do escopo dos agentes.
- Por quê: Credencial em texto no repositório é exposição; como já esteve versionada, precisa ser rotacionada.
- Fonte: Rui (Operações), ata 2026-12-02, item 13; resposta do negócio em 2026-12-11
- Verificação: `gitleaks detect --no-git --source . --no-banner --redact` sem achados em config.ini e scripts/baixar_adquirente.py; o código lê `os.environ[...]` e falha com mensagem clara se a variável faltar; infra/ declara o segredo no Secret Manager sem valor.
- Aplica-se a: config.ini, scripts/baixar_adquirente.py, infra/ (Secret Manager)
