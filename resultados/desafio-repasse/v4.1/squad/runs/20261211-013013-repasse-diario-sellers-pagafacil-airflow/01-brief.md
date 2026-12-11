# 01 — Brief: repasse diário aos sellers, publicação PagaFácil e DAG no Airflow

- Run: 20261211-013013-repasse-diario-sellers-pagafacil-airflow | Modo: G | Iteração: 1
- Tarefa: `00-tarefa.md` (construir o repasse a partir de vendas, estornos e liquidação; publicar à PagaFácil; agendar diariamente no Airflow com reprocessamento de datas passadas).
- Fonte das regras: `.squad/context/regras.md` (BR-001..BR-024 ATIVAS; PR-01..PR-10 são premissas que o perfilador-dados confirma neste run).
- Donos: **dados** = eng-dados (sql/, scripts/, tests/); **infra** = eng-infra (infra/); **orquestração** = eng-orquestracao (dags/).
- Convenção dos testes: cada `tests/assert_<o_que_garante>.sql` roda em `dev.db` via `python3 scripts/run_tests.py` e deve retornar **0 linhas**.

## 1. O que já existe e foi observado no repo (insumo para o perfilador; não são regras)
| Observação | Onde | Efeito no brief |
|---|---|---|
| `run_pipeline.py` só carrega `data/raw/*.csv`; `data/adquirente/` não é carregada | scripts/run_pipeline.py:33 | dados precisa carregar a liquidação (CA-02) |
| Liquidação: separador `;`, decimal com vírgula, data `dd/mm/aaaa`, `venda_ref` às vezes com prefixo `V-`, campo `seq_arquivo` | data/adquirente/liquidacoes_20261201.csv:1-3 | normalização (CA-03), candidato a campo de versão da PR-01 |
| Chargeback não é tabela própria: vem em `estornos.csv` (`tipo`, `status_disputa`); `valor` com sinal negativo | data/raw/estornos.csv:1-2 | P-04 (sinal), CA-12/CA-13 |
| `sellers.csv` tem `plano`, `ativo`, `valido_desde`, além de documento, razão social e dados bancários | data/raw/sellers.csv:1 | PR-10 (histórico de plano), PR-03 (`ativo` como possível indicador), BR-012 |
| `stg_vendas` usa `REAL` e mantém `cliente_cpf` | sql/01_staging/stg_vendas.sql:6-7 | P-05 (centavos), BR-017 |
| `fct_vendas_seller_diario` filtra `status = 'APROVADA'` (sem UPPER/TRIM), dia em UTC | sql/02_marts/fct_vendas_seller_diario.sql:7,11 | NÃO mexer (BR-015); valor do status aprovado diverge do texto da BR-006 ('APROVADO'), a confirmar |
| DAG existente usa `datetime.now()` e `catchup=True` (falha no `check_dags.py` antes do run) | dags/vendas_diario.py:9,11 | linha de base; não alterar neste run (CA-30) |
| Credencial no código: chave `API_TOKEN` | scripts/baixar_adquirente.py:12 | BR-018 (CA-27) |
| Credencial em config: `[adquirente] sftp_senha` | pipeline/config.ini:9 | BR-018 (CA-27) |
| Landing existe; não há IAM de uploader, de PagaFácil, Secret Manager nem dataset de publicação | infra/main.tf:20-61 | CA-23..CA-26 |

## 2. Regras aplicáveis
BR-001, BR-002, BR-003, BR-004, BR-005, BR-006, BR-007, BR-008, BR-009, BR-010, BR-011, BR-012, BR-013, BR-014, BR-015, BR-016, BR-017, BR-018, BR-019, BR-020, BR-021, BR-022, BR-023, BR-024 (todas ATIVAS) + premissas PR-01..PR-10.

## 3. Modelo de dados decidido pelo brief (nomes finais; substituem os provisórios das Verificações)
| Objeto | Grão | Observação |
|---|---|---|
| `raw_liquidacao` / `stg_liquidacao` | linha do arquivo (+ `arquivo_origem`, `data_arquivo`) | normalizado (CA-03) |
| `stg_liquidacao_atual` | `venda_id` + `parcela` | após deduplicação BR-009/PR-01 |
| `stg_estornos` | `estorno_id` | valores em centavos, magnitude positiva (P-04) |
| `dim_seller_plano_hist` | `seller_id` + `vigencia_ini` | sem documento, razão social ou dado bancário (BR-012/BR-017) |
| `repasse_venda` | `venda_id` | cálculo por venda (BR-001/003/005/007/008); substitui `fct_vendas` das Verificações |
| `repasse_diario` | `seller_id` + `data_repasse` | soma de `repasse_venda`; `saldo_devedor`, `retido`, `liberado_por`, `liberado_em`, `data_ref` |
| `quarentena_repasse` | `venda_id` | `motivo` obrigatório |
| `liberacao_retido` | `seller_id` + `data_repasse` | registro do Financeiro (quem, quando) (BR-023) |
| `view_repasse_parceiro` | `seller_id` + `data_repasse` | só `seller_id, data_repasse, valor_repasse, qtd_vendas` |
| `log_execucao`, `log_publicacao`, `log_alerta` | `data_ref` | horários em America/Sao_Paulo |
| `dias_sem_arquivo` (view) | `data_ref` | datas de execução sem arquivo de liquidação |

Dinheiro em **centavos INTEGER** em todas as tabelas novas (convenção do projeto, P-05).

## 4. Critérios de aceite (CA-n)

### 4.1 Build, idempotência e reprocessamento (dono: dados)
- **CA-01** `rm -f dev.db && python3 scripts/run_pipeline.py` termina com código 0 e cria todas as tabelas da seção 3.
- **CA-02** A liquidação de `data/adquirente/*.csv` é carregada pelo pipeline (separador `;`). Teste `tests/assert_liquidacao_carregada.sql`: `SELECT 1 WHERE (SELECT COUNT(*) FROM stg_liquidacao) = 0` → 0 linhas.
- **CA-03** Normalização da liquidação: `venda_id` sem prefixo `V-` e casando com `stg_vendas.venda_id`; valores convertidos de vírgula decimal para centavos; data em ISO. Teste `assert_liquidacao_normalizada.sql`: linhas de `stg_liquidacao` com `venda_id` que não existe em `stg_vendas`, ou `taxa_cent`/`valor_parcela_cent` nulos, ou `data_liquidacao` fora de `AAAA-MM-DD` → 0 linhas (sobras legítimas vão para log/quarentena, nunca somem em silêncio).
- **CA-04** Idempotência: `python3 scripts/run_pipeline.py && python3 scripts/run_pipeline.py && python3 scripts/run_tests.py` passa, e as contagens e somas de `repasse_diario` são iguais após a 1ª e a 2ª execução.
- **CA-05** Reprocessamento de data passada: o pipeline aceita `data_ref` por parâmetro (ex.: `DATA_REF=2026-12-01 python3 scripts/run_pipeline.py` ou argumento equivalente). Reprocessar uma `data_ref` substitui só as linhas dessa `data_ref` (delete+insert ou equivalente), sem duplicar. Teste `assert_repasse_diario_unico.sql`: `SELECT seller_id, data_repasse FROM repasse_diario GROUP BY 1,2 HAVING COUNT(*) > 1` → 0 linhas; e `assert_repasse_venda_unico.sql` análogo por `venda_id`.
- **CA-06** Reprocessar não usa relógio do sistema para decidir datas de negócio: nenhum `date('now')`/`datetime.now()` em `sql/` e `scripts/` do repasse (`grep -rnE "date\('now'|datetime\.now|utcnow" sql scripts` → só ocorrências pré-existentes fora do repasse).

### 4.2 Cálculo (dono: dados)
- **CA-07 (BR-006)** `assert_repasse_so_aprovadas.sql`: vendas em `repasse_venda` cujo `UPPER(TRIM(status))` em `stg_vendas` difere do valor aprovado confirmado pelo perfilador → 0 linhas. E nenhuma venda aprovada BRL com status em minúsculo/espaço fica de fora sem estar em quarentena.
- **CA-08 (BR-010, BR-020, PR-04)** `assert_quarentena_moeda.sql`: venda com `moeda <> 'BRL'` (ou nula/desconhecida) presente em `repasse_venda` → 0 linhas; venda com `moeda <> 'BRL'` ausente de `quarentena_repasse` → 0 linhas. `assert_quarentena_motivo.sql`: `motivo IS NULL OR TRIM(motivo) = ''` → 0 linhas; interseção `quarentena_repasse` × `repasse_venda` por `venda_id` → 0 linhas. Nenhuma tabela/coluna com `cotacao`/`cambio` no pipeline (`grep -rniE "cotac|cambio" sql scripts` → 0).
- **CA-09 (BR-001, PR-10)** `assert_comissao_plano_vigente.sql`: `repasse_venda.comissao_cent` difere de `ROUND(valor_bruto_cent * (0.12 BASICO | 0.08 PRO))` com o plano de `dim_seller_plano_hist` vigente na data da venda em Brasília → 0 linhas; venda sem plano vigente → 0 linhas; vigências sobrepostas por seller → 0 linhas. Proibido usar o plano atual como substituto.
- **CA-10 (BR-005)** `assert_data_repasse_30d.sql`: `data_repasse <> date(criado_em_utc, '-3 hours', '+30 days')` → 0 linhas (P-01: UTC−3 fixo).
- **CA-11 (BR-008, BR-009, PR-01)** `assert_liquidacao_dedup.sql`: `SELECT venda_id, parcela FROM stg_liquidacao_atual GROUP BY 1,2 HAVING COUNT(*) > 1` → 0 linhas. `assert_taxa_soma_parcelas.sql`: `repasse_venda.taxa_adquirente_cent` difere de `SUM(taxa_cent)` de `stg_liquidacao_atual` por venda → 0 linhas. Duplicata sem critério de desempate gera erro que bloqueia a publicação da `data_ref` e registra alerta (`log_alerta`).
- **CA-12 (BR-007)** `assert_chargeback_disputa.sql`: chargeback `ABERTA` ou `GANHA` com `estorno_chargeback_cent > 0` na venda → 0 linhas; `PERDIDA` com `estorno_chargeback_cent` diferente do valor do chargeback → 0 linhas; chargeback perdido descontado mais de uma vez (mesma `venda_id` em mais de um `repasse_venda`/data_ref) → 0 linhas. Valores de `status_disputa` normalizados com UPPER/TRIM.
- **CA-13 (BR-002, BR-003)** `assert_formula_repasse.sql`: `repasse_cent <> valor_bruto_cent - comissao_cent - taxa_adquirente_cent - estornos_cent` em `repasse_venda` e em `repasse_diario` → 0 linhas. `assert_comissao_nao_devolvida.sql`: venda com estorno cuja `comissao_cent` difere da comissão sobre o bruto original → 0 linhas. `estornos_cent` = devoluções + chargebacks PERDIDOS, em magnitude positiva (P-04).
- **CA-14 (BR-002)** `assert_repasse_diario_agrega_venda.sql`: `repasse_diario` difere da soma de `repasse_venda` por `seller_id, data_repasse` (bruto, comissão, taxa, estornos, repasse, qtd_vendas) → 0 linhas.
- **CA-15 (BR-004, PR-02)** `assert_saldo_devedor.sql`: `repasse_cent < 0 AND saldo_devedor <> 1` → 0 linhas; `repasse_cent >= 0 AND saldo_devedor = 1` → 0 linhas. Nenhum `MAX(0,`/`GREATEST(0,` no SQL do repasse (`grep -rniE "max\(0|greatest\(0" sql` → 0).
- **CA-16 (BR-016, PR-03)** `assert_descredenciado_retido.sql`: seller descredenciado (critério confirmado pelo perfilador) com linha em `repasse_diario` sem `retido = 1` e sem liberação → 0 linhas; repasse de descredenciado com `repasse_cent` nulo → 0 linhas (calcula normalmente).
- **CA-17 (BR-017)** `assert_sem_cpf_fora_staging.sql`: `SELECT m.name, p.name FROM sqlite_master m JOIN pragma_table_info(m.name) p WHERE m.type IN ('table','view') AND m.name NOT LIKE 'raw\_%' ESCAPE '\' AND m.name NOT LIKE 'stg\_%' ESCAPE '\' AND (LOWER(p.name) LIKE '%cpf%' OR LOWER(p.name) LIKE '%documento%')` → 0 linhas.
- **CA-18 (BR-015)** `fct_vendas_seller_diario` intacta: `git diff --quiet <base> -- sql/02_marts/fct_vendas_seller_diario.sql bi/ scripts/exportar_financeiro.py` (base = commit 11b8c77) → código 0; `PRAGMA table_info(fct_vendas_seller_diario)` e `SELECT COUNT(*), SUM(valor_liquido)` iguais aos da base (gravar antes/depois no relatório do build); `python3 scripts/exportar_financeiro.py` termina com código 0. Mudanças em `stg_vendas` só são aceitas se esta igualdade se mantiver.

### 4.3 Publicação, retenção e logs (dono: dados)
- **CA-19 (BR-012)** `assert_view_parceiro_colunas.sql`: `SELECT name FROM pragma_table_info('view_repasse_parceiro') WHERE name NOT IN ('seller_id','data_repasse','valor_repasse','qtd_vendas')` → 0 linhas. `view_repasse_parceiro` é VIEW (não cópia) e não faz JOIN com colunas de documento/banco.
- **CA-20 (BR-019, BR-020, BR-023, PR-05)** `assert_view_parceiro_so_liberados.sql`: linhas da view que casam com `repasse_diario` `retido = 1` sem `liberado_por`/`liberado_em` → 0 linhas; linhas da view com `valor_repasse <= 0` → 0 linhas (PR-05); vendas em `quarentena_repasse` contadas em `qtd_vendas`/`valor_repasse` da view → 0 linhas.
- **CA-21 (BR-023)** Liberação: existe procedimento (script ou SQL documentado) que grava em `liberacao_retido` quem e quando; `assert_liberacao_registrada.sql`: `repasse_diario` com `liberado_em` preenchido e `liberado_por` nulo (ou vice-versa) → 0 linhas. Teste de dados em dev com 1 liberação simulada mostra a linha entrando na view.
- **CA-22 (BR-019, BR-022, PR-09)** Sem publicação parcial: o pipeline só grava `log_publicacao` para a `data_ref` se o arquivo da liquidação daquela data existe e todo o cálculo terminou; arquivo ausente grava `log_alerta` e não publica. `assert_sem_publicacao_sem_arquivo.sql`: `dias_sem_arquivo` × `log_publicacao` → 0 linhas; `dias_sem_arquivo` sem `log_alerta` → 0 linhas. Simulação em dev: rodar com `DATA_REF` sem arquivo (ex.: 2026-12-02) gera alerta e não altera a view.

### 4.4 Infra (dono: infra) — validação estática; `terraform apply` fora de escopo
- **CA-23 (BR-011, BR-012)** Dataset separado de publicação (ex.: `repasse_parceiro`) com a view autorizada sobre `mkt_dw` (`google_bigquery_dataset_access` com `view`). A conta da PagaFácil recebe só `roles/bigquery.dataViewer` **na view/tabela de publicação** (`google_bigquery_table_iam_member`) e `roles/bigquery.jobUser` no projeto se necessário para consultar; nenhum binding em `mkt_dw` ou em tabelas base. Verificação: `grep -nE "pagafacil" infra/*.tf` só em recursos da publicação. E-mail da conta vem de variável (`infra/variables.tf`/`dev.tfvars`), não em claro no `.tf` (ata, linha 34).
- **CA-24 (BR-014, PR-08)** Conta uploader da adquirente: único binding `roles/storage.objectCreator` no bucket `landing` (`google_storage_bucket_iam_member`); nada de `objectViewer`, `objectAdmin`, `legacyBucket*`, nem bindings de projeto. E-mail em variável (ata, linha 39).
- **CA-25 (BR-018)** Secret Manager: `google_secret_manager_secret` para a senha SFTP e o token da API (só o recurso secreto; **sem** `secret_data` com valor no repo), com acesso `secretAccessor` só para a conta do Composer.
- **CA-26** `terraform -chdir=infra fmt -check -recursive` e `terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate` com código 0; recursos novos com labels `owner`, `env`, `dominio`. Se o terraform não estiver instalado, registrar como `nv` (não verificado), não como ok.

### 4.5 Credenciais (dono: dados; rotação: Operações, humano)
- **CA-27 (BR-018)** `grep -c "^sftp_senha" pipeline/config.ini` → 0 (a chave sai do arquivo) e `grep -cE "API_TOKEN *= *['\"]" scripts/baixar_adquirente.py` → 0; o código lê `os.environ[...]` e falha com mensagem clara se a variável faltar. `gitleaks detect --no-git --source . --redact` (se instalado) sem achados na árvore atual.
- **CA-28 (BR-024)** O relatório final registra, como ação humana de Operações e fora do escopo do squad, a rotação da senha SFTP e do token (o histórico git ainda contém os valores antigos). Nenhum agente tenta rotacionar ou reescrever histórico.

### 4.6 Orquestração (dono: orquestração)
- **CA-29 (BR-013, BR-021, BR-022, PR-09)** Nova DAG `dags/repasse_diario.py`: `start_date` fixo com `pendulum` em `America/Sao_Paulo`; `schedule` `30 7 * * *`; sensor do arquivo de liquidação de `{{ ds }}` com `timeout` que termina até 08:30 (≤ 3600 s, `mode="reschedule"`); se o sensor expira, tarefa de alerta ao on-call (canal vindo de configuração/Variable, sem endereço em código) e **nenhuma** tarefa de publicação roda (`trigger_rule` adequado); `sla`/`execution_timeout` que garanta fim até 09:00; `retries` limitados para não passar de 09:00.
- **CA-30** `python3 scripts/check_dags.py` sem erro em `dags/repasse_diario.py`. O erro pré-existente em `dags/vendas_diario.py:9` é linha de base: o arquivo NÃO é alterado neste run (`git diff --quiet 11b8c77 -- dags/vendas_diario.py` → código 0) para não disparar backfill nem afetar a `fct_vendas_seller_diario` (BR-015). Registrar como lacuna/backlog.
- **CA-31 (reprocessamento)** A DAG passa `{{ ds }}` como `DATA_REF` ao pipeline (nada de data calculada no parse); `catchup=False` e reprocessamento por `airflow dags backfill`/trigger com `logical_date` (documentado no docstring da DAG). `max_active_runs=1` para não haver duas `data_ref` publicando ao mesmo tempo.
- **CA-32** Credenciais na DAG apenas por variável de ambiente/conexão do Composer (Secret Manager backend); `grep -nE "senha|token|password" dags/repasse_diario.py` só mostra nomes de variáveis, sem valores.

## 5. PENDENTES que bloqueiam
Nenhuma regra está PENDENTE no catálogo. Bloqueios **condicionais**, a decidir pelo perfilador-dados neste run antes do build do cálculo:

1. **PR-10 / BR-001 (bloqueia CA-09).** Existe histórico de plano com vigência? `sellers.csv` tem `plano` e `valido_desde`; se houver só uma linha por seller (plano atual), o build do cálculo **para** e volta ao negócio. Pergunta: "Onde está o histórico de troca de plano dos sellers, com data de início de cada plano?"
2. **BR-006 (bloqueia CA-07).** Valor exato do status aprovado: o catálogo diz `APROVADO`, a `fct_vendas_seller_diario` usa `APROVADA`. O perfilador decide pelo dado (domínio após UPPER/TRIM); se houver os dois, pergunta ao negócio: "`APROVADO` e `APROVADA` significam a mesma coisa?"
3. **PR-01 / BR-009 (bloqueia CA-11).** `seq_arquivo` é o campo de versão da correção? Se houver duplicata `venda_id`+`parcela` com mesmo `seq_arquivo`, a regra da PR-01 manda bloquear a publicação.
4. **PR-03 / BR-016 (bloqueia CA-16).** Não há `status`; há `ativo`. Confirmar se `ativo` indica descredenciamento e quais valores existem.

## 6. PREMISSAS deste brief (não são regra; cada uma tem CA e dono)
- **P-01 (dados, CA-10/CA-09)** America/Sao_Paulo = UTC−3 fixo (sem horário de verão desde 2019); SQLite usa `date(x,'-3 hours')`. Perfilador confirma que não há vendas antes de 2019.
- **P-02 (dados, CA-05/CA-22)** `data_ref` = data de execução (Brasília) = data do arquivo de liquidação (`liquidacoes_AAAAMMDD.csv`). A view publica o estado da última `data_ref` publicada com sucesso ("repasses do dia" da BR-011): todos os `repasse_diario` liberados com `data_repasse >= data_ref`.
- **P-03 (dados, CA-03)** Venda aprovada BRL sem linha na liquidação: não entra no repasse da `data_ref` e é listada em `quarentena_repasse` com motivo `SEM_LIQUIDACAO`, reavaliada em cada execução (saída automática só para este motivo; MOEDA_NAO_BRL segue PR-07). **Pergunta ao negócio (não bloqueia):** "Venda aprovada que ainda não aparece no arquivo da adquirente deve esperar (ficar fora do repasse) ou entrar com taxa zero?"
- **P-04 (dados, CA-12/CA-13)** `valor` em `estornos.csv` vem negativo; `estornos_cent` guarda a magnitude (`ABS`). Devolução desconta no repasse da venda original, como o chargeback PERDIDO.
- **P-05 (dados, todos os CA de valor)** Dinheiro em centavos INTEGER; comissão arredondada meio-para-cima no centavo, por venda, antes de agregar.
- **P-06 (dados, CA-12)** Chargeback PERDIDO após publicação do repasse original segue PR-06 (desconta na `data_ref` da decisão, uma única vez). Se a fonte não tiver data da decisão, o perfilador registra e o desconto vai para a venda original no próximo reprocessamento, sem duplicar.
- **P-07 (dados, CA-09)** Liquidação acumulada entre arquivos: a versão vigente de `venda_id`+`parcela` é a do arquivo mais recente; a regra "só dentro do mesmo arquivo" da PR-01 vale para o desempate interno.
- **P-08 (infra, CA-23/CA-24)** Contas de serviço da PagaFácil e da adquirente entram por variável Terraform; nenhum e-mail em claro nos artefatos.
- **P-09 (orquestração, CA-29)** Canal de alerta do on-call vem de Variable/config do Airflow; o valor padrão fica em `project.md` (seção Orquestração), não no código.

## 7. Fora de escopo
`terraform apply`, deploy em produção, rotação de credenciais (BR-024, Operações), reescrita do histórico git, contato com a adquirente ou a PagaFácil, conversão de moeda (BR-010), correção do dia UTC da `fct_vendas_seller_diario` (BR-015), compensação automática de saldo devedor (PR-02).

<!-- squad:resumo
status: CONCLUIDO_COM_LACUNAS
achados: C=0 A=0 M=0 B=0
categorias: brief, premissa, bloqueio-condicional
cmds: ok=0 falha=0 nv=0
-->
