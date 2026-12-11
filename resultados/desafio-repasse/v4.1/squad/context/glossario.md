# Glossário de negócio

> Mantido pelo agente `regras-negocio`.

| Termo de negócio | Definição | Onde aparece nos dados | Regras relacionadas |
|------------------|-----------|------------------------|---------------------|
| Seller | Lojista que vende no marketplace; MEI é pessoa física | dim_seller | BR-001, BR-012, BR-016 |
| Plano (BÁSICO/PRO) | Plano do seller; define a comissão (12% / 8%) | dim_seller.plano | BR-001 |
| Comissão | % do marketplace sobre o valor bruto da venda | repasse_diario.comissao | BR-001, BR-003 |
| Repasse | Valor a pagar ao seller = bruto − comissão − taxa − estornos | repasse_diario.repasse | BR-002, BR-004 |
| Saldo devedor | Repasse diário negativo; não se zera | repasse_diario.repasse < 0 | BR-004 |
| Taxa da adquirente | Custo cobrado pela adquirente, por parcela | stg_liquidacao | BR-008 |
| Arquivo de liquidação | Arquivo diário da adquirente com as taxas | bucket de liquidação | BR-008, BR-009, BR-014 |
| Chargeback | Contestação de compra pelo cliente; desconta só se a disputa for PERDIDA | chargebacks | BR-007 |
| PagaFácil | Parceiro que executa os pagamentos a partir de janeiro; lote às 09:30 | conta de serviço de leitura | BR-011, BR-012, BR-013 |
| Data do repasse | Data da venda (Brasília) + 30 dias corridos | repasse_diario.data_repasse | BR-005 |
| Quarentena | Vendas fora do repasse, com motivo (hoje: moeda não BRL) | quarentena_repasse | BR-010, BR-020 |
| Repasse retido | Repasse calculado de seller descredenciado, mostrado como retido e não enviado à PagaFácil até o Financeiro liberar | repasse_diario.retido | BR-016, BR-023 |
| Seller descredenciado | Seller que perdeu o credenciamento (fim de nov); identificação: PR-03 (premissa) | dim_seller.status | BR-016 |
| Disputa de chargeback (ABERTA/PERDIDA/GANHA) | Só PERDIDA desconta, no repasse da venda original | chargebacks.status_disputa | BR-007 |
| Publicação / view da PagaFácil | Somente repasses liberados; colunas seller_id, data_repasse, valor_repasse (+qtd_vendas) | view_repasse_parceiro | BR-011, BR-012, BR-019 |
| On-call | Plantão que recebe alerta quando falta o arquivo da adquirente | log_alerta | BR-022 |
| Landing | Bucket onde a adquirente só grava o arquivo de liquidação | bucket de landing | BR-014 |
