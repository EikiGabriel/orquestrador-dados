# Decisões após a revisão da iter 1 (respostas do negócio + premissas do líder)

Respostas literais do negócio (2026-12-11):
1. Dia sem arquivo: alerta ao on-call e não publica repasse parcial. Resto: decidam com base no dado (premissa).
2. Unidade do valor para a PagaFácil: decidam com base no dado (premissa).
3. Chargeback: ABERTA não desconta; PERDIDA desconta no repasse da venda original; GANHA não desconta.
4. Retido: calcula, mostra marcado como retido, não vai à PagaFácil até o Financeiro liberar. Quando entra após liberado: premissa.
5. Permissão do BI no mkt_dw: premissa.

## Premissas do líder (não são decisão do negócio; registrar no relatório final)
- L-08 (D-1, RT-1/RT-4): dia sem arquivo → `log_alerta` + `log_execucao` e a view fica com 0 linhas nesse dia (nunca mostra o dia anterior). Repasses com `data_repasse` num dia não publicado saem na próxima publicação com sucesso, uma única vez (controle por linha publicada). Fim de semana e feriado não têm tratamento especial: a adquirente é esperada todo dia; ausência = alerta. CA-22 reescrito: "sem arquivo, a view fica vazia", não "a view não muda".
- L-09 (D-2, RT-6): a view expõe `valor_repasse` em **reais com 2 casas decimais** (SQLite: `ROUND(repasse_cent/100.0, 2)`; BQ: `NUMERIC` com descrição "BRL, reais, 2 casas"). Internamente tudo continua em centavos INTEGER. Ação humana: confirmar o formato com a PagaFácil antes da primeira publicação real.
- L-10 (D-3, RT-5): PERDIDA desconta no repasse da venda original enquanto esse repasse **não foi publicado** (regra literal). Se já foi publicado, a linha publicada é imutável (no cálculo e no backfill) e o desconto entra como ajuste na próxima publicação do seller, uma única vez, com `venda_id` original como referência (PR-06). ABERTA e GANHA não descontam.
- L-11 (D-4, RT-13): retido liberado depois da `data_repasse` entra na próxima publicação com sucesso, uma única vez; liberado antes, sai na própria data.
- L-12 (D-5, RT-19): migrar `bi_leitura` de `google_bigquery_dataset_iam_member` para `google_bigquery_dataset_access` READER no `mkt_dw`, mesmo acesso efetivo, para não brigar com a view autorizada (documentação do provider google). Ação humana: avisar o time de BI antes do apply.
