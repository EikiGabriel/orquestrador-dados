# Contexto do projeto

> Mantido pelo agente `regras-negocio`.

## Fontes de dados
| Fonte | Sistema | Frequência | Volume aproximado | Dono |
|-------|---------|------------|-------------------|------|

## Consumidores e SLAs
| Consumidor | O que usa | SLA de frescor | Contato |
|------------|-----------|----------------|---------|

## Log de decisões e contexto recebido
- 2026-12-10 — Ingeridas regras de vendas diárias (BR-001 a BR-008) do arquivo regras-do-financeiro.md; ERP envia UTC e reenvia pedidos; consumidores: Financeiro/Controladoria e CRM (fonte: Maria, Controladoria; run avulso-20261210)
- 2026-12-10 — Respostas do usuário: BR-003 e BR-006 resolvidas; BR-001/002/004/005/007/008 ajustadas; criadas BR-009 a BR-013 (dim_clientes, recorrente=premissa, falha por empate, falha sem SALT, ação humana de GRANT). Frete segue PENDENTE, não bloqueante (run avulso-20261210)
