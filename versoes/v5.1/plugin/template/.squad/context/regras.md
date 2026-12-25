# Regras de negócio

> Mantido **exclusivamente** pelo agente `regras-negocio`. Para adicionar, use `/regras <texto ou arquivo>`.
> Status: ATIVA | PENDENTE (há pergunta aberta) | SUBSTITUÍDA por BR-x.

<!-- Exemplo de formato (apague quando a primeira regra real entrar):

### BR-001 — Pedidos cancelados não contam como venda
- Status: ATIVA
- Domínio: vendas
- Regra: Pedidos com status CANCELADO ou ESTORNADO não entram em nenhuma métrica de venda.
- Por quê: O financeiro reconhece receita só de pedidos efetivados.
- Fonte: Maria (Financeiro), reunião 2026-12-01
- Verificação: SELECT * FROM fct_vendas f JOIN stg_pedidos p USING (pedido_id) WHERE p.status IN ('CANCELADO','ESTORNADO')  -- deve retornar 0 linhas
- Aplica-se a: fct_vendas_diarias, stg_pedidos
-->
