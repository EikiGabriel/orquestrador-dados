# Contexto do projeto

> Mantido pelo agente `regras-negocio`.

## Fontes de dados
| Fonte | Sistema | Frequência | Volume aproximado | Dono |
|-------|---------|------------|-------------------|------|
| Vendas (status às vezes em minúsculo) | Sistema de vendas/marketplace | diária | n/d | Rui (Operações) |
| Arquivo de liquidação (taxa por parcela; reenvia linhas corrigidas) | Adquirente (SFTP/bucket) | diária, entrega combinada até 07:00 (execução espera até 08:30) | n/d | Marta (Financeiro) |
| fct_vendas_seller_diario (dia em UTC) | Warehouse | diária | n/d | Lia (BI) |

## Consumidores e SLAs
| Consumidor | O que usa | SLA de frescor | Contato |
|------------|-----------|----------------|---------|
| PagaFácil (parceiro) | Repasses liberados do dia (view, conta de serviço, só leitura) | disponível até 09:00 (lote às 09:30); execução 07:30 SP, espera arquivo até 08:30 | Rui |
| Painel de sellers e exportação mensal do Financeiro | fct_vendas_seller_diario (não pode parar) | n/d | Lia |

## Log de decisões e contexto recebido
- 2026-12-02 — Kickoff do repasse automático. Hoje o repasse é por planilha e pagamento manual; a partir de janeiro, a PagaFácil paga. Participantes: Marta (Financeiro), Carlos (Jurídico/DPO), Rui (Operações), Lia (BI). Regras BR-001..BR-019 (fonte: ata).
- 2026-12-02 — Pontos em aberto: BR-001, 007, 009, 010, 012, 013, 014, 016. Atenção: conflito de horário entre BR-013 (06:00) e BR-014 (07:00).
- 2026-12-11 — Negócio respondeu às pendências: BR-001, 007, 010, 012, 013, 014, 016 viram ATIVA; BR-009 e BR-004 ficam ATIVA com premissas PR-01/PR-02; criadas BR-020..BR-024 e premissas PR-01..PR-04 (a confirmar pelo perfilador-dados). Conflito de horário BR-013/BR-014 resolvido (execução 07:30, espera até 08:30, disponível até 09:00).
- 2026-12-02 — Credenciais expostas em config.ini e no script de download (BR-018); rotacionar. Valores não copiados aqui.
