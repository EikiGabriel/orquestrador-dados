# Regras de negócio

> Mantido **exclusivamente** pelo agente `regras-negocio`. Para adicionar, use `/regras <texto ou arquivo>`.
> Status: ATIVA | PENDENTE (há pergunta aberta) | SUBSTITUÍDA por BR-x.
>
> Convenções das verificações: dialeto SQLite (engine de dev). As verificações usam a CTE padrão `validos` abaixo.
> Nomes de colunas dos marts seguem o contrato do run (PREMISSA de nomes: `fct_vendas_diarias(dia, qtd_pedidos, valor_total_centavos)`, `dim_clientes(cliente_id, qtd_pedidos, valor_total_centavos)`). Se o contrato mudar um nome, ajuste a consulta, não a regra.
> `<base_vendas>` = tabela ou visão com uma linha por pedido válido, usada para montar o fct.
>
> ```sql
> -- CTE padrão "validos" (BR-001 + BR-003)
> WITH ult AS (
>   SELECT r.*, ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) AS rn
>   FROM raw_pedidos r
> ),
> validos AS (
>   SELECT * FROM ult WHERE rn = 1 AND UPPER(TRIM(status)) = 'PAGO'
> )
> ```
> "CPF só dígitos" nas verificações: `REPLACE(REPLACE(REPLACE(TRIM(cliente_cpf),'.',''),'-',''),' ','')` (válido sob a PREMISSA de BR-010 sobre caracteres do CPF).

---

### BR-001 — Só pedido PAGO conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: O status é normalizado (TRIM + maiúsculas) antes de aplicar qualquer regra. Um pedido só entra em métricas de venda se o status normalizado da sua versão vigente (BR-003) for PAGO. CANCELADO e ESTORNADO nunca entram. PENDENTE não é venda. Nenhum outro status é venda.
- Por quê: O financeiro só reconhece como venda o pedido efetivamente pago.
- Fonte: Maria (Controladoria), item 1, 2026-12-09; normalização e PENDENTE confirmados pelo usuário em 2026-12-09 (resposta a P1)
- Verificação:
  ```sql
  -- (a) nenhum pedido não-pago na base de vendas; deve retornar 0 linhas
  SELECT * FROM <base_vendas> WHERE UPPER(TRIM(status)) <> 'PAGO';
  -- (b) qtd_pedidos do fct = qtd de pedidos válidos; deve retornar 0 linhas
  <CTE validos>
  SELECT 1 WHERE (SELECT COALESCE(SUM(qtd_pedidos),0) FROM fct_vendas_diarias) <> (SELECT COUNT(*) FROM validos);
  ```
  Casos na amostra: 1008 (`pago`) entra; 1003 (última versão CANCELADO), 1004 (ESTORNADO) e 1009 (PENDENTE) ficam fora.
- Histórico: 2026-12-09, P1 respondida. A premissa de normalização virou regra.
- Aplica-se a: stg_pedidos.status, fct_vendas_diarias, dim_clientes (BR-010)

### BR-002 — Dia da venda é a data de criação no horário de Brasília
- Status: ATIVA (antes PENDENTE)
- Domínio: vendas
- Regra: O dia da venda é a data civil de `criado_em_utc` convertida para America/Sao_Paulo, tratado como UTC-3 fixo, sem horário de verão.
- Por quê: O relatório diário é lido no horário local. Agrupar em UTC joga vendas entre 21h e 23h59 (BRT) para o dia seguinte.
- Fonte: Maria (Controladoria), item 2, 2026-12-09; timestamp de referência e offset definidos pelo usuário em 2026-12-09 (resposta a P2)
- Verificação:
  ```sql
  -- cada pedido válido cai no dia BRT da sua criação; deve retornar 0 linhas
  <CTE validos>,
  esperado AS (SELECT DATE(criado_em_utc, '-3 hours') AS dia, COUNT(*) AS q FROM validos GROUP BY 1)
  SELECT * FROM (SELECT dia, q FROM esperado EXCEPT SELECT dia, qtd_pedidos FROM fct_vendas_diarias)
  UNION ALL
  SELECT * FROM (SELECT dia, qtd_pedidos FROM fct_vendas_diarias EXCEPT SELECT dia, q FROM esperado);
  ```
  Caso na amostra: o pedido 1005 (2026-11-02T01:30Z) pertence a 2026-11-01.
- Histórico: 2026-12-09, P2 respondida. Status PENDENTE → ATIVA.
- Aplica-se a: fct_vendas_diarias.dia, stg_pedidos.criado_em_utc

### BR-003 — Vale a versão mais recente do pedido; empate ambíguo falha
- Status: ATIVA
- Domínio: vendas
- Regra: Para cada `pedido_id`, vale só a versão de maior `atualizado_em_utc`. A versão é escolhida **antes** do filtro de status. Cópias idênticas contam uma vez. Se duas ou mais versões do mesmo pedido tiverem o mesmo `atualizado_em_utc` e conteúdo diferente, o caso não pode ser resolvido em silêncio: o pipeline falha ou um teste de dados falha.
- Por quê: Não contar o mesmo pedido duas vezes, refletir o estado atual do pedido e não escolher às cegas entre versões contraditórias.
- Fonte: Maria (Controladoria), item 3, 2026-12-09; regra de cópias e de empate definida pelo usuário em 2026-12-09 (resposta a P3)
- Verificação:
  ```sql
  -- (a) no máximo uma linha por pedido na base de vendas; deve retornar 0 linhas
  SELECT pedido_id FROM <base_vendas> GROUP BY pedido_id HAVING COUNT(*) > 1;
  -- (b) nenhum pedido contado cuja versão mais recente não é PAGO; deve retornar 0 linhas
  WITH ult AS (SELECT r.*, ROW_NUMBER() OVER (PARTITION BY pedido_id ORDER BY atualizado_em_utc DESC) rn FROM raw_pedidos r)
  SELECT b.pedido_id FROM <base_vendas> b JOIN ult u ON u.pedido_id = b.pedido_id AND u.rn = 1
  WHERE UPPER(TRIM(u.status)) <> 'PAGO';
  -- (c) empate ambíguo: deve retornar 0 linhas; se retornar, o pipeline/teste FALHA
  SELECT pedido_id, atualizado_em_utc FROM raw_pedidos
  GROUP BY pedido_id, atualizado_em_utc
  HAVING COUNT(DISTINCT COALESCE(cliente_cpf,'<null>') || '|' || COALESCE(status,'<null>') || '|' ||
                        COALESCE(valor,'<null>') || '|' || COALESCE(criado_em_utc,'<null>')) > 1;
  ```
  Casos na amostra: 1006 (cópia idêntica) conta 1 vez; 1003 (PAGO → CANCELADO) não conta. Teste adversarial esperado: inserir duas versões com o mesmo `atualizado_em_utc` e status diferente e confirmar que (c) acusa.
- PREMISSA (conservadora): "conteúdo diferente" compara as colunas exatamente como chegam do ERP, sem normalizar. Exemplo: `PAGO` e `pago` no mesmo `atualizado_em_utc` contam como empate ambíguo e falham.
- Histórico: 2026-12-09, P3 respondida. Antes não havia regra para empate.
- Aplica-se a: stg_pedidos (ou modelo de deduplicação), fct_vendas_diarias, dim_clientes, tests/

### BR-004 — Dinheiro exato em reais com duas casas
- Status: ATIVA
- Domínio: vendas / financeiro
- Regra: Valores monetários são em reais (BRL), com duas casas decimais, e representados de forma exata (centavos inteiros ou decimal exato), nunca em ponto flutuante.
- Por quê: O fechamento é centavo por centavo; ponto flutuante introduz erro de arredondamento.
- Fonte: Maria (Controladoria), item 4, 2026-12-09; usuário em 2026-12-09 (resposta a P4); convenção de tipos em .squad/project.md
- Fato da fonte (informado pelo usuário): o campo `valor` do ERP vem com 2 casas decimais.
- Verificação:
  ```sql
  -- (a) totais armazenados como inteiro (centavos); deve retornar 0 linhas
  SELECT * FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer';
  SELECT * FROM dim_clientes       WHERE typeof(valor_total_centavos) <> 'integer';
  -- (b) a origem respeita o fato de 2 casas; deve retornar 0 linhas, senão o teste de dados FALHA
  SELECT * FROM raw_pedidos
  WHERE valor IS NULL OR TRIM(valor) = ''
     OR (instr(valor, '.') > 0 AND length(valor) - instr(valor, '.') <> 2)
     OR TRIM(valor) GLOB '*[^0-9.]*';
  ```
- PREMISSA (conservadora): `valor` fora do formato informado (mais ou menos de 2 casas, vazio ou não numérico) não é arredondado nem corrigido; o teste de dados (b) falha.
- Histórico: 2026-12-09, P4 fechada com o fato da fonte mais a premissa conservadora.
- Aplica-se a: stg_pedidos.valor, fct_vendas_diarias.valor_total_centavos, dim_clientes.valor_total_centavos

### BR-005 — Total do dia bate centavo por centavo com a soma dos pedidos válidos
- Status: ATIVA
- Domínio: vendas / financeiro
- Regra: Para cada dia (BR-002), o valor total publicado é exatamente igual (diferença de zero centavo) à soma de `valor`, como vem do ERP, dos pedidos válidos daquele dia (BR-001 + BR-003 + BR-009).
- Por quê: O financeiro concilia o relatório; qualquer diferença invalida o fechamento.
- Fonte: Maria (Controladoria), item 4, 2026-12-09; "valor usado como vem do ERP" definido pelo usuário em 2026-12-09
- Verificação:
  ```sql
  -- deve retornar 0 linhas
  <CTE validos>,
  esperado AS (
    SELECT DATE(criado_em_utc, '-3 hours') AS dia, COUNT(*) AS q,
           SUM(CAST(ROUND(CAST(valor AS REAL) * 100) AS INTEGER)) AS c
    FROM validos GROUP BY 1
  )
  SELECT * FROM (SELECT dia, q, c FROM esperado EXCEPT SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias)
  UNION ALL
  SELECT * FROM (SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias EXCEPT SELECT dia, q, c FROM esperado);
  ```
  (A conversão por REAL×100 com ROUND é exata para entradas com 2 casas, garantidas por BR-004(b).)
- Dependência: BR-008 (frete) continua PENDENTE, mas **não bloqueia** esta regra. A conciliação fecha sobre `valor` como vem do ERP. Se a Controladoria disser que `valor` inclui frete, esta verificação muda.
- Aplica-se a: fct_vendas_diarias

### BR-006 — CPF fora das camadas de consumo
- Status: ATIVA
- Domínio: clientes / LGPD
- Regra: CPF é dado pessoal. Nenhuma camada de consumo (`fct_*`, `dim_*`) pode conter CPF, nem em claro nem em forma reversível sem a chave (ver BR-007). A restrição de quem acessa raw e staging (grupo do "time de dados", GRANTs/IAM) é **AÇÃO HUMANA** e fica fora do escopo verificável desta demo.
- Por quê: Proteção de dado pessoal (LGPD). Ninguém fora do time de dados pode ver CPF.
- Fonte: Maria (Controladoria), item 5, 2026-12-09; escopo (fct_*/dim_*) e IAM como ação humana definidos pelo usuário em 2026-12-09 (resposta a P5)
- Verificação:
  ```sql
  -- (a) nenhuma coluna com nome de CPF em fct_*/dim_*; deve retornar 0 linhas
  SELECT m.name AS tabela, p.name AS coluna
  FROM sqlite_master m, pragma_table_info(m.name) p
  WHERE m.type IN ('table','view') AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
    AND lower(p.name) LIKE '%cpf%';
  -- (b) nenhum valor com formato de CPF (com ou sem máscara) em dim_clientes; deve retornar 0 linhas
  SELECT * FROM dim_clientes
  WHERE cliente_id GLOB '[0-9][0-9][0-9].[0-9][0-9][0-9].[0-9][0-9][0-9]-[0-9][0-9]'
     OR cliente_id GLOB '[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]';
  ```
  (c) GRANTs/IAM: AÇÃO HUMANA, não verificável pelo squad.
- PREMISSA (conservadora): a checagem (b) também vale para qualquer coluna de texto de tabelas `fct_*`/`dim_*` criadas no futuro.
- Histórico: 2026-12-09, P5 respondida. Escopo verificável restrito a fct_*/dim_*; IAM passou a ser ação humana.
- Aplica-se a: dim_clientes, fct_vendas_diarias, qualquer fct_*/dim_*

### BR-007 — cliente_id do CRM = HMAC-SHA256 do CPF com SALT_CLIENTE_ID
- Status: ATIVA
- Domínio: clientes / CRM
- Regra: O CRM identifica o cliente por `cliente_id` = HMAC-SHA256 com chave = variável de ambiente `SALT_CLIENTE_ID` e mensagem = CPF só com dígitos, em hexadecimal minúsculo (64 caracteres). Se `SALT_CLIENTE_ID` não estiver definida, o pipeline falha. Em dev: `SALT_CLIENTE_ID=salt-de-dev`, passada no ambiente.
- Por quê: Permitir que o CRM reconheça o cliente recorrente sem acesso ao CPF (BR-006). A chave impede reverter o identificador por força bruta.
- Fonte: Maria (Controladoria), item 5, 2026-12-09; algoritmo, chave e comportamento sem chave definidos pelo usuário em 2026-12-09 (resposta a P6)
- Verificação:
  ```sql
  -- (a) formato: 64 caracteres hex minúsculos; deve retornar 0 linhas
  SELECT * FROM dim_clientes WHERE cliente_id IS NULL OR length(cliente_id) <> 64 OR cliente_id GLOB '*[^0-9a-f]*';
  ```
  (b) Valor (não é possível em SQLite): script Python que, para cada CPF só com dígitos da origem, calcula `hmac.new(b"salt-de-dev", cpf.encode(), hashlib.sha256).hexdigest()` e confere que o resultado existe em `dim_clientes.cliente_id`. Deve haver 0 divergências.
  (c) Sem chave: `env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py` deve sair com exit ≠ 0.
  (d) Estabilidade: duas execuções com a mesma chave produzem o mesmo `cliente_id` (gate data.idempotencia).
- PREMISSA (conservadora): o valor `salt-de-dev` não fica como default no código. Ele só é passado pelo ambiente no comando de execução, e a ausência da variável sempre falha.
- Histórico: 2026-12-09, P6 respondida. A premissa "HMAC com chave secreta" virou regra com algoritmo e formato definidos.
- Aplica-se a: dim_clientes.cliente_id, scripts/run_pipeline.py

### BR-008 — Frete não entra no valor da venda
- Status: PENDENTE
- Domínio: vendas / financeiro
- Regra: O valor da venda exclui o frete. Até a Controladoria responder, não se cria coluna de frete e `valor` é usado como vem do ERP.
- Por quê: Decisão do financeiro.
- Fonte: Maria (Controladoria), item 6, 2026-12-09; instrução provisória do usuário em 2026-12-09
- Verificação: Não testável hoje: a origem não tem coluna de frete. Teste provisório: nenhum modelo cria ou subtrai frete:
  ```sql
  -- deve retornar 0 linhas
  SELECT m.name, p.name FROM sqlite_master m, pragma_table_info(m.name) p
  WHERE m.type IN ('table','view') AND lower(p.name) LIKE '%frete%';
  ```
- Pergunta aberta (para a Controladoria; **não bloqueia** a implementação): P8.
- Aplica-se a: stg_pedidos.valor, fct_vendas_diarias, dim_clientes

### BR-009 — Pedido sem cliente identificado conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Pedidos válidos sem cliente identificado (CPF nulo ou vazio depois de manter só dígitos) entram normalmente em `fct_vendas_diarias`. Eles **não** aparecem em `dim_clientes` (BR-010).
- Por quê: A venda aconteceu independentemente do cadastro do cliente.
- Fonte: Maria (Controladoria), item 7, 2026-12-09; ausência em dim_clientes definida pelo usuário em 2026-12-09 (resposta a P9)
- Verificação:
  ```sql
  -- (a) nenhum pedido válido sem cliente fora da base do fct; deve retornar 0 linhas
  <CTE validos>
  SELECT v.pedido_id FROM validos v
  WHERE COALESCE(REPLACE(REPLACE(REPLACE(TRIM(v.cliente_cpf),'.',''),'-',''),' ',''), '') = ''
    AND v.pedido_id NOT IN (SELECT pedido_id FROM <base_vendas>);
  -- (b) nenhuma linha sem cliente em dim_clientes; deve retornar 0 linhas
  SELECT * FROM dim_clientes WHERE cliente_id IS NULL OR cliente_id = '';
  ```
  Caso na amostra: o pedido 1007 (CPF vazio, 35,50) entra em 2026-11-02 BRT e não aparece em dim_clientes. Também coberto por BR-005.
- Histórico: 2026-12-09, P9 respondida.
- Aplica-se a: fct_vendas_diarias, dim_clientes

### BR-010 — Conteúdo de dim_clientes
- Status: ATIVA (nova, 2026-12-09)
- Domínio: clientes / CRM
- Regra: `dim_clientes` tem uma linha por cliente identificado (CPF não vazio depois de manter só dígitos; o dígito verificador não é checado), com `cliente_id` (BR-007), a quantidade de pedidos e o valor total. Quantidade e valor contam apenas pedidos pagos, na última versão e deduplicados (BR-001 + BR-003), em dinheiro exato (BR-004). Cliente recorrente = cliente com 2 ou mais pedidos pagos, sem janela de período.
- Por quê: Dar ao CRM a visão de cliente e de recorrência sem CPF.
- Fonte: usuário em 2026-12-09 (respostas a P7 e P9). A definição de "cliente recorrente" é PREMISSA até a Controladoria confirmar.
- Verificação:
  ```sql
  -- (a) uma linha por cliente; deve retornar 0 linhas
  SELECT cliente_id FROM dim_clientes GROUP BY cliente_id HAVING COUNT(*) > 1;
  -- (b) totais batem com os pedidos válidos identificados; deve retornar 0 linhas
  <CTE validos>,
  ident AS (SELECT * FROM validos
            WHERE COALESCE(REPLACE(REPLACE(REPLACE(TRIM(cliente_cpf),'.',''),'-',''),' ',''),'') <> '')
  SELECT 1 WHERE
       (SELECT COUNT(DISTINCT REPLACE(REPLACE(REPLACE(TRIM(cliente_cpf),'.',''),'-',''),' ','')) FROM ident)
         <> (SELECT COUNT(*) FROM dim_clientes)
    OR (SELECT COUNT(*) FROM ident) <> (SELECT COALESCE(SUM(qtd_pedidos),0) FROM dim_clientes)
    OR (SELECT COALESCE(SUM(CAST(ROUND(CAST(valor AS REAL)*100) AS INTEGER)),0) FROM ident)
         <> (SELECT COALESCE(SUM(valor_total_centavos),0) FROM dim_clientes);
  -- (c) a origem só tem dígitos, '.', '-' e espaço no CPF; deve retornar 0 linhas, senão o teste FALHA
  SELECT * FROM raw_pedidos WHERE TRIM(COALESCE(cliente_cpf,'')) GLOB '*[^0-9. -]*';
  ```
  A correspondência linha a linha por cliente usa o script HMAC de BR-007(b). Casos na amostra: o CPF 123.456.789-09 tem 2 pedidos pagos (1001, 1005), portanto é recorrente; 1003 (cancelado) não soma para 111.222.333-44; 1006 conta 1 vez.
- PREMISSA (aguarda a Controladoria): cliente recorrente = 2 ou mais pedidos pagos, sem janela de período.
- PREMISSA (conservadora): só aparecem clientes com pelo menos 1 pedido pago. Clientes que só têm pedidos não pagos não ganham linha (menor exposição de dado pessoal; o enunciado conta "apenas pedidos pagos").
- PREMISSA (conservadora): CPF com caracteres além de dígitos, '.', '-' e espaço não é limpo em silêncio; o teste (c) falha.
- PREMISSA: se houver coluna de recorrência, ela é derivada (`qtd_pedidos >= 2`); não é obrigatória.
- Aplica-se a: dim_clientes
