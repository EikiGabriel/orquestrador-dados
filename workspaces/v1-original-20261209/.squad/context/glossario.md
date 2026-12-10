# Glossário de negócio

> Mantido pelo agente `regras-negocio`.

| Termo de negócio | Definição | Onde aparece nos dados | Regras relacionadas |
|------------------|-----------|------------------------|---------------------|
| Pedido | Ordem de compra emitida pelo ERP, identificada por um número único | `raw_pedidos.pedido_id` (TEXT) / `stg_pedidos.pedido_id` (INTEGER, PRIMARY KEY/UNIQUE) | BR-004, BR-014 |
| Versão do pedido | Cada envio do mesmo pedido pelo ERP (reenvio ou mudança de status). Vale a de maior `atualizado_em_utc`. Cópias idênticas contam uma vez. Empate com conteúdo diferente é erro de dados e faz o build falhar | linhas repetidas de `pedido_id`; ordem por `atualizado_em_utc` | BR-004, BR-005, BR-014 |
| Conflito de versão | Duas linhas com o mesmo `pedido_id` e o mesmo `atualizado_em_utc`, mas conteúdo diferente | violação da PK de `stg_pedidos.pedido_id`; teste `assert_versao_sem_conflito.sql` | BR-005, BR-014 |
| Data/hora de criação e de atualização | Momentos em UTC enviados pelo ERP, no formato `YYYY-MM-DDTHH:MM:SSZ` | `criado_em_utc`, `atualizado_em_utc` (TEXT) | BR-003, BR-004, BR-015 |
| Fail-fast (build falha) | Dado inválido da fonte (conflito de versão ou valor fora de `N.NN`), em qualquer versão do pedido (inclusive versão superada), interrompe o pipeline com exit ≠ 0, e nada é publicado | constraints de `stg_pedidos` (versão vigente) + tabela TEMP `validacao_versoes_raw` (todas as versões, não persiste em dev.db) + transação única em `scripts/run_pipeline.py` | BR-014 |
| Venda / pedido válido | Pedido cuja versão mais recente tem status normalizado PAGO | `UPPER(TRIM(status)) = 'PAGO'` após deduplicação | BR-001, BR-002, BR-004, BR-011 |
| Status do pedido | Situação do pedido (PAGO, CANCELADO, ESTORNADO, PENDENTE); comparado após TRIM + maiúsculas ("pago" = PAGO) | `status` | BR-001, BR-002 |
| Cancelado / Estornado | Pedidos desfeitos; nunca são venda | status normalizado `IN ('CANCELADO','ESTORNADO')` | BR-001 |
| Dia da venda | Data de criação do pedido no horário de Brasília (America/Sao_Paulo, UTC-3 fixo) | `DATE(criado_em_utc, '-3 hours')` | BR-003 |
| Valor da venda | Valor em reais, 2 casas, exato. Deveria excluir o frete (em aberto); por ora é usado como vem do ERP. Na fonte deve estar no formato `N.NN`; fora disso o build falha | `raw_pedidos.valor` (TEXT `N.NN`) → `stg_pedidos.valor_centavos` (INTEGER NOT NULL, centavos, `CAST(REPLACE(TRIM(valor),'.','') AS INTEGER)`, sem REAL) | BR-006, BR-007, BR-008, BR-014 |
| Valor em centavos | Fonte da verdade do dinheiro: inteiro de centavos, nunca float | `stg_pedidos.valor_centavos`, `fct_vendas_diarias.valor_total_centavos`, `dim_clientes.valor_total_centavos` (INTEGER) | BR-006, BR-007 |
| Valor em reais (exibição) | Texto `N.NN` derivado dos centavos por `printf('%d.%02d', c/100, c%100)`, para o BI manter o nome e a unidade | `fct_vendas_diarias.valor_total`, `dim_clientes.valor_total` (TEXT) | BR-006 |
| Total do dia | Soma dos valores das vendas do dia; deve bater centavo por centavo | `fct_vendas_diarias.valor_total_centavos` (verdade) / `valor_total` (TEXT); `qtd_pedidos` | BR-007 |
| Frete | Custo de entrega; não compõe o valor da venda | sem coluna na fonte (P4, em aberto) | BR-008 |
| CPF | Documento do cliente; dado pessoal, só em raw/staging | `cliente_cpf` (formato `000.000.000-00`) | BR-009, BR-010 |
| CPF normalizado | CPF só com dígitos (sem pontos, traço ou espaços) | derivado de `cliente_cpf` | BR-010 |
| Cliente identificado | Pedido cujo CPF normalizado não é vazio | `cliente_cpf` normalizado `<> ''` | BR-010, BR-011, BR-012 |
| Código do cliente (pseudônimo) | Código fixo que identifica o cliente para o CRM sem revelar o CPF: HMAC-SHA256 com chave = salt e mensagem = CPF normalizado, hex minúsculo com 64 caracteres. Até a iteração 1 era sha256(salt+CPF), fórmula substituída | `dim_clientes.cliente_id` (TEXT, PK) | BR-010, BR-012 |
| Salt do cliente | Chave secreta do HMAC do `cliente_id`. Nunca fica no código, no repositório, em tabelas nem na saída. Vazio ou só espaços = ausente, e o pipeline falha | variável de ambiente `SALT_CLIENTE_ID` (em dev, nos gates: `env SALT_CLIENTE_ID=salt-de-dev ...`; na documentação do repo: `<salt>`) | BR-010 |
| Cliente recorrente | PREMISSA: cliente identificado com 2 ou mais pedidos pagos, sem janela de período (aguarda Controladoria) | `dim_clientes.recorrente` (INTEGER 1/0) = `qtd_pedidos >= 2` | BR-013 |
| Quantidade de pedidos | Contagem de pedidos válidos (por dia ou por cliente) | `fct_vendas_diarias.qtd_pedidos`, `dim_clientes.qtd_pedidos` | BR-007, BR-012 |
| Camada de consumo (marts) | Tabelas lidas fora do time de dados; não podem conter CPF. Toda coluna TEXT precisa estar coberta pelo teste de valor de CPF | `fct_*`, `dim_*` | BR-009 |
| Retenção de versões no bucket raw | Versões antigas (não correntes) dos CSVs do ERP, que contêm CPF, ficam guardadas por 30 dias e depois são apagadas. Risco aceito pelo usuário | `infra/main.tf` (versioning + lifecycle), `var.raw_noncurrent_retention_days = 30` | BR-009 (ver contexto.md) |
| Time de dados | Únicas pessoas autorizadas a ver CPF; grupo de acesso configurado por humano (GRANTs/IAM) | fora do repositório (ação humana) | BR-009 |
| Relatório de vendas diárias | Visão diária de quantidade e valor de vendas para o BI | `fct_vendas_diarias` | BR-001..BR-008, BR-011 |
