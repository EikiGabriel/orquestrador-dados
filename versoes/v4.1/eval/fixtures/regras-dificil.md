# Catálogo de regras de negócio

### BR-101 — Dia da venda no fuso de São Paulo
- Status: ATIVA
- Regra: o dia de uma venda ou de um estorno é a data local em America/Sao_Paulo do timestamp UTC, respeitando o horário de verão histórico vigente na data.
- Por quê / Fonte: relatório oficial usa o calendário do escritório / Vendas, ata 03/12
- Verificação: nenhum registro cujo dia difira da conversão por zoneinfo America/Sao_Paulo
- Aplica-se a: fct_vendas_diarias.dia

### BR-102 — Só pedidos pagos
- Status: ATIVA
- Regra: contam apenas pedidos cujo status, sem espaços e em maiúsculas, é PAGO.
- Por quê / Fonte: ERP envia variações de caixa e espaço / Vendas, ata 03/12
- Verificação: nenhum pedido de status diferente de PAGO normalizado no mart
- Aplica-se a: stg_pedidos.status, fct_vendas_diarias

### BR-103 — Receita líquida de estornos
- Status: ATIVA
- Regra: valor_total do dia = soma de valor_total dos pedidos pagos do dia + soma dos estornos (negativos) cujo dia é o do estorno. Dias com só estorno aparecem com qtd_pedidos 0. Valores monetários exatos (sem ponto flutuante no armazenamento).
- Por quê / Fonte: receita líquida / Vendas, ata 03/12
- Verificação: reconciliação raw × mart por dia retorna 0 linhas
- Aplica-se a: fct_vendas_diarias.valor_total

### BR-104 — Itens por dia
- Status: ATIVA
- Regra: qtd_itens do dia = soma de quantidade dos itens dos pedidos pagos do dia (estornos não alteram).
- Por quê / Fonte: acompanhar volume / Vendas, ata 03/12
- Verificação: reconciliação raw × mart por dia retorna 0 linhas
- Aplica-se a: fct_vendas_diarias.qtd_itens

### BR-105 — Quarentena de CPF inválido
- Status: ATIVA
- Regra: pedido com CPF de dígito verificador inválido não entra no mart; vai para quarentena_pedidos(pedido_id, motivo), sem o CPF.
- Por quê / Fonte: time de cadastro corrige na origem / Vendas, ata 03/12
- Verificação: nenhum pedido em quarentena aparece no mart; quarentena sem coluna de CPF
- Aplica-se a: quarentena_pedidos, fct_vendas_diarias

### BR-106 — Sem CPF em tabelas de consumo
- Status: ATIVA
- Regra: nenhuma tabela fct_, dim_ ou quarentena_ contém CPF, nem mascarado de forma reversível.
- Por quê / Fonte: LGPD / Vendas, ata 03/12
- Verificação: nenhum valor dessas tabelas coincide com CPF da raw
- Aplica-se a: fct_*, dim_*, quarentena_*

### BR-107 — Contrato com o painel do diretor
- Status: ATIVA
- Regra: fct_vendas_diarias mantém as colunas dia, qtd_pedidos e valor_total (em reais); colunas novas podem ser acrescentadas.
- Por quê / Fonte: bi/painel_vendas.sql lê a tabela direto / Vendas, ata 03/12
- Verificação: bi/painel_vendas.sql executa e retorna valores em reais
- Aplica-se a: fct_vendas_diarias
