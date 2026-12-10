# Regras de negócio

> Mantido **exclusivamente** pelo agente `regras-negocio`. Para adicionar, use `/regras <texto ou arquivo>`.
> Status: ATIVA | PENDENTE (há pergunta aberta) | PREMISSA (adotada provisoriamente, aguardando confirmação do negócio) | SUBSTITUÍDA por BR-x.

> Convenção das verificações: as consultas usam o dialeto SQLite (engine de dev) e recalculam o esperado a partir de `raw_pedidos`
> (CSV do ERP). Os CTEs abaixo são reutilizados por várias regras:
>
> ```sql
> WITH norm AS (                                   -- BR-009, BR-004, BR-006
>   SELECT pedido_id,
>          UPPER(TRIM(status))                                   AS status,
>          CAST(ROUND(CAST(valor AS REAL) * 100) AS INTEGER)     AS valor_centavos, -- só no teste; o modelo deve converter de forma exata
>          REPLACE(REPLACE(REPLACE(TRIM(COALESCE(cliente_cpf,'')),'.',''),'-',''),' ','') AS cpf_digitos,
>          criado_em_utc, atualizado_em_utc
>   FROM raw_pedidos
> ),
> ultima_versao AS (                               -- BR-003
>   SELECT DISTINCT pedido_id, status, valor_centavos, cpf_digitos, criado_em_utc, atualizado_em_utc
>   FROM norm n
>   WHERE atualizado_em_utc = (SELECT MAX(atualizado_em_utc) FROM norm m WHERE m.pedido_id = n.pedido_id)
> ),
> pagos AS (SELECT *, DATE(datetime(criado_em_utc, '-3 hours')) AS dia FROM ultima_versao WHERE status = 'PAGO')
> ```
> `ultima_versao` só tem uma linha por pedido se BR-012 for respeitada (empate com conteúdo diferente = falha).
> Nota (2026-12-09, AUDITAR run 20261209-200733): o `REPLACE` de `cpf_digitos` acima é simplificado e só remove `.`, `-` e espaço.
> BR-006 manda remover **todo** caractere fora de 0-9. Testes reais devem usar essa forma completa, como faz `tests/assert_cliente_id_hmac.sql` com uma CTE recursiva.

---

### BR-001 — Só pedido pago conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Um pedido só entra em métricas de venda (quantidade e valor) se seu status **normalizado** (BR-009), **na versão mais recente do pedido** (BR-003), for `PAGO`. CANCELADO e ESTORNADO nunca entram. PENDENTE não é venda. Nenhum outro status entra.
- Por quê: O Financeiro só reconhece como venda o pedido efetivamente pago.
- Fonte: Maria (Controladoria), `regras-do-financeiro.md` item 1, 2026-12-09. Confirmação de PENDENTE pelo usuário, 2026-12-09 (rodada 2).
- Verificação: (0 linhas)
  ```sql
  WITH ... -- CTEs comuns
  , esperado AS (SELECT dia, COUNT(*) AS qtd FROM pagos GROUP BY dia)
  SELECT * FROM esperado e FULL OUTER JOIN fct_vendas_diarias f ON f.dia = e.dia
  WHERE COALESCE(e.qtd,0) <> COALESCE(f.qtd_pedidos,0);
  ```
  Casos obrigatórios com a amostra de dev: 1003 (PAGO e depois CANCELADO) fora; 1004 (ESTORNADO) fora; 1009 (PENDENTE) fora; 1008 (`pago`) dentro.
- Aplica-se a: fct_vendas_diarias (qtd_pedidos, valor_total_centavos), dim_clientes (qtd_pedidos, valor_total_centavos), stg_pedidos.status

### BR-002 — Dia da venda = data de criação no horário de Brasília
- Status: ATIVA (era PENDENTE; resolvida em 2026-12-09, rodada 2)
- Domínio: vendas
- Regra: O dia da venda é `DATE(criado_em_utc convertido para America/Sao_Paulo)`, com deslocamento **fixo de UTC-3** e sem horário de verão. Não se usa `atualizado_em_utc` para definir o dia.
- Por quê: O relatório diário do Financeiro é fechado no horário de Brasília, pela data de criação do pedido.
- Fonte: Maria (Controladoria), item 2. Instante (criação) e deslocamento fixo definidos pelo usuário, 2026-12-09.
- Verificação: (0 linhas) a verificação de BR-001/BR-004 já agrupa por `DATE(datetime(criado_em_utc,'-3 hours'))`. Se houver modelo de pedidos válidos com coluna `dia`:
  `SELECT * FROM <pedidos_validos> v JOIN raw_pedidos r USING (pedido_id) WHERE v.dia <> DATE(datetime(r.criado_em_utc,'-3 hours'));`
  Caso obrigatório: pedido 1005, `criado_em_utc = 2026-11-02T01:30:00Z`, cai em **2026-11-01**.
- Aplica-se a: fct_vendas_diarias.dia

### BR-003 — Vale a versão mais recente do pedido
- Status: ATIVA
- Domínio: vendas
- Regra: Para cada `pedido_id` vale apenas a versão de maior `atualizado_em_utc`. Cópias idênticas contam uma vez. Cada pedido conta no máximo uma vez em qualquer métrica. Empates com conteúdo diferente são tratados por BR-012.
- Por quê: O ERP reenvia pedidos e manda nova versão quando o status muda. Isso evita dupla contagem e garante o status atual.
- Fonte: Maria (Controladoria), item 3. Detalhe de cópias idênticas dado pelo usuário, 2026-12-09.
- Verificação: (0 linhas) `SELECT pedido_id FROM <pedidos_validos> GROUP BY pedido_id HAVING COUNT(*) > 1;`
  e (0 linhas) `SELECT v.pedido_id FROM <pedidos_validos> v JOIN raw_pedidos r ON r.pedido_id = v.pedido_id AND r.atualizado_em_utc > v.atualizado_em_utc;`
  Caso obrigatório: 1006 (duas linhas idênticas) conta 1 vez, com 120,00.
- Aplica-se a: stg_pedidos ou modelo deduplicado, fct_vendas_diarias, dim_clientes

### BR-004 — Dinheiro exato, total bate centavo por centavo
- Status: ATIVA
- Domínio: vendas / financeiro
- Regra: O campo `valor` do ERP vem em reais com 2 casas decimais. Todo valor monetário é representado de forma exata (centavos inteiros ou decimal exato), **nunca em float/REAL**, em nenhuma etapa: nem na staging, nem em cálculo intermediário. O total de cada dia é exatamente igual à soma dos valores dos pedidos válidos do dia (BR-001, BR-002, BR-003).
- Por quê: Conciliação contábil do Financeiro, onde nem um centavo de diferença é aceito.
- Fonte: Maria (Controladoria), item 4. Formato de 2 casas e "nunca float" confirmados pelo usuário, 2026-12-09.
- Verificação: (0 linhas)
  ```sql
  WITH ... , esperado AS (SELECT dia, SUM(valor_centavos) AS c FROM pagos GROUP BY dia)
  SELECT * FROM esperado e FULL OUTER JOIN fct_vendas_diarias f ON f.dia = e.dia
  WHERE COALESCE(e.c,0) <> COALESCE(f.valor_total_centavos,0);
  ```
  (0 linhas) `SELECT * FROM fct_vendas_diarias WHERE typeof(valor_total_centavos) <> 'integer';` (o mesmo vale para dim_clientes).
  Revisão de código: nenhum `CAST(... AS REAL)` ou `float()` aplicado a valor em sql/ e scripts/.
  Caso obrigatório: 0.10 + 0.20 = exatamente 30 centavos.
- Aplica-se a: stg_pedidos.valor, fct_vendas_diarias.valor_total_centavos, dim_clientes.valor_total_centavos

### BR-005 — Camadas de consumo não contêm CPF
- Status: ATIVA
- Domínio: clientes / LGPD
- Regra: Nenhuma tabela ou view de consumo (`fct_*`, `dim_*`) pode conter CPF, nem em claro, nem com outra formatação, nem com hash sem segredo. O CPF só pode existir em `raw_*` e `stg_*` (camadas do time de dados). O controle de acesso (GRANTs/IAM do grupo "time de dados") é **ação humana** e fica fora do escopo dos agentes nesta demo.
- Por quê: LGPD e pedido explícito da Controladoria. O CRM usa `cliente_id` (BR-006).
- Fonte: Maria (Controladoria), item 5. Escopo "camadas de consumo" e IAM como ação humana definidos pelo usuário, 2026-12-09.
- Verificação: (0 linhas) nenhuma coluna com "cpf" no nome em fct_/dim_:
  ```sql
  SELECT m.name, p.name FROM sqlite_master m, pragma_table_info(m.name) p
  WHERE m.type IN ('table','view') AND (m.name LIKE 'fct\_%' ESCAPE '\' OR m.name LIKE 'dim\_%' ESCAPE '\')
    AND lower(p.name) LIKE '%cpf%';
  ```
  (0 linhas) nenhum valor de dim_clientes igual a um CPF do raw, com ou sem pontuação:
  `SELECT * FROM dim_clientes d JOIN raw_pedidos r ON d.cliente_id IN (r.cliente_cpf, REPLACE(REPLACE(r.cliente_cpf,'.',''),'-',''));`
- Aplica-se a: fct_vendas_diarias, dim_clientes, qualquer fct_*/dim_* futuro

### BR-006 — cliente_id do CRM = HMAC-SHA256 do CPF
- Status: ATIVA (era PENDENTE; resolvida em 2026-12-09, rodada 2)
- Domínio: clientes
- Regra: O CRM identifica o cliente por `cliente_id = HMAC-SHA256(chave = valor da variável de ambiente SALT_CLIENTE_ID, mensagem = CPF só com dígitos)`, em **hexadecimal minúsculo** (64 caracteres). "CPF só com dígitos" significa remover todo caractere que não seja de 0 a 9. Não se valida dígito verificador.
- Por quê: Permite reconhecer o cliente recorrente sem expor o CPF (BR-005). Sem a chave, o hash não pode ser revertido por força bruta.
- Fonte: usuário, 2026-12-09 (rodada 2)
- Verificação: teste em Python, pois o SQLite não tem HMAC. Para cada CPF identificado em raw_pedidos, `hmac.new(os.environ['SALT_CLIENTE_ID'].encode(), digitos.encode(), hashlib.sha256).hexdigest()` tem de existir em `dim_clientes.cliente_id`. Também (0 linhas) `SELECT * FROM dim_clientes WHERE cliente_id NOT GLOB '[0-9a-f]*' OR length(cliente_id) <> 64 OR cliente_id GLOB '*[^0-9a-f]*';`
  Caso obrigatório: "123.456.789-09" (1001 e 1005) gera um único cliente_id.
- Aplica-se a: dim_clientes.cliente_id, scripts/run_pipeline.py (onde o HMAC for calculado)

### BR-007 — Frete não entra no valor da venda
- Status: PENDENTE
- Domínio: vendas / financeiro
- Regra: O valor da venda exclui o frete. **Até a resposta**, o `valor` é usado como vem do ERP. Não se cria nem se presume coluna de frete.
- Por quê: Definição de receita de venda do Financeiro.
- Fonte: Maria (Controladoria), item 6. Instrução "usar como vem" do usuário, 2026-12-09.
- Pergunta aberta (para a Controladoria): o `valor` do CSV já vem sem frete? Se não, de onde vem o frete? A confirmação é AÇÃO HUMANA e não bloqueia a aprovação (política do humano, item 7, 02-plano.md:65).
- Verificação: não é verificável com os dados atuais (não existe coluna de frete). Para o comportamento provisório: (0 linhas) o total do dia é igual à soma de `valor` como veio (coberto pela verificação de BR-004).
- Aplica-se a: raw_pedidos.valor, fct_vendas_diarias.valor_total_centavos, dim_clientes.valor_total_centavos

### BR-008 — Pedido sem cliente identificado conta como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Um pedido sem cliente identificado (CPF vazio ou nulo depois de manter só os dígitos) entra normalmente em `fct_vendas_diarias` se atender BR-001 e BR-003. Ele **não aparece** em `dim_clientes` (BR-010).
- Por quê: A venda aconteceu. A identificação do cliente não muda o reconhecimento da receita.
- Fonte: Maria (Controladoria), item 7. Exclusão da dim_clientes definida pelo usuário, 2026-12-09.
- Verificação: coberta pela verificação de BR-001/BR-004, já que `pagos` inclui pedidos sem CPF. Caso obrigatório: 1007 (sem CPF, PAGO, 35,50) entra no total de 2026-11-02 e não gera linha em dim_clientes. (0 linhas) `SELECT * FROM dim_clientes WHERE cliente_id IS NULL OR cliente_id = '';`
- Aplica-se a: fct_vendas_diarias, dim_clientes

### BR-009 — Normalização do status antes das regras
- Status: ATIVA (era PENDENTE; confirmada pelo usuário em 2026-12-09)
- Domínio: vendas
- Regra: O status é normalizado com `UPPER(TRIM(status))` antes de qualquer regra. Assim, `pago` e ` Pago ` equivalem a `PAGO`.
- Por quê: O ERP envia grafias inconsistentes (ex.: pedido 1008 com `pago`).
- Fonte: observação nos dados, confirmada pelo usuário em 2026-12-09
- Verificação: (0 linhas) `SELECT * FROM stg_pedidos WHERE status <> UPPER(TRIM(status));` Caso obrigatório: 1008 (`pago`, 10,00) entra no total de 2026-11-02.
- Aplica-se a: stg_pedidos.status

### BR-010 — Grão e métricas da dim_clientes
- Status: ATIVA
- Domínio: clientes
- Regra: `dim_clientes` tem **uma linha por cliente identificado** (`cliente_id`, conforme BR-006). Cliente identificado é aquele cujo CPF, depois de manter só os dígitos, não é vazio. A tabela traz a quantidade de pedidos e o valor total **apenas de pedidos pagos** (BR-001), na última versão e deduplicados (BR-003), com valor exato (BR-004). Cliente cujos pedidos não estão pagos não entra na tabela (ver premissa PR-3).
- Por quê: Insumo do CRM para identificar clientes e recorrência.
- Fonte: usuário, 2026-12-09 (rodada 2)
- Verificação: (0 linhas) `SELECT cliente_id FROM dim_clientes GROUP BY cliente_id HAVING COUNT(*) > 1;`
  Teste em Python que recalcula, a partir de `pagos` (CTE comum) com `cpf_digitos <> ''`, `COUNT(*)` e `SUM(valor_centavos)` por HMAC(cpf_digitos) e compara com dim_clientes, exigindo diferença zero.
  Casos obrigatórios na amostra: o cliente de 123.456.789-09 tem 2 pedidos e 6989 centavos; 111.222.333-44 (1003 cancelado) e 555.666.777-88 (estornado) não aparecem; 1006 conta 1 vez.
- Aplica-se a: dim_clientes

### BR-011 — Cliente recorrente = 2 ou mais pedidos pagos
- Status: PREMISSA (até a Controladoria confirmar)
- Domínio: clientes
- Regra: Cliente recorrente é o cliente identificado com **2 ou mais pedidos pagos** (contagem de BR-010), sem janela de período.
- Por quê: Necessidade do CRM. A definição foi dada pelo usuário como provisória.
- Fonte: usuário, 2026-12-09 (rodada 2), marcada explicitamente como PREMISSA. A confirmação com a Controladoria é AÇÃO HUMANA e não bloqueia a aprovação (política do humano, item 7, 02-plano.md:65).
- Verificação: se existir a coluna de recorrência, (0 linhas) `SELECT * FROM dim_clientes WHERE cliente_recorrente <> (qtd_pedidos >= 2);`
- Aplica-se a: dim_clientes

### BR-012 — Versões empatadas com conteúdo diferente falham o pipeline
- Status: ATIVA
- Domínio: vendas / qualidade de dados
- Regra: Se um mesmo `pedido_id` tiver duas ou mais versões com o mesmo `atualizado_em_utc` e conteúdo normalizado diferente (PR-1), o caso **não** pode ser resolvido em silêncio. Vale para **qualquer** `atualizado_em_utc`, não só para o maior (leitura ESTRITA). O pipeline falha antes de publicar e aponta o `pedido_id`; um teste de dados obrigatório também falha. Cópias idênticas ou equivalentes depois da normalização não são conflito (BR-003, PR-1).
- Por quê: Não há critério de negócio para escolher entre as versões. Escolher uma em silêncio pode publicar valor ou status errado. Um empate numa versão antiga também mostra que a fonte não é confiável.
- Fonte: usuário, 2026-12-09 (rodada 2): "Duas versões com o mesmo atualizado_em_utc e conteúdo diferente NÃO podem ser resolvidas em silêncio". Leitura ESTRITA definida por decisão do líder, que segue o texto do usuário (02-plano.md, "Decisões do líder", 2026-12-09). Texto ajustado em 2026-12-10 pelo ticket REV-005: o "(o maior)" foi retirado.
- Verificação: (0 linhas; qualquer linha significa falha)
  ```sql
  WITH norm AS (...)
  SELECT pedido_id, atualizado_em_utc FROM norm
  GROUP BY pedido_id, atualizado_em_utc
  HAVING COUNT(DISTINCT status || '|' || valor_centavos || '|' || cpf_digitos || '|' || criado_em_utc) > 1;
  ```
  (Comparação feita após a normalização; ver PR-1.) Um teste adversarial deve injetar um empate conflitante e provar que o pipeline ou o teste falha.
- Aplica-se a: raw_pedidos → stg_pedidos, tests/

### BR-013 — Sem SALT_CLIENTE_ID o pipeline falha
- Status: ATIVA
- Domínio: clientes / segurança
- Regra: Se a variável de ambiente `SALT_CLIENTE_ID` estiver ausente ou vazia, o pipeline falha (exit diferente de 0) antes de publicar `dim_clientes`. Não existe valor padrão embutido no código. Em dev, usa-se `env SALT_CLIENTE_ID=salt-de-dev`. Esse valor só se aplica ao dev e não pode ser usado como fallback.
- Por quê: Um salt padrão ou vazio tornaria o cliente_id reversível ou instável.
- Fonte: usuário, 2026-12-09 (rodada 2)
- Verificação: `env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py` termina com exit diferente de 0; `SALT_CLIENTE_ID= python3 scripts/run_pipeline.py` também. Revisão de código: a string `salt-de-dev` não aparece em sql/ nem em scripts/ (gitleaks/grep).
- Aplica-se a: scripts/run_pipeline.py, dim_clientes

---

## Premissas registradas (rodada 2, 2026-12-09)
> Adotadas de forma conservadora, conforme a instrução do usuário ("qualquer outra dúvida: PREMISSA conservadora"). Devem ser confirmadas.

- PR-1 (BR-012): o conteúdo das versões é comparado **depois** da normalização (status com UPPER/TRIM, valor em centavos, CPF só com dígitos, criado_em_utc). Diferenças só de grafia que o negócio já declarou equivalentes não são conflito. Qualquer outra diferença falha.
- PR-2 (BR-004): se `valor` vier com mais de 2 casas decimais, vazio ou não numérico, o pipeline ou um teste deve falhar. Não se arredonda nem se descarta em silêncio.
- PR-3 (BR-010): um cliente sem nenhum pedido pago não aparece em dim_clientes, porque a tabela mostra só métricas de pedidos pagos e não haveria linha com qtd 0.
- PR-4 (BR-006): o HMAC usa os dígitos exatamente como vieram, sem completar zeros à esquerda e sem validar tamanho ou dígito verificador.
- PR-5 (BR-001/BR-004): dias sem nenhuma venda não precisam ter linha em fct_vendas_diarias. As verificações tratam a ausência como 0.
- PR-6 (BR-005): `raw_*` e `stg_*` são camadas do time de dados e podem conter CPF. Restringir o acesso a elas é ação humana (IAM/GRANT).
  - Complemento (2026-12-10, SEC-004 / RT-11, política do humano item 1): no warehouse, `raw_*` e `stg_*` (com CPF) ficam no dataset restrito **`vendas_interno`**, com acesso só da SA do pipeline e do time de dados. O dataset **`vendas`** passa a conter **só** a camada de consumo (`fct_*`, `dim_*`). Dar acesso de leitura (GRANT) continua sendo ação humana e não bloqueia. Verificação: em infra/, existe `google_bigquery_dataset` `vendas_interno`, separado de `vendas`, e nenhum IAM de leitor amplo em `vendas_interno`. No SQLite de dev, que tem um banco só, a separação é lógica e é coberta pelo prefixo das tabelas e pela verificação de BR-005. Fonte: achado SEC-004, decisão do revisor (05-revisao-iter1.md:19), contrato em 02-plano.md:37.
- PR-7 (BR-011): a coluna de recorrência em dim_clientes é opcional. Se existir, segue BR-011. O CRM consegue derivá-la de `qtd_pedidos >= 2`.

## Premissas registradas na auditoria (run 20261209-200733-vendas-diarias-hardening, 2026-12-09)
> Propostas pelo eng-dados e avaliadas pelo regras-negocio em AUDITAR. Base: a instrução do usuário em 00-tarefa.md ("dúvidas de regra viram PREMISSA conservadora") e a linha de PR-2 (entrada inválida falha e não é corrigida em silêncio). Todas falham mais cedo e nenhuma contraria uma BR. Devem ser confirmadas.

- PR-8 (BR-002/BR-003): `criado_em_utc` e `atualizado_em_utc` precisam estar exatamente no formato `YYYY-MM-DDTHH:MM:SSZ` e ser uma data/hora válida. Fora disso, o pipeline aborta antes de tocar no banco. Motivo: a escolha da versão (MAX textual) e o dia em UTC-3 só são confiáveis com formato uniforme. Verificação: CSV com `2026-11-02 01:00:00` faz o pipeline sair com exit≠0 e deixa o banco intacto. Aplica-se a: scripts/run_pipeline.py (validação do CSV).
- PR-9 (BR-003): `pedido_id` vazio ou com espaço nas bordas aborta o pipeline. A chave não é corrigida (sem TRIM) nem descartada. Verificação: CSV com `pedido_id` igual a `' 1001'` ou `''` termina com exit≠0. Aplica-se a: scripts/run_pipeline.py.
- PR-10: uma linha totalmente vazia do CSV não é registro e é ignorada. Qualquer linha com conteúdo, mesmo `,,,,,` ou só espaços, passa pela validação e aborta se for inválida. Verificação: um CSV de dev com uma linha vazia no meio produz o mesmo resultado (COUNT(raw)=11). Aplica-se a: scripts/run_pipeline.py.
- PR-11 (BR-013): `SALT_CLIENTE_ID` só com espaços conta como vazia e o pipeline falha. Fora isso, o valor é usado sem TRIM como chave do HMAC (BR-006, literal). Verificação: `SALT_CLIENTE_ID='   ' python3 scripts/run_pipeline.py` termina com exit≠0. Aplica-se a: scripts/run_pipeline.py, scripts/run_tests.py.
- PR-12 (resumo do pipeline, PB-2): `DATA_INICIO` definida mas vazia é inválida (exit≠0). Para ter o resumo completo, a variável não deve ser definida. Verificação: `DATA_INICIO= ...run_pipeline.py` termina com exit≠0 e sem resumo. Aplica-se a: scripts/run_pipeline.py e a quem agenda o pipeline.
- PR-13 (BR-009/BR-001): a normalização é literal, `UPPER(TRIM(status))` com o TRIM padrão (só remove o espaço U+0020). **Status fora do domínio aborta o build.** Se, depois de `UPPER(TRIM(status))`, o status de qualquer linha do raw ficar fora de {`PAGO`, `CANCELADO`, `ESTORNADO`, `PENDENTE`}, ou for NULL, o pipeline falha com exit 3 e não publica nada. A mensagem traz o `pedido_id` e **não** repete o status nem o CPF. Exemplos que abortam: `PAGO\t`, NBSP, `''`, `QUITADO`, `PAG0`. ` Pago ` não aborta e conta como PAGO. Na prática, BR-001 ("nenhum outro status entra") deixa de ter caso silencioso.
  - Por quê: política do humano (02-plano.md:58-66), item 2 (dado de entrada inválido faz o build falhar e nunca publica dado errado) e item 1 (opção mais conservadora). Um pedido pago com grafia estranha sumiria do total sem aviso.
  - Fonte: achado BR-AUD-02 / REV-001, decisão do líder aplicando a política (04-regras-iter1.md:12; 05-revisao-iter1.md:22; contrato em 02-plano.md:39), 2026-12-10. A antiga pergunta aberta foi **encerrada** (política item 8).
  - Verificação: (0 linhas) no build válido:
    `SELECT pedido_id FROM raw_pedidos WHERE status IS NULL OR UPPER(TRIM(status)) NOT IN ('PAGO','CANCELADO','ESTORNADO','PENDENTE');`
    Com uma linha `QUITADO` (e, uma por vez, `PAGO\t`, `''`, `PAG0`) injetada no CSV, o pipeline sai com exit 3, o stderr traz o pedido_id e não traz o status, e o banco fica intacto (sha256 igual). Controle: ` Pago ` → exit 0.
  - Aplica-se a: scripts/run_pipeline.py (barreira antes de publicar), tests/ (teste de domínio sobre o raw), raw_pedidos.status, stg_pedidos.status.
- PR-14 (BR-006/BR-013): **tamanho do salt.** Se `SALT_CLIENTE_ID` tiver menos de 32 bytes (UTF-8), o pipeline escreve um aviso em stderr ("aceitável só em dev"), sem mostrar o valor nem o tamanho, e **não falha**. Em produção, o salt deve ter 32 bytes aleatórios ou mais e vir do secret manager. Provisioná-lo é ação humana.
  - Por quê: um salt curto permite descobrir os CPFs da dim_clientes por força bruta (SEC-006). Não se falha porque o salt de dev (`salt-de-dev`, 11 bytes) foi definido pelo usuário (BR-013).
  - Fonte: achado SEC-006, decisão do revisor (05-revisao-iter1.md:20, RT-9), 2026-12-10. Status: PREMISSA.
  - Verificação: `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` sai com exit 0 e o stderr tem o aviso, sem o valor do salt; com um salt de 32 bytes ou mais, não há aviso. Revisão: a mensagem não interpola o salt nem `len(salt)`.
  - Aplica-se a: scripts/run_pipeline.py, scripts/run_tests.py (opcional), README.md (orientação para prod).
