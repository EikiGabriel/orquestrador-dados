# Glossário de negócio

> Mantido pelo agente `regras-negocio`.

| Termo de negócio | Definição | Onde aparece nos dados | Regras relacionadas |
|------------------|-----------|------------------------|---------------------|
| Repasse | Valor que o marketplace deve pagar ao seller: valor bruto − comissão − taxa da adquirente − estornos descontáveis. Pode ser negativo (saldo devedor). | int_repasse_venda / fct_repasse_seller (nomes indicativos) | BR-001, BR-005, BR-007 |
| Data do repasse | Data em que o seller recebe: dia da venda em BRT + 30 dias corridos (ou a data de chegada da liquidação, se esta vier depois). Venda parcelada é repassada inteira nessa data. | `data_repasse` | BR-008, BR-009, BR-015 |
| Valor bruto | Valor total da venda, base da comissão. | stg_vendas.`valor_bruto` (hoje REAL; publicar em centavos) | BR-002, BR-005 |
| Comissão | 12% (BASICO) ou 8% (PRO) do valor bruto, com o plano vigente na data da venda, arredondada por venda meio para cima em centavos. Não é devolvida em estorno. | calculada; plano em sellers.`plano` | BR-002, BR-003, BR-004, BR-006 |
| Plano (BÁSICO / PRO) | Plano comercial do seller. No dado vem sem acento (`BASICO`, `PRO`), com histórico por `valido_desde`. A troca não é retroativa. | sellers.csv `plano`, `valido_desde` | BR-002, BR-003 |
| Taxa da adquirente | Taxa informada por parcela no arquivo de liquidação; a taxa da venda é a soma das parcelas. | liquidacoes_*.csv `taxa_parcela` (vírgula decimal, separador `;`) | BR-013, BR-014 |
| Arquivo de liquidação | Arquivo diário da adquirente com valor e taxa por parcela. Correções vêm reenviadas no mesmo arquivo; vale a de maior `seq_arquivo` por `liquidacao_id`. | data/adquirente/liquidacoes_AAAAMMDD.csv; `venda_ref` às vezes com prefixo `V-` (`V-1001` = venda_id 1001) | BR-013, BR-014, BR-015, BR-021 |
| Data de chegada da liquidação | Data do arquivo em que a linha de liquidação chegou (AAAAMMDD do nome do arquivo). | nome do arquivo | BR-015 |
| Estorno | Valor retirado de uma venda; tipos DEVOLUCAO e CHARGEBACK. Vem negativo no dado. Descontado no repasse da venda original. | estornos.csv `tipo`, `valor`, `ocorrido_em_utc` | BR-005, BR-006, BR-011, BR-012 |
| Chargeback | Estorno contestado pelo portador do cartão. Só é descontado com disputa PERDIDA; ABERTA e GANHA não são descontados. | estornos.csv `tipo='CHARGEBACK'`, `status_disputa` (no dado: ABERTA, PERDIDA; também previsto: GANHA) | BR-011 |
| Venda aprovada | Venda com `UPPER(TRIM(status)) = 'APROVADA'` (definição do repasse). Atenção: a fct_vendas_seller_diario ainda usa `status = 'APROVADA'` exato (defeito conhecido, BKL-07). | vendas.csv `status` (vistos: APROVADA, "aprovada ", CANCELADA, PENDENTE) | BR-010, BR-033 |
| Venda internacional | Venda em moeda diferente de BRL (USD desde nov/2026). Fica fora do repasse, em quarentena, sem conversão. | vendas.csv `moeda='USD'`, `canal='internacional'` | BR-016, BR-029 |
| Quarentena (do repasse) | Registro do que é elegível ao repasse mas ficou de fora, com motivo: `sem_liquidacao`, `liquidacao_sem_venda`, `moeda_estrangeira`, `estorno_apos_repasse`, `chargeback_em_disputa`. | quarentena_repasse (novo; nome indicativo) | BR-012, BR-015, BR-016, BR-032 |
| Repasse retido | Repasse calculado de seller descredenciado; aparece com `retido = 1` e não vai para a PagaFácil até o Financeiro liberar. | fct_repasse_seller.`retido` (novo) | BR-025 |
| Seller MEI | Microempreendedor individual: pessoa física para a LGPD. | sellers.csv `tipo_pessoa='PF'`, `documento` = CPF | BR-018, BR-019 |
| Seller descredenciado | Seller cujo registro mais recente tem `ativo=false`. | sellers.csv `ativo`, `valido_desde` | BR-025 |
| Dados bancários | Banco, agência e conta do seller. Não são enviados à PagaFácil, que faz o cadastro direto com o seller. | sellers.csv `banco`, `agencia`, `conta` | BR-018, BR-019 |
| CPF de cliente final | CPF do comprador; só pode existir em raw/staging. | vendas.csv / stg_vendas `cliente_cpf` | BR-026 |
| PagaFácil | Parceiro externo que executa os pagamentos de repasse a partir de jan/2027. Lê só o recorte publicado (seller_id, data_repasse, valor, qtd_vendas opcional). Fecha o lote às 09:30. | SA `repasses@pagafacil-parceiro.iam.gserviceaccount.com`; vw_repasse_pagafacil | BR-017, BR-019, BR-030 |
| Adquirente (XPTO) | Processadora que envia o arquivo de liquidação até 07:00. | SA `uploader@adquirente-xpto.iam.gserviceaccount.com`; bucket landing | BR-013, BR-021, BR-022, BR-027 |
| Horário de Brasília (BRT) | Fuso de negócio America/Sao_Paulo (UTC−3, sem horário de verão). Dados brutos vêm em UTC. | colunas `*_utc` | BR-008, BR-021, BR-024, BR-030 |
| valor_liquido (fct_vendas_seller_diario) | Atenção: apesar do nome, é a soma do valor bruto das vendas com status exatamente 'APROVADA' por dia UTC, incluindo valores em USD somados como se fossem BRL. Os defeitos são conhecidos (BKL-01, BKL-02, BKL-07). Não é repasse. | fct_vendas_seller_diario.`valor_liquido` | BR-023, BR-024, BR-029, BR-033 |
