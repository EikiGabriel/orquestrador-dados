# Testes adversariais (caixa-preta)

Dono: testador-adversarial. Escritos a partir do brief (CA-n), das regras (`.squad/context/regras.md`) e da seção
Contrato do plano, **sem ler a implementação**. Engenheiros não editam esta pasta: se discordarem de um teste,
contestem pelo protocolo (§6).

Todos os comandos rodam na raiz do repo e **exigem** `SALT_CLIENTE_ID` (BR-013). Em dev: `env SALT_CLIENTE_ID=salt-de-dev`.

## 1. Testes SQL (rodam no gate `data.test` / `data.test.adv`)

```bash
env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial   # só os adversariais
env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py                     # suíte inteira (inclui esta pasta)
# contra outro banco (ex.: temporário):
env SALT_CLIENTE_ID=salt-de-dev PIPELINE_DB=/tmp/x.db python3 scripts/run_tests.py tests/adversarial
```

Cada `.sql` é somente leitura e passa quando retorna 0 linhas. Ao falhar, devolve só `pedido_id`, `dia`, números,
rótulos ou `cliente_id` em formato de hash. Um `cliente_id` fora do formato é mascarado, então **nunca sai CPF**.
Eles dependem da função `hmac_cliente(digitos)` que o `run_tests.py` registra (contrato).

| Arquivo | Garante |
|---|---|
| adv_fct_reconcilia_raw.sql | CA-4/5/6/7a/11 · BR-001..004,008,009: fct = recálculo independente a partir do raw (centavos por texto, CPF por varredura de caracteres, última versão, UTC-3) |
| adv_dim_reconcilia_raw.sql | CA-10/13 · BR-006/010/PR-3/PR-4: dim = recálculo por `hmac_cliente`, diferença zero nos dois sentidos |
| adv_stg_contrato.sql | CA-6/7/12 · BR-003/004/009: stg = última versão normalizada, nenhum pedido descartado, tipos |
| adv_sem_empate_conflitante.sql | CA-15 · BR-012/PR-1 (leitura ESTRITA, iter1): empate conflitante em QUALQUER atualizado_em_utc aponta o pedido_id |
| adv_raw_valor_formato.sql | CA-8 · PR-2/PB-1: valor do raw segue `^[0-9]+\.[0-9]{2}$` |
| adv_tipos_e_formatos.sql | CA-7b/23: typeof integer, `dia` ISO válido, `valor_total` = texto exato dos centavos, cliente_id 64 hex minúsculo, recorrente 0/1 |
| adv_schema_contrato.sql | CA-23/9a: colunas exatamente as do contrato em fct/dim (tabelas fora de `fct_`/`dim_`, como `ctl_carga_raw`, não entram) |
| adv_consumo_sem_cpf.sql | CA-9a · BR-005: nenhuma coluna `cpf`/`documento` em fct_/dim_ (tabelas e views), cliente_id ≠ CPF |
| adv_grao_unico.sql | grão único em fct (dia), dim (cliente_id), stg (pedido_id) |
| adv_recorrente.sql | CA-14 · BR-011 |
| adv_valores_exatos_dev.sql | CA-3/18 (+casos 1003/1005/1006/1007/1008): valores literais do brief e raw = 11 linhas |
| adv_dim_valores_exatos_dev.sql | CA-19: (4,5,19999), valores por cliente, ausentes, só 1 recorrente |
| adv_status_dominio.sql | CA-12 · BR-009/BR-001/PR-13 (iter2): todo status do raw, em **qualquer** versão, após `UPPER(TRIM())` (TRIM padrão, só U+0020) está em {PAGO,CANCELADO,ESTORNADO,PENDENTE} e não é NULL. Retorna **só** `pedido_id` (nunca o status) |
| adv_ctl_carga_raw.sql | CA-3 · Contrato iter2 (RT-3c): `ctl_carga_raw` tem exatamente 1 linha, `linhas_csv INTEGER NOT NULL` (declaração e valor) e `= COUNT(*)` do raw (não acumulou nem perdeu linhas) |

Os dois `*_exatos_dev.sql` só valem quando o raw tem exatamente o conjunto de linhas do CSV de dev (guarda
`eh_dev`). Com CSV mutado eles se desligam, e os de reconciliação continuam valendo.

## 2. Sondas executáveis (passo EXECUTAR; não fazem parte do gate data.test)

```bash
python3 tests/adversarial/sondas.py --listar
python3 tests/adversarial/sondas.py              # todas (P01..P13), exit 1 se houver FALHA
python3 tests/adversarial/sondas.py --so P03,P05 # só algumas
python3 tests/adversarial/sondas.py --autoteste  # valida os .sql daqui contra um banco de referência próprio
                                                 # + ~50 mutações (cada uma tem de ser reprovada), checagem
                                                 # de pedido_id exato em adv_status_dominio e controles
                                                 # negativos (nenhum .sql pode reprovar). Não executa a implementação
```

As sondas definem o próprio `SALT_CLIENTE_ID` (`salt-de-dev`, mais `salt-adv-outro-7f3a` na P09) e criam CSV e
banco num diretório temporário, passados via `PIPELINE_CSV`/`PIPELINE_DB`. Elas recusam apontar para `dev.db` ou
`data/raw/pedidos.csv` e conferem, por sha256, que esses dois arquivos continuam iguais ao final. A saída
capturada é redigida (CPF e salt viram `<CPF>` e `<REDIGIDO>`). Se CPF ou salt aparecer no stdout/stderr de qualquer
processo, a sonda registra a FALHA `*/vazamento-saida`.

| Sonda | CA / regra | O que faz |
|---|---|---|
| P01 | CA-1/2/9/10/16f/18/19/20d | build limpo; fct/dim = referência Python independente (HMAC próprio) e literais do brief; raw fiel ao CSV; varre todo fct_/dim_ por CPF, sha256/md5/sha1 sem chave e HMAC com chave vazia; salt fora do arquivo do banco; run_tests passa |
| P02 | CA-3 | 3 execuções no mesmo banco: fct/dim/stg idênticos, raw = 11, run_tests passa |
| P03 | CA-15, BR-012, PB-4 | conflito 1002 (CANCELADO no mesmo timestamp): pipeline aborta com 1002, sem marts (banco novo) e marts intactos (banco existente); conflito inserido no raw é pego por run_tests (todos e adv); controle ` pago ` não gera conflito; empate só em versão antiga também aborta e é pego por run_tests (BR-012 estrita, FALHA) |
| P04 | CA-12, BR-009 | ` Pago ` e `pAGO  ` contam como PAGO |
| P05 | CA-8, PR-2, PB-1 | `10.999`, `''`, `abc`, `1,50`, `19.9`, `-5.00` e extras (`+5.00`, `.50`, `5.`, espaços, `1e2`, dígitos arábicos, `\n`, ...): aborta com pedido_id, nada publicado, marts anteriores intactos; injetado no raw → run_tests reprova com 1002 |
| P06 | CA-7d, BR-004, RT-2 | 0.10+0.20 = 30; valor acima de 2^53 centavos; 10×0.10 = 100; `007.50`. **Overflow (iter2):** `99999999999999999999.00`, `92233720368547758.08` (2^63 centavos), `100000000000000000000000.00` e soma que estoura (2^63-1 + 0.10 no mesmo dia) → exit≠0, nada publicado, banco existente com sha256 igual; `92233720368547758.07` sozinho no dia (sem 1001 e 1005, que caem em 2026-11-01 no UTC-3): publica exato, com fct/dim reconciliadas e suíte adv verde, ou rejeita (AVISO) |
| P07 | CA-16, BR-013 | sem SALT ou SALT vazio: exit≠0, banco não criado; banco existente com sha256 igual; run_tests sem salt exit≠0 |
| P08 | CA-20, PB-2/3 | `2026-11-02` filtra o resumo; injeção, `2026-13-45`, `2026-02-30`, `20261102` etc. → exit≠0, sem resumo e banco intocado |
| P09 | CA-10 | outro salt muda todos os ids; run_tests com salt diferente do build reprova |
| P10 | CA-5/10/11, PR-4 | CPF sem pontuação, com espaços ou com outros separadores vira o mesmo cliente; `00012` sem zero-padding; `.-` = não identificado; virada 02:59:59Z/03:00Z e de ano; dia = criação; versão nova antes da antiga no arquivo |
| P12 | CA-12, BR-009/001, PR-13 | status `QUITADO`, `PAGO\t`, `''`, `PAG0`, NBSP antes/depois, `\tPAGO`, `PAGO\n`, `PAGOS`, `CANCELADA`, `P A G O`; inválido só na versão **antiga** do 1003; `PENDENT` no 1009 → **exit 3**, saída com o pedido_id e **sem** o status, banco novo sem marts, banco existente com sha256 igual. Controles (exit 0, marts = referência, CA-18 inalterado): ` Pago `, `PAGO ` (TRIM remove U+0020, então é PAGO), `pago`, `  pAgO`, ` pendente `, `Estornado `, ` cancelado`. Status inválido/NULL injetado no raw → run_tests (todos e adv) reprova com o pedido_id |
| P13 | Contrato iter2 (RT-6) | com `<destino>.lock` travado (flock exclusivo, não bloqueante): banco existente → exit 2 e sha256 igual; banco novo → exit 2 sem marts; lock liberado → exit 0 |
| P14 | Contrato iter3 RT-14, ORQ-008, SEC-010 | PIPELINE_DB como link absoluto, relativo, em cadeia e pendente: exit 0, o link continua link e o alvo recebe a fct recalculada (run_tests pelo link verde); flock em `<alvo>.lock` bloqueia a execução via link (exit 2, alvo intacto); `.lock` plantado como symlink (para vítima, pendente, para o próprio banco, banco novo, via link) → exit 2, sem traceback, vítima/banco intactos, alvo pendente não criado |
| P15 | Contrato iter3 RT-15, SEC-009, REV-007 | pedido_id com CPF (formatado, 11 dígitos, no meio de `PED-…-X`), `\n`/`\r` forjando linha, ESC ANSI, NUL/TAB/DEL/0x85 e 5000 caracteres, nas barreiras de valor e de status: exit 3, sem traceback, nada publicado, sem caractere de controle nem linha forjada no stderr, CPF mascarado, id truncado; CPF colado em letras ou com `/` → AVISO (ADV-006); valor com 4301, 5000, `5000.00` e 100k dígitos → exit 3 com 1002, banco existente intacto; `0`×5000+`1.00` → publica exato ou exit 3 |
| P11 | BR-003, cabeçalho | linhas em ordem inversa; colunas reordenadas (rejeita ou carrega por nome); coluna `valor` ausente → exit≠0; BOM (AVISO) |

P01 também confere `ctl_carga_raw = [(11, 'integer')]` declarada `INTEGER NOT NULL`.
As verificações de "banco existente intacto" usam uma cópia nova do banco íntegro por caso, para que um caso não
contamine o seguinte. As linhas `GUARDA/*` só dizem "foi alterado!" quando o sha256 mudou de fato (REV-004).

Níveis: **FALHA** é critério do brief ou contrato violado (vira achado ADV-, ALTA). **AVISO** é comportamento não
especificado, só registrado.

## 3. Sondagem de mutação no dev (passo EXECUTAR)
Adulterar só o resultado no `dev.db`, rodar `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` e depois
**reconstruir** com o gate `data.build` (`rm -f dev.db && env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py`).
As mutações usadas estão em `MUTACOES` no `sondas.py`. Rode também com `tests/` sem esta pasta para medir a suíte
dos engenheiros.
