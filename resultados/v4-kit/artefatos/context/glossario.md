# Glossário de negócio

> Mantido pelo agente `regras-negocio`.

| Termo de negócio | Definição | Onde aparece nos dados | Regras relacionadas |
|------------------|-----------|------------------------|---------------------|
| Venda | Pedido com status normalizado (trim + maiúsculas) PAGO na versão vigente; valor como vem do ERP (frete PENDENTE) | fct_vendas | BR-001, BR-007 |
| Dia da venda | Data de criação (criado_em_utc) convertida para America/Sao_Paulo (UTC-3 fixo) | data_venda | BR-002 |
| Versão vigente do pedido | Versão de maior atualizado_em_utc; cópias idênticas contam uma; empate com conteúdo diferente falha o pipeline | stg_pedidos_atual | BR-003, BR-011 |
| cliente_id | HMAC-SHA256(SALT_CLIENTE_ID, CPF só dígitos), hex minúsculo | dim_clientes | BR-006, BR-012 |
| Cliente identificado | CPF não vazio após manter só dígitos | dim_clientes | BR-009 |
| Cliente recorrente | 2 ou mais pedidos pagos, sem janela (PREMISSA) | dim_clientes | BR-010 |
| Time de dados | Grupo que pode ver CPF na camada restrita; GRANT/IAM é ação humana | acesso | BR-005, BR-013 |
