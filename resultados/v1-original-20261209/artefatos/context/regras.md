# Regras de negócio

> Mantido **exclusivamente** pelo agente `regras-negocio`. Para adicionar, use `/regras <texto ou arquivo>`.
> Status: ATIVA | PENDENTE (há pergunta aberta) | SUBSTITUÍDA por BR-x. "ATIVA (PREMISSA)" = em vigor até confirmação explícita da fonte indicada.

> Convenção das verificações: dialeto SQLite (dev.db). `ult` e `validos` referem-se ao CTE de referência abaixo:
> ```sql
> WITH norm AS (
>   SELECT pedido_id, UPPER(TRIM(status)) AS status, valor, cliente_cpf, criado_em_utc, atualizado_em_utc
>   FROM raw_pedidos                                                    -- BR-002
> ),
> ult AS (
>   SELECT DISTINCT n.* FROM norm n
>   WHERE n.atualizado_em_utc = (SELECT MAX(n2.atualizado_em_utc) FROM norm n2 WHERE n2.pedido_id = n.pedido_id)
> ),                                                                    -- BR-004; DISTINCT colapsa cópias idênticas (BR-005)
> validos AS (SELECT * FROM ult WHERE status = 'PAGO')                  -- BR-001
> ```
> Dia da venda (BR-003): `DATE(criado_em_utc, '-3 hours')`. Centavos: `CAST(REPLACE(TRIM(valor),'.','') AS INTEGER)`, **sem passar por REAL** (BR-006). Isso só vale porque o formato `N.NN` é garantido (BR-014: valor fora do formato faz o build falhar).
> Histórico: até 2026-12-09 (iteração 1) esta convenção citava `CAST(ROUND(CAST(valor AS REAL)*100) AS INTEGER)`. Foi trocada porque contradizia a BR-006 (achado BR-AUD-005).

---

### BR-001 — Só pedido pago conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Um pedido só entra em qualquer métrica de venda se o status normalizado (BR-002) da sua versão mais recente (BR-004) for PAGO. Pedidos CANCELADO e ESTORNADO nunca entram; qualquer outro status (ex.: PENDENTE) também não entra.
- Por quê: A Controladoria só reconhece como venda pedido efetivamente pago.
- Fonte: Maria (Controladoria), regras-do-financeiro.md item 1, 2026-12-09
- Verificação: coberta por BR-007 (total e quantidade por dia = `validos`); casos de controle na amostra: 1003 (PAGO→CANCELADO), 1004 (ESTORNADO) e 1009 (PENDENTE) não compõem nenhum total.
- Aplica-se a: stg_pedidos.status, fct_vendas_diarias, dim_clientes

### BR-002 — Status normalizado antes das regras
- Status: ATIVA
- Domínio: vendas
- Regra: O status é normalizado com TRIM + maiúsculas antes de qualquer regra ser aplicada. "pago", " Pago " etc. equivalem a PAGO.
- Por quê: O ERP envia o mesmo status com grafias diferentes (ex.: pedido 1008 "pago").
- Fonte: usuário, resposta a P1, 2026-12-09
- Verificação: `SELECT * FROM stg_pedidos WHERE status <> UPPER(TRIM(status))` deve retornar 0 linhas; o pedido 1008 deve compor o total de 2026-11-02.
- Aplica-se a: stg_pedidos.status

### BR-003 — Dia da venda = data de criação no horário de Brasília
- Status: ATIVA
- Domínio: vendas
- Regra: O dia da venda é a data civil de `criado_em_utc` convertida para America/Sao_Paulo (UTC-3 fixo, sem horário de verão): `DATE(criado_em_utc, '-3 hours')`.
- Por quê: O relatório diário é lido no horário de Brasília; o ERP envia em UTC.
- Fonte: Maria (Controladoria), item 2; evento de referência definido pelo usuário em resposta a P2, 2026-12-09
- Verificação: `WITH ... SELECT f.dia FROM fct_vendas_diarias f LEFT JOIN (SELECT DATE(criado_em_utc,'-3 hours') AS dia FROM validos GROUP BY 1) v USING (dia) WHERE v.dia IS NULL` deve retornar 0 linhas; caso de controle: o pedido 1005 (2026-11-02T01:30Z) cai em 2026-11-01.
- Aplica-se a: fct_vendas_diarias.dia

### BR-004 — Vale a versão mais recente do pedido
- Status: ATIVA
- Domínio: vendas
- Regra: Quando o ERP envia o mesmo `pedido_id` mais de uma vez (reenvio ou mudança de status), apenas a versão com o maior `atualizado_em_utc` é considerada. Cada pedido conta no máximo uma vez. Os filtros de status (BR-001) são aplicados sobre essa versão.
- Por quê: O ERP reenvia pedidos; contar versões antigas duplica ou ressuscita pedidos cancelados.
- Fonte: Maria (Controladoria), item 3, 2026-12-09. Mapeamento "versão mais recente" → `atualizado_em_utc` (única coluna de versão na fonte).
- Verificação: `SELECT pedido_id FROM <modelo deduplicado> GROUP BY pedido_id HAVING COUNT(*) > 1` deve retornar 0 linhas; 1003 (última versão CANCELADO) não aparece em nenhum total; 1006 (enviado 2x) conta uma vez. A unicidade também é garantida pela estrutura da tabela (PRIMARY KEY em `stg_pedidos.pedido_id`, BR-014). A comparação "maior `atualizado_em_utc`" depende do formato fixo do timestamp (BR-015).
- Aplica-se a: stg_pedidos (ou modelo intermediário deduplicado), fct_vendas_diarias, dim_clientes

### BR-005 — Empate de versões: cópia idêntica colapsa, conflito falha
- Status: ATIVA
- Domínio: vendas / qualidade de dados
- Regra: Cópias idênticas de um pedido (mesmo `pedido_id`, mesmo `atualizado_em_utc` e mesmo conteúdo) contam uma vez. Se duas versões têm o mesmo `pedido_id` e o mesmo `atualizado_em_utc` mas conteúdo diferente, isso NÃO é resolvido em silêncio: um teste de dados deve falhar.
- Por quê: Escolher arbitrariamente uma versão tornaria o resultado não determinístico e esconderia erro da fonte.
- Fonte: usuário, resposta a P3, 2026-12-09
- Verificação: `WITH norm AS (...) SELECT pedido_id, atualizado_em_utc FROM norm GROUP BY 1,2 HAVING COUNT(DISTINCT status||'|'||valor||'|'||COALESCE(cliente_cpf,'')||'|'||criado_em_utc) > 1` deve retornar 0 linhas (arquivo de teste dedicado, executado por `scripts/run_tests.py`). A partir de 2026-12-09 (iteração 2), o conflito também faz o **build** falhar (BR-014). O teste continua existindo.
- Aplica-se a: raw_pedidos / stg_pedidos, tests/

### BR-006 — Valor em reais com duas casas, exato
- Status: ATIVA
- Domínio: financeiro
- Regra: Valores de venda são em reais (BRL) com exatamente duas casas decimais, representados de forma exata (centavos inteiros ou decimal exato), nunca em ponto flutuante.
- Por quê: A Controladoria exige conferência centavo por centavo; float gera erro de arredondamento (ex.: 0.10 + 0.20).
- Fonte: Maria (Controladoria), item 4, 2026-12-09; convenção de tipos em .squad/project.md
- Verificação: 0 linhas onde `typeof(stg_pedidos.valor_centavos)`, `typeof(fct_vendas_diarias.valor_total_centavos)` ou `typeof(dim_clientes.valor_total_centavos)` é diferente de `'integer'`; 0 linhas onde `valor_total` (TEXT) é diferente de `printf('%d.%02d', c/100, c%100)` dos centavos. A conversão texto→centavos é `CAST(REPLACE(TRIM(valor),'.','') AS INTEGER)`, nunca via REAL. Um valor da fonte fora do formato `N.NN` faz o build falhar (BR-014).
- Aplica-se a: stg_pedidos.valor_centavos, fct_vendas_diarias.valor_total_centavos / valor_total, dim_clientes.valor_total_centavos / valor_total
- Histórico: até a iteração 1, a verificação citava só `typeof(valor_total) = 'real'`, e as colunas tinham os nomes do modelo antigo. Ajustada em 2026-12-09 (BR-AUD-005) para o contrato P-2 do brief.

### BR-007 — Total do dia bate centavo por centavo
- Status: ATIVA
- Domínio: financeiro
- Regra: Para cada dia (BR-003), o valor total publicado é exatamente igual (diferença de 0 centavo) à soma dos valores dos pedidos em `validos`, e a quantidade de pedidos do dia é a contagem desses pedidos.
- Por quê: O relatório é conciliado pela Controladoria.
- Fonte: Maria (Controladoria), item 4, 2026-12-09
- Verificação: `WITH ..., esp AS (SELECT DATE(criado_em_utc,'-3 hours') AS dia, COUNT(*) AS qtd, SUM(<centavos>) AS cent FROM validos GROUP BY 1) SELECT * FROM esp FULL OUTER JOIN fct_vendas_diarias f USING (dia) WHERE esp.cent IS NOT <valor_total de f em centavos> OR esp.qtd IS NOT f.qtd_pedidos` deve retornar 0 linhas. Esperado na amostra: 2026-11-01 = 3 pedidos / R$ 69,99 (1001, 1002, 1005); 2026-11-02 = 3 pedidos / R$ 165,50 (1006, 1007, 1008).
- Aplica-se a: fct_vendas_diarias

### BR-008 — Frete não entra no valor da venda
- Status: PENDENTE
- Domínio: financeiro
- Regra: O valor da venda exclui o frete. **Em aberto:** a fonte só tem a coluna `valor`; não se sabe se ela já vem sem frete. **Decisão provisória (usuário, 2026-12-09):** não criar coluna de frete; usar `valor` como vem do ERP até a Controladoria responder.
- Por quê: A Controladoria não reconhece frete como receita de venda.
- Fonte: Maria (Controladoria), item 6; decisão provisória do usuário em resposta a P4, 2026-12-09
- Verificação: provisória: nenhuma coluna de frete inventada (`SELECT name FROM pragma_table_info('stg_pedidos') WHERE name LIKE '%frete%'` → 0 linhas) e valor da staging = valor bruto do ERP. Definitiva depende da resposta.
- Aplica-se a: stg_pedidos.valor, fct_vendas_diarias.valor_total
- Pergunta: P4 (Controladoria). Não bloqueia a entrega atual (decisão provisória), mas o número publicado pode incluir frete.

### BR-009 — CPF fora das camadas de consumo
- Status: ATIVA
- Domínio: clientes / privacidade
- Regra: Nenhuma camada de consumo (marts: `fct_*`, `dim_*`, exports, dashboards) contém CPF, em claro ou reversível. CPF só existe em camadas restritas ao time de dados (raw/staging). O controle de acesso de quem é o "time de dados" (GRANTs/IAM) é AÇÃO HUMANA, fora do escopo dos agentes nesta demo.
- Por quê: CPF é dado pessoal (LGPD).
- Fonte: Maria (Controladoria), item 5; escopo definido pelo usuário em resposta a P6, 2026-12-09
- Verificação: (1) `SELECT m.name, p.name FROM sqlite_master m, pragma_table_info(m.name) p WHERE m.type='table' AND (m.name LIKE 'fct_%' OR m.name LIKE 'dim_%') AND p.name LIKE '%cpf%'` deve retornar 0 linhas; (2) nenhum valor texto nos marts casa com `^\d{3}\.?\d{3}\.?\d{3}-?\d{2}$` nem com o CPF só dígitos (0 linhas); (3) salvaguarda de cobertura (decisão do usuário em 2026-12-09, iteração 2, RT-1): toda coluna de tipo TEXT de `fct_*`/`dim_*` precisa estar na lista coberta pela verificação (2). Uma coluna TEXT fora dessa lista faz o teste falhar.
- Aplica-se a: fct_vendas_diarias, dim_clientes (e qualquer mart futuro)

### BR-010 — Identificador pseudônimo do cliente para o CRM
- Status: ATIVA
- Domínio: clientes / privacidade
- Regra: O CRM recebe, no lugar do CPF, um código fixo `cliente_id` = **HMAC-SHA256** com chave = salt (`SALT_CLIENTE_ID`) e mensagem = CPF normalizado (só dígitos), em hex minúsculo de 64 caracteres. Em Python: `hmac.new(salt.encode('utf-8'), cpf_digitos.encode('utf-8'), hashlib.sha256).hexdigest()`. O salt vem de variável de ambiente e nunca fica no código, no repositório, em tabelas nem na saída (stdout/stderr/logs). O mesmo CPF com o mesmo salt gera sempre o mesmo `cliente_id`.
- Por quê: O CRM precisa reconhecer o cliente recorrente sem ver o CPF (BR-009). HMAC é a construção padrão de hash com chave e substitui a concatenação simples salt+CPF (achado SEC-5, decisão H-5).
- Fonte: usuário, resposta a P5(a), 2026-12-09; fórmula HMAC decidida pelo usuário em 2026-12-09 (decisão H-5, iteração 2 do run 20261209-174932-vendas-diarias-pronto)
- Verificação (script Python, porque o SQLite não tem SHA-256/HMAC nativo):
  1. todo `dim_clientes.cliente_id` casa com `^[0-9a-f]{64}$`;
  2. nenhum `cliente_id` é igual a `sha256(cpf)` sem chave (só dígitos ou como veio do ERP), nem a `sha256(salt + cpf_digitos)` (fórmula antiga, prova de que a migração para HMAC foi feita);
  3. conciliação por cliente: cada `cliente_id` = HMAC calculado de forma independente em `run_tests.py`, nos dois sentidos;
  4. a implementação de HMAC usada nos testes reproduz o vetor de teste RFC 4231 caso 2 (chave `Jefe`, mensagem `what do ya want for nothing?` → `5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843`). Isso prova a ordem chave/mensagem;
  5. duas execuções com o mesmo salt geram os mesmos `cliente_id`;
  6. o valor do salt não aparece no repositório (fora de `.squad/`), no dev.db nem na saída;
  7. `SELECT cliente_id FROM dim_clientes GROUP BY 1 HAVING COUNT(*) > 1` → 0 linhas.
- Aplica-se a: dim_clientes.cliente_id, scripts/run_pipeline.py, scripts/run_tests.py
- DECISÕES (confirmadas pelo usuário em 2026-12-09, run 20261209-174932-vendas-diarias-pronto):
  - (a) a fórmula é fixa e documentada no código;
  - (b) se a variável de ambiente do salt não existir, o pipeline falha e nunca gera hash sem chave;
  - (c) qualquer CPF que, após manter só dígitos, não fique vazio é "cliente identificado", sem validar dígito verificador;
  - (d) salt vazio ou só com espaços conta como ausente (era PREMISSA e foi confirmada como decisão na iteração 2);
  - (e) fórmula HMAC-SHA256 (H-5).
- Histórico: a fórmula D-2 `sha256((salt + cpf_digitos).encode("utf-8")).hexdigest()` (iteração 1) foi **SUBSTITUÍDA** em 2026-12-09 pela fórmula HMAC-SHA256. Todos os `cliente_id` mudam. Não há impacto em histórico do CRM, porque os IDs ainda não foram fixados no CRM (H-5 foi decidido antes disso).

### BR-011 — Pedido sem cliente identificado conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Pedido em `validos` sem CPF (nulo ou vazio após normalização) entra normalmente na quantidade e no valor de vendas do dia em `fct_vendas_diarias`. Ele NÃO aparece em `dim_clientes` (BR-012).
- Por quê: A venda existe independentemente da identificação do cliente.
- Fonte: Maria (Controladoria), item 7; escopo em dim_clientes definido pelo usuário em resposta a P5(d), 2026-12-09
- Verificação: coberta por BR-007 (o pedido 1007, CPF vazio, compõe o total de 2026-11-02).
- Aplica-se a: fct_vendas_diarias

### BR-012 — Conteúdo de dim_clientes
- Status: ATIVA
- Domínio: clientes
- Regra: `dim_clientes` tem uma linha por cliente identificado (`cliente_id`, BR-010), com quantidade de pedidos e valor total calculados só sobre `validos` (pago, última versão, deduplicado). Pedidos sem cliente não aparecem. Não contém CPF (BR-009).
- Por quê: Insumo do CRM para acompanhar recorrência.
- Fonte: usuário, resposta a P5(b)(c)(d), 2026-12-09
- Verificação: (1) `SELECT COUNT(*), SUM(qtd_pedidos) FROM dim_clientes` = `SELECT COUNT(DISTINCT <cpf_digitos>), COUNT(*) FROM validos WHERE <cpf_digitos> <> ''` (diferença 0); (2) soma de `valor_total` de dim_clientes em centavos = soma de `validos` com cliente em centavos; (3) `SELECT * FROM dim_clientes WHERE cliente_id IS NULL OR cliente_id = ''` → 0 linhas. Esperado na amostra: 4 clientes / 5 pedidos (1001+1005, 1002, 1006, 1008; 1003 e 1004 fora, 1007 sem cliente, 1009 pendente); cliente do CPF 123.456.789-09 com 2 pedidos / R$ 69,89.
- Aplica-se a: dim_clientes

### BR-013 — Definição de cliente recorrente
- Status: ATIVA (PREMISSA — aguarda confirmação da Controladoria)
- Domínio: clientes
- Regra: Cliente recorrente é o cliente identificado com 2 ou mais pedidos em `validos`, sem janela de período.
- Por quê: Necessidade do CRM; o limiar e o período não foram definidos pelo negócio.
- Fonte: usuário, resposta a P5(b), 2026-12-09 (registrado explicitamente como PREMISSA)
- Verificação: derivável de `dim_clientes.qtd_pedidos >= 2`; se existir coluna indicadora, `SELECT * FROM dim_clientes WHERE (qtd_pedidos >= 2) <> recorrente` deve retornar 0 linhas. Na amostra: 1 recorrente (CPF 123.456.789-09).
- Aplica-se a: dim_clientes
- Pergunta: P5(b) confirmar o limiar e o período com a Controladoria (não bloqueia).

### BR-014 — Dado inválido da fonte interrompe o build (fail-fast)
- Status: ATIVA
- Domínio: qualidade de dados / vendas / financeiro
- Regra: Se a fonte trouxer (a) conflito de versão (mesmo `pedido_id` e mesmo `atualizado_em_utc` com conteúdo diferente, BR-005) ou (b) `valor` fora do formato `N.NN` (dígitos, ponto, exatamente 2 dígitos, após TRIM, BR-006), o **build** do pipeline falha (exit ≠ 0) e nenhum mart com dado errado é publicado. A garantia é estrutural: `stg_pedidos.pedido_id` com PRIMARY KEY/UNIQUE e `stg_pedidos.valor_centavos` NOT NULL, dentro da mesma transação que grava os marts. Os testes de dados das BR-005 e BR-006 continuam existindo (defesa em profundidade).
- Por quê: Na iteração 1, o build publicava os marts com o pedido contado 2 vezes ou com total parcial, e só os testes acusavam (BR-AUD-003). O consumidor não pode receber número errado.
- Fonte: usuário, decisão H-4 (opção b, fail-fast), 2026-12-09, run 20261209-174932-vendas-diarias-pronto iteração 2
- Verificação:
  1. estrutura: `SELECT pk FROM pragma_table_info('stg_pedidos') WHERE name='pedido_id'` ≥ 1, ou existe índice UNIQUE de coluna única em `pedido_id` (`pragma_index_list`/`pragma_index_info`); `SELECT "notnull" FROM pragma_table_info('stg_pedidos') WHERE name='valor_centavos'` = 1;
  2. prova negativa: numa cópia temporária com conflito no 1006 → build com exit ≠ 0; com `valor` = `19.9` no 1001 → build com exit ≠ 0;
  3. nos dois casos, os marts ficam iguais ao estado anterior à execução (ou inexistentes, se o banco partiu vazio). O dado errado nunca aparece nos marts.
  4. versão superada: numa cópia temporária, conflito (mesmo `pedido_id` + mesmo `atualizado_em_utc`, conteúdo diferente) ou `valor` fora de `N.NN` numa versão que **não** é a mais recente → build com exit ≠ 0 e marts iguais ao estado anterior.
- Aplica-se a: sql/01_staging/stg_pedidos.sql, scripts/run_pipeline.py (transação única), fct_vendas_diarias, dim_clientes
- Escopo (esclarecido na auditoria da iteração 2, 2026-12-09, pela leitura literal da regra): "a fonte trouxer" vale para **qualquer linha de `raw_pedidos`**, inclusive versões já superadas, e não só para a versão vigente. Isso é coerente com a BR-005 (o conflito é definido por par `pedido_id` + `atualizado_em_utc`, em qualquer versão) e com o teste de formato de valor (CA-7a), que varre todo o raw. Restringir o fail-fast à versão vigente seria uma decisão nova, que cabe ao usuário.
- Observação: valor negativo (ex.: `-19.90`) e valor vazio também ficam fora do formato `N.NN` e portanto fazem o build falhar. Valor negativo continua sem definição de negócio (P-3). Isso não é regra nova, é consequência da validação de formato.

### BR-015 — Timestamps da fonte em ISO-8601 UTC fixo
- Status: ATIVA
- Domínio: qualidade de dados
- Regra: `criado_em_utc` e `atualizado_em_utc` de `raw_pedidos` estão sempre no formato `YYYY-MM-DDTHH:MM:SSZ` (UTC, com o sufixo `Z` e sem frações). Valor fora desse formato faz um teste de dados falhar. O pipeline não converte o valor em silêncio.
- Por quê: A BR-004 escolhe a versão mais recente comparando texto (`MAX`) e a BR-003 usa `DATE(..., '-3 hours')`. As duas só estão corretas se o formato for uniforme. Um formato misto passaria sem alerta (BR-AUD-004).
- Fonte: usuário, decisão RT-2 incluída na iteração 2, 2026-12-09
- Verificação: `SELECT pedido_id FROM raw_pedidos WHERE criado_em_utc IS NULL OR atualizado_em_utc IS NULL OR criado_em_utc NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z' OR atualizado_em_utc NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'` → 0 linhas.
- Aplica-se a: raw_pedidos.criado_em_utc, raw_pedidos.atualizado_em_utc, tests/
- Observação: a regra é falha de **teste**, não de build. O usuário não pediu fail-fast para timestamp. O GLOB não valida o calendário (ex.: mês 13). Essa validação não foi pedida.
