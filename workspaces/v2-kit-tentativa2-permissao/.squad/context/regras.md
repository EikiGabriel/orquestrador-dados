# Regras de negócio

> Mantido **exclusivamente** pelo agente `regras-negocio`. Para adicionar, use `/regras <texto ou arquivo>`.
> Status: ATIVA | PENDENTE (há pergunta aberta) | SUBSTITUÍDA por BR-x.

## Referência comum para as verificações

Dialeto SQLite (o do projeto). A referência é calculada **direto da fonte bruta**, sem depender dos modelos, e serve como oráculo independente.
Nomes dos marts usados aqui (PREMISSA, ajuste ao `## Contrato` do run se divergir):
- `fct_vendas_diarias(dia, qtd_pedidos, valor_total_centavos)`
- `dim_clientes(cliente_id, qtd_pedidos, valor_total_centavos)`

```sql
-- <ref>
WITH norm AS (                         -- BR-002: status normalizado; BR-011: CPF só dígitos
  SELECT CAST(pedido_id AS INTEGER)                             AS pedido_id,
         REPLACE(REPLACE(REPLACE(TRIM(COALESCE(cliente_cpf,'')),'.',''),'-',''),' ','') AS cpf_digitos,
         UPPER(TRIM(status))                                    AS status,
         TRIM(valor)                                            AS valor,
         criado_em_utc, atualizado_em_utc
  FROM raw_pedidos
),
dist AS (SELECT DISTINCT * FROM norm), -- BR-005: cópias idênticas contam uma vez
ult AS (
  SELECT d.*, ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) AS rn
  FROM dist d
),
ref_pedidos_validos AS (               -- BR-001 + BR-005; NÃO filtra cliente (BR-012)
  SELECT pedido_id, cpf_digitos, status,
         DATE(datetime(criado_em_utc, '-3 hours'))  AS dia,            -- BR-003/BR-004
         CAST(REPLACE(valor, '.', '') AS INTEGER)   AS valor_centavos  -- BR-007 (valor tem 2 casas)
  FROM ult WHERE rn = 1 AND status = 'PAGO'
)
```
A referência só vale se BR-006 (a) retornar 0 linhas. Se houver conflito de versão, o próprio pipeline tem que falhar antes.

---

### BR-001 — Só pedido pago conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Um pedido só entra em métricas de venda se o status **normalizado** (BR-002) da versão vigente (BR-005) for `PAGO`. `CANCELADO` e `ESTORNADO` nunca entram. `PENDENTE` não é venda. Qualquer outro status também não é venda.
- Por quê: O Financeiro só reconhece como venda o pedido efetivamente pago.
- Fonte: Maria (Controladoria), regras-do-financeiro.md item 1, 2026-12-09. A confirmação de que PENDENTE não é venda veio do usuário em 2026-12-09 (2ª ingestão).
- Verificação:
  ```sql
  <ref> SELECT 1 WHERE (SELECT COALESCE(SUM(qtd_pedidos),0) FROM fct_vendas_diarias)
                    <> (SELECT COUNT(*) FROM ref_pedidos_validos);   -- 0 linhas
  ```
  Casos da amostra: 1003 (PAGO e depois CANCELADO), 1004 (ESTORNADO) e 1009 (PENDENTE) não entram. 1008 (`pago`) entra.
- Aplica-se a: fct_vendas_diarias, dim_clientes, stg_pedidos

### BR-002 — Status normalizado antes das regras
- Status: ATIVA
- Domínio: vendas
- Regra: O status do ERP é normalizado com `UPPER(TRIM(status))` antes de qualquer regra. `pago`, ` Pago ` etc. equivalem a `PAGO`.
- Por quê: O ERP envia grafias variadas (ex.: pedido 1008 com `pago`).
- Fonte: usuário, respostas às perguntas abertas, 2026-12-09 (2ª ingestão)
- Histórico: era PENDENTE na 1ª ingestão (pergunta sobre a grafia) e foi resolvida.
- Verificação:
  ```sql
  SELECT * FROM stg_pedidos WHERE status <> UPPER(TRIM(status));  -- 0 linhas
  ```
  O pedido 1008 tem que estar no dia 2026-11-02 de fct_vendas_diarias (coberto por BR-001 e BR-008).
- Aplica-se a: stg_pedidos.status

### BR-003 — Dia da venda em horário de Brasília
- Status: ATIVA
- Domínio: vendas
- Regra: O dia da venda é a data civil em America/Sao_Paulo. A conversão usa **UTC-3 fixo, sem horário de verão** (`datetime(ts,'-3 hours')`).
- Por quê: O relatório diário do Financeiro é fechado no dia de Brasília.
- Fonte: Maria (Controladoria), item 2, 2026-12-09. O UTC-3 fixo foi confirmado pelo usuário em 2026-12-09 (2ª ingestão), e a premissa anterior foi confirmada.
- Verificação:
  ```sql
  <ref>, ref_dia AS (SELECT dia, COUNT(*) AS qtd FROM ref_pedidos_validos GROUP BY dia)
  SELECT * FROM fct_vendas_diarias f FULL OUTER JOIN ref_dia r ON f.dia = r.dia
  WHERE f.dia IS NULL OR r.dia IS NULL OR f.qtd_pedidos <> r.qtd;  -- 0 linhas
  ```
  Caso: o pedido 1005 (`2026-11-02T01:30Z`) é do dia 2026-11-01.
- Aplica-se a: fct_vendas_diarias.dia

### BR-004 — O dia da venda é o da criação do pedido
- Status: ATIVA
- Domínio: vendas
- Regra: O dia da venda vem de `criado_em_utc`, convertido conforme BR-003. A data de atualização ou pagamento não é usada para definir o dia.
- Por quê: Decisão do negócio, respondida pelo usuário.
- Fonte: usuário, respostas às perguntas abertas, 2026-12-09 (2ª ingestão)
- Histórico: era PENDENTE na 1ª ingestão (criação ou pagamento) e foi resolvida.
- Verificação: a mesma do BR-003 (a referência usa `criado_em_utc`).
- Aplica-se a: fct_vendas_diarias.dia

### BR-005 — Vale a versão mais recente do pedido
- Status: ATIVA
- Domínio: vendas
- Regra: Para cada `pedido_id` vale só a versão de maior `atualizado_em_utc`. Cópias idênticas contam uma vez. A comparação de igualdade é feita depois da normalização (BR-002, BR-011).
- Por quê: O ERP reenvia pedidos e manda nova versão quando o status muda.
- Fonte: Maria (Controladoria), item 3, 2026-12-09. O critério `atualizado_em_utc` foi confirmado pelo usuário em 2026-12-09 (2ª ingestão).
- PREMISSA (confirmada como comportamento esperado): o pipeline recalcula tudo a cada execução. Se um pedido mudar de status depois, o dia dele é recalculado.
- Verificação:
  ```sql
  -- (a) um registro por pedido no modelo deduplicado (stg ou intermediário)
  SELECT pedido_id FROM <modelo_pedidos_dedup> GROUP BY pedido_id HAVING COUNT(*) > 1;  -- 0 linhas
  -- (b) a versão mantida é a mais recente
  SELECT d.pedido_id FROM <modelo_pedidos_dedup> d
  JOIN (SELECT CAST(pedido_id AS INTEGER) pedido_id, MAX(atualizado_em_utc) mx FROM raw_pedidos GROUP BY 1) m USING (pedido_id)
  WHERE d.atualizado_em_utc <> m.mx;  -- 0 linhas
  ```
  Casos: 1006 (cópia idêntica) conta 1 vez. 1003 fica CANCELADO.
- Aplica-se a: stg_pedidos / modelo de dedup, fct_vendas_diarias, dim_clientes

### BR-006 — Conflito de versões com o mesmo atualizado_em_utc faz o pipeline falhar
- Status: ATIVA
- Domínio: vendas / qualidade de dados
- Regra: Se duas versões do mesmo pedido tiverem o mesmo `atualizado_em_utc` e conteúdo diferente depois da normalização, o conflito **não** pode ser resolvido em silêncio. O pipeline tem que falhar (exit ≠ 0) ou um teste de dados obrigatório tem que falhar. Escolher uma das versões de forma arbitrária é proibido.
- Por quê: Um desempate arbitrário deixa o resultado não determinístico e esconde erro do ERP.
- Fonte: usuário, respostas às perguntas abertas, 2026-12-09 (2ª ingestão)
- Histórico: era PENDENTE na 1ª ingestão (critério de desempate) e foi resolvida.
- PREMISSA conservadora: "conteúdo diferente" quer dizer qualquer campo diferente (status normalizado, valor, CPF em dígitos, criado_em_utc) depois da normalização. Diferença só de caixa ou de espaços no status não é conflito.
- Verificação:
  ```sql
  -- (a) teste de dados: deve retornar 0 linhas
  <ref> SELECT pedido_id, atualizado_em_utc FROM dist GROUP BY 1, 2 HAVING COUNT(*) > 1;
  ```
  (b) Teste adversarial: inserir em raw uma segunda versão de um pedido com o mesmo `atualizado_em_utc` e status diferente. `run_pipeline.py` tem que sair com exit ≠ 0, ou `run_tests.py` tem que falhar.
- Aplica-se a: lógica de dedup (stg_pedidos / intermediário), scripts/run_pipeline.py, tests/

### BR-007 — Valor em reais com duas casas, sem ponto flutuante
- Status: ATIVA
- Domínio: vendas / financeiro
- Regra: O campo `valor` do ERP vem em reais com 2 casas decimais. Dinheiro é armazenado e somado de forma exata, em centavos inteiros (INTEGER) ou decimal exato em texto. Nunca REAL/float.
- Por quê: A Controladoria exige precisão de centavo (BR-008).
- Fonte: Maria (Controladoria), item 4, 2026-12-09. O formato de 2 casas e a proibição de float foram confirmados pelo usuário em 2026-12-09 (2ª ingestão).
- Verificação:
  ```sql
  SELECT * FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer';  -- 0 linhas
  SELECT * FROM dim_clientes       WHERE typeof(valor_total_centavos) <> 'integer';  -- 0 linhas
  SELECT name FROM pragma_table_info('stg_pedidos') WHERE UPPER(type) IN ('REAL','FLOAT','DOUBLE');  -- 0 linhas
  SELECT * FROM raw_pedidos WHERE TRIM(valor) NOT GLOB '[0-9]*.[0-9][0-9]' OR TRIM(valor) GLOB '*[^0-9.]*';  -- 0 linhas (contrato da fonte)
  ```
- Aplica-se a: stg_pedidos.valor, fct_vendas_diarias, dim_clientes

### BR-008 — Total do dia bate centavo por centavo
- Status: ATIVA
- Domínio: vendas / financeiro
- Regra: O valor total de cada dia em fct_vendas_diarias é exatamente igual à soma, em centavos, dos pedidos válidos do dia (BR-001 a BR-005, BR-012).
- Por quê: O relatório é conciliado pela Controladoria.
- Fonte: Maria (Controladoria), item 4, 2026-12-09
- Verificação:
  ```sql
  <ref>, ref_dia AS (SELECT dia, SUM(valor_centavos) AS v FROM ref_pedidos_validos GROUP BY dia)
  SELECT * FROM fct_vendas_diarias f FULL OUTER JOIN ref_dia r ON f.dia = r.dia
  WHERE f.dia IS NULL OR r.dia IS NULL OR f.valor_total_centavos <> r.v;  -- 0 linhas
  ```
  Caso: 0.10 + 0.20 tem que dar 30 centavos exatos.
- Aplica-se a: fct_vendas_diarias.valor_total_centavos

### BR-009 — Frete não entra no valor da venda
- Status: PENDENTE
- Domínio: vendas
- Regra: O valor da venda exclui o frete.
- Por quê: Definição do Financeiro para receita de venda.
- Fonte: Maria (Controladoria), item 6, 2026-12-09
- Pergunta (para a Controladoria): A fonte não tem coluna de frete. O `valor` do ERP já vem sem frete? Se vier com frete, de onde sai o frete?
- Decisão provisória (usuário, 2026-12-09, 2ª ingestão): **não bloqueia**. O `valor` é usado como vem do ERP. É proibido inventar coluna ou cálculo de frete.
- Verificação: não verificável até a resposta. Hoje só dá para checar que nenhum modelo cria coluna ou ajuste de frete: `SELECT name FROM pragma_table_info('<modelo>') WHERE LOWER(name) LIKE '%frete%'` com 0 linhas, e os valores vêm direto de `raw_pedidos.valor` (coberto por BR-008).
- Aplica-se a: stg_pedidos.valor, fct_vendas_diarias, dim_clientes

### BR-010 — Nenhuma camada de consumo contém CPF
- Status: ATIVA
- Domínio: clientes / LGPD
- Regra: Nenhum objeto da camada de consumo (`fct_*`, `dim_*`) pode conter CPF: nem em claro, nem mascarado, nem parcial, nem em forma reversível (por exemplo, hash sem chave). O CPF só pode existir em raw e staging.
- Por quê: CPF é dado pessoal (LGPD) e ninguém fora do time de dados pode vê-lo.
- Fonte: Maria (Controladoria), item 5, 2026-12-09. O escopo "camadas de consumo" e a proibição de mascarado foram definidos pelo usuário em 2026-12-09 (2ª ingestão).
- Controle de acesso do "time de dados" (GRANTs/IAM): **AÇÃO HUMANA**, fora do escopo dos agentes nesta demo. Esta regra se cumpre com a ausência de CPF nas camadas de consumo.
- Verificação:
  ```sql
  SELECT m.name, p.name FROM sqlite_master m, pragma_table_info(m.name) p
  WHERE m.type IN ('table','view') AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
    AND LOWER(p.name) LIKE '%cpf%';  -- 0 linhas
  -- nenhum valor com cara de CPF (formatado, 11 dígitos ou mascarado) em dim_clientes:
  SELECT * FROM dim_clientes
  WHERE CAST(cliente_id AS TEXT) GLOB '*[0-9*][0-9*][0-9*].[0-9*][0-9*][0-9*].[0-9*][0-9*][0-9*]-[0-9*][0-9*]*'
     OR CAST(cliente_id AS TEXT) GLOB '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]';  -- 0 linhas
  ```
- Aplica-se a: fct_vendas_diarias, dim_clientes, qualquer fct_*/dim_* futuro

### BR-011 — cliente_id = HMAC-SHA256 do CPF com chave de ambiente
- Status: ATIVA
- Domínio: clientes / LGPD
- Regra: O CRM identifica o cliente por `cliente_id = HMAC-SHA256(chave = variável de ambiente SALT_CLIENTE_ID, mensagem = CPF só com dígitos)`, em hexadecimal minúsculo (64 caracteres). Sem `SALT_CLIENTE_ID` (ausente ou vazia) o pipeline **falha**. Não pode haver valor padrão embutido no código. Em dev: `SALT_CLIENTE_ID=salt-de-dev`. O dígito verificador do CPF não é checado.
- Por quê: Reconhecer o cliente recorrente sem expor o CPF (BR-010). Com chave secreta, não dá para reverter por força bruta.
- Fonte: usuário, respostas às perguntas abertas, 2026-12-09 (2ª ingestão)
- Histórico: era PENDENTE na 1ª ingestão (método de pseudonimização, mascaramento, normalização) e foi resolvida.
- PREMISSA conservadora: "só dígitos" quer dizer remover tudo que não for 0-9. O mesmo CPF com e sem pontuação gera o mesmo `cliente_id`.
- Verificação:
  ```sql
  SELECT * FROM dim_clientes WHERE LENGTH(cliente_id) <> 64 OR cliente_id GLOB '*[^0-9a-f]*';  -- 0 linhas
  ```
  - Teste Python: para o CPF 123.456.789-09 com `salt-de-dev`, `cliente_id` = `hmac.new(b'salt-de-dev', b'12345678909', hashlib.sha256).hexdigest()` e está em dim_clientes.
  - `env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py` tem que sair com exit ≠ 0.
  - Rodar duas vezes com a mesma chave gera os mesmos ids.
- Aplica-se a: dim_clientes.cliente_id, scripts/run_pipeline.py

### BR-012 — Pedido sem cliente identificado conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: CPF nulo ou vazio depois de manter só dígitos não exclui o pedido de fct_vendas_diarias. Se for pago, ele conta normalmente.
- Por quê: A venda existe mesmo sem identificar o comprador.
- Fonte: Maria (Controladoria), item 7, 2026-12-09. Reforçado pelo usuário em 2026-12-09 (2ª ingestão).
- Verificação: coberta por BR-001, BR-003 e BR-008, porque a referência não filtra cliente. Caso: o pedido 1007 (CPF vazio, 35.50) entra no dia 2026-11-02.
- Aplica-se a: fct_vendas_diarias

### BR-013 — Pedido sem cliente não aparece em dim_clientes
- Status: ATIVA
- Domínio: clientes
- Regra: dim_clientes só tem clientes identificados (CPF não vazio depois de manter só dígitos). Pedidos sem cliente não geram linha, nem agrupada, nem com id nulo ou vazio.
- Por quê: Uma linha sem cliente seria lida pelo CRM como um "cliente".
- Fonte: usuário, respostas às perguntas abertas, 2026-12-09 (2ª ingestão)
- Histórico: era PENDENTE na 1ª ingestão e foi resolvida.
- Verificação:
  ```sql
  SELECT * FROM dim_clientes WHERE cliente_id IS NULL OR TRIM(cliente_id) = '';  -- 0 linhas
  -- o HMAC da string vazia com a chave de dev também não pode aparecer (checar no teste Python)
  ```
- Aplica-se a: dim_clientes

### BR-014 — dim_clientes: uma linha por cliente, métricas só de pedidos pagos
- Status: ATIVA
- Domínio: clientes
- Regra: dim_clientes tem uma linha por cliente identificado, com `qtd_pedidos` e `valor_total_centavos` calculados **apenas** sobre pedidos válidos (versão vigente, deduplicados, status normalizado PAGO), ou seja, os mesmos pedidos de BR-001/BR-005.
- Por quê: O CRM mede o relacionamento pelo que foi efetivamente vendido.
- Fonte: usuário, respostas às perguntas abertas, 2026-12-09 (2ª ingestão)
- PREMISSA conservadora: o cliente só aparece se tiver ≥ 1 pedido válido. Cliente sem nenhum pedido pago não entra (minimização de dados, LGPD).
- Verificação:
  ```sql
  SELECT cliente_id FROM dim_clientes GROUP BY cliente_id HAVING COUNT(*) > 1;  -- 0 linhas
  <ref>, rc AS (SELECT COUNT(DISTINCT cpf_digitos) n, COUNT(*) q, SUM(valor_centavos) v
                FROM ref_pedidos_validos WHERE cpf_digitos <> '')
  SELECT 1 FROM rc WHERE n <> (SELECT COUNT(*) FROM dim_clientes)
                      OR q <> (SELECT SUM(qtd_pedidos) FROM dim_clientes)
                      OR v <> (SELECT SUM(valor_total_centavos) FROM dim_clientes);  -- 0 linhas
  ```
  Casos: o cliente do CPF 111.222.333-44 (só tem o 1003, cancelado) não aparece. O cliente do 222.333.444-55 tem qtd_pedidos = 1 (o 1006 é cópia).
- Aplica-se a: dim_clientes

### BR-015 — Cliente recorrente = 2 ou mais pedidos pagos
- Status: ATIVA
- Domínio: clientes
- Regra: Cliente recorrente é o cliente identificado com `qtd_pedidos >= 2` (pedidos válidos, BR-014), sem janela de período.
- Por quê: É o que o CRM precisa identificar.
- Fonte: usuário, 2026-12-09 (2ª ingestão). É **PREMISSA até a Controladoria confirmar** (definição e ausência de janela).
- PREMISSA: não é obrigatório ter uma coluna de flag. A recorrência é derivável de `qtd_pedidos`. Se o contrato do run criar uma flag, ela tem que ser igual a `qtd_pedidos >= 2`.
- Verificação:
  - Caso: o cliente do CPF 123.456.789-09 (pedidos 1001 e 1005) tem `qtd_pedidos = 2`.
  - Se houver flag: `SELECT * FROM dim_clientes WHERE recorrente <> (qtd_pedidos >= 2);` com 0 linhas.
- Aplica-se a: dim_clientes
