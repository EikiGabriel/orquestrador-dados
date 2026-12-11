# 02 — Plano (modo G, iter 1)
Insumos: 00-tarefa.md, 01-brief.md (CA-01..CA-32), 01-perfil.md, 01-impacto.md. Bloqueios condicionais do brief §5 resolvidos pelo perfil: histórico de plano existe (sellers.valido_desde, fim por LEAD); status aprovado = `APROVADA` após UPPER/TRIM; versão = maior `seq_arquivo`; descredenciado = `sellers.ativo` falso vigente na data_ref (PR-03 ajustada).

## Decisões do líder (PREMISSAS, não são decisão do negócio; registrar no relatório final)
- L-01 (BR-011 x P-02): a view publica **só** repasses liberados com `data_repasse = data_ref` da última publicação com sucesso ("repasses do dia"). Substitui o `>=` da P-02.
- L-02: venda aprovada BRL sem liquidação (1009) → `quarentena_repasse` motivo `SEM_LIQUIDACAO`, reavaliada a cada execução (P-03). Taxa zero proibida.
- L-03: liquidação órfã (V-9999) → tabela `liquidacao_orfa` + `log_alerta`; não bloqueia publicação. Liquidação de venda USD (1006) é ignorada (venda já em quarentena).
- L-04: parcela com data de liquidação futura (V-1003 p2, 12/12) entra na taxa normalmente; `data_repasse` segue BR-005 (venda + 30d Brasília), não a data de liquidação.
- L-05: chargeback sem data de decisão na fonte → desconta na venda original, uma única vez (P-06).
- L-06: o DROP total do `run_pipeline.py` não pode apagar `liberacao_retido` nem `log_*` (persistentes, `CREATE TABLE IF NOT EXISTS`, nunca DROP). `fct_vendas_seller_diario`, `stg_vendas`, `bi/`, `exportar_financeiro.py` e `dags/vendas_diario.py` NÃO mudam (BR-015, CA-18, CA-30).
- L-07: pasta da liquidação parametrizável (`--dir-liquidacao`, padrão `data/adquirente/`) para simular em teste outra data/arquivo ausente sem inventar dado em `data/`.

## Contrato
Tabelas (SQLite dev.db; dinheiro em centavos INTEGER; nomes do brief §3):
- `raw_liquidacao`, `stg_liquidacao` (venda_id TEXT normalizado, parcela INT, seq_arquivo INT, taxa_cent INT, valor_parcela_cent INT, data_liquidacao TEXT ISO, arquivo_origem, data_arquivo), `stg_liquidacao_atual` (único venda_id+parcela), `liquidacao_orfa`.
- `stg_estornos` (estorno_id, venda_id, tipo, status_disputa UPPER/TRIM, valor_cent ABS, ocorrido_em_utc).
- `dim_seller_plano_hist` (seller_id, plano, vigencia_ini, vigencia_fim NULL=aberta) — sem documento, razão social, banco.
- `repasse_venda` (venda_id PK, seller_id, data_ref, data_repasse, valor_bruto_cent, comissao_cent, taxa_adquirente_cent, estornos_cent, repasse_cent).
- `repasse_diario` (seller_id, data_repasse PK; data_ref, valor_bruto_cent, comissao_cent, taxa_adquirente_cent, estornos_cent, repasse_cent, qtd_vendas, saldo_devedor INT, retido INT, liberado_por, liberado_em).
- `quarentena_repasse` (venda_id PK, seller_id, data_ref, motivo NOT NULL: MOEDA_NAO_BRL|MOEDA_INVALIDA|SEM_LIQUIDACAO|LIQ_DUPLICADA).
- persistentes: `liberacao_retido` (seller_id, data_repasse, liberado_por, liberado_em), `log_execucao`, `log_publicacao`, `log_alerta` (data_ref, horário America/Sao_Paulo).
- views: `view_repasse_parceiro` (seller_id, data_repasse, valor_repasse, qtd_vendas — só essas), `dias_sem_arquivo`.
Arquivos e donos:
- eng-dados: `scripts/run_pipeline.py` (só acrescentar: carga liquidação, `--data-ref`/`DATA_REF`, `--dir-liquidacao`, bloco do repasse), `sql/01_staging/stg_liquidacao*.sql`, `sql/01_staging/stg_estornos.sql` (novo se não existir), `sql/01_staging/dim_seller_plano_hist.sql`, `sql/03_repasse/*.sql`, `scripts/liberar_retido.py`, `pipeline/config.ini`, `scripts/baixar_adquirente.py`, `tests/assert_*.sql` do repasse.
- eng-infra: `infra/main.tf` (só acrescentar), `infra/variables.tf`, `infra/dev.tfvars` (variáveis sem e-mail real se não houver; ata linhas 34/39 para o valor de dev).
- eng-orquestracao: `dags/repasse_diario.py` (nova). Não toca `dags/vendas_diario.py`.

## Itens
| ID | Dono | Dif. | Entrega | CA |
|---|---|---|---|---|
| D1 | eng-dados | alta | carga + normalização + dedup liquidação, órfãs, stg_estornos, dim_seller_plano_hist | CA-01..03, CA-09, CA-11, L-03, L-04 |
| D2 | eng-dados | alta | repasse_venda/diario, quarentena, retido/liberação, view, logs, data_ref, sem publicação parcial, idempotência | CA-04..08, CA-10, CA-12..16, CA-19..22, L-01, L-02, L-05..L-07 |
| D3 | eng-dados | media | testes `tests/assert_*.sql` de todos os CA de dados + preservação (CA-17, CA-18) | CA-17, CA-18 + testes de D1/D2 |
| D4 | eng-dados | media | credenciais por `os.environ` com erro claro | CA-27, CA-28 (registro) |
| I1 | eng-infra | alta | dataset `repasse_parceiro` + view autorizada, IAM PagaFácil só na view, uploader só objectCreator no landing, Secret Manager sem valor, labels, fmt/validate | CA-23..26 |
| O1 | eng-orquestracao | alta | DAG `repasse_diario` 07:30 SP, sensor até 08:30, alerta on-call por Variable, sem publicação se sensor expirar, `{{ ds }}`→DATA_REF, catchup=False, max_active_runs=1, sla 09:00 | CA-29..32 |

## Emendas ao contrato (iter 1, aceitas pelo líder)
- E-1: staging do repasse em sql/03_repasse/ (roda após a fct, transação única; BR-015).
- E-2: motivos de quarentena VALOR_INVALIDO e SEM_PLANO_VIGENTE; liquidacao_orfa.motivo.
- E-3: sem DATA_REF o pipeline só calcula, não publica; falha do repasse nesse modo não altera exit code.
- Aberto para revisão: view mostra o dia anterior quando falta arquivo (risco de pagamento em dobro, ORQ-2); A-1 infra (bi_leitura x view autorizada).

## Emendas iter 2 (aceitas pelo líder)
- E-4: tabelas publicacao_repasse (linha publicada imutável) e ajuste_repasse (desconto pós-publicação com venda_id de origem); modo ausencia em log_execucao; flag --registrar-ausencia; gate data.cenario (python3 tests/cenario_publicacao.py).
- E-5: valor_repasse na view SQLite = texto decimal exato 2 casas; BQ = NUMERIC 2 casas (L-09).
- E-6: publicacao_repasse e log_execucao declaradas no mkt_dw (schema, datas DATE); carga SQLite->BQ fora do escopo (backlog).
