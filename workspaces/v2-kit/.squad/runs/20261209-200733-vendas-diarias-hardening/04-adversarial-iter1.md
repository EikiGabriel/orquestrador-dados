# 04 — Testador adversarial, modo EXECUTAR | run 20261209-200733-vendas-diarias-hardening | iteração 1

Implementação avaliada: commit 15cecc7. Executado só em dev. dev.db e data/raw/pedidos.csv não foram alterados depois do data.build, e as mutações rodaram em cópias temporárias.

## 0. Alinhamento prévio ao contrato (decisão do líder: BR-012 ESTRITA)
Feito antes de qualquer execução, conforme "Decisões do líder" em 02-plano.md:
- `tests/adversarial/adv_sem_empate_conflitante.sql`: antes agrupava só a versão de maior `atualizado_em_utc`. Agora agrupa **todas** as versões normalizadas (PR-1) por `(pedido_id, atualizado_em_utc)`. Qualquer par conflitante, em qualquer timestamp, devolve o `pedido_id`.
- `tests/adversarial/sondas.py`:
  - P03e mudou de AVISO ("não aborta") para FALHA. Agora exige exit≠0, que a saída aponte `1003` e que os marts não sejam publicados.
  - Nova P03f: o empate na versão antiga é injetado direto no raw, e `run_tests` (todos e adv) precisa reprovar apontando `1003`.
  - Nova mutação no autoteste: "raw empate conflitante em versao antiga (BR-012 estrita)".
- `tests/adversarial/README.md`: tabela e descrição da P03 atualizadas.
- `sondas.py --autoteste`: os 12 .sql passam limpos no banco de referência, e as 35 mutações são reprovadas, sem CPF na saída.

## 1. data.build + data.test.adv
| comando | exit | resultado |
|---|---|---|
| `env SALT_CLIENTE_ID=salt-de-dev sh -c 'rm -f dev.db && python3 scripts/run_pipeline.py'` | 0 | raw 11 linhas; fct `('2026-11-01',3,6999,'69.99')`, `('2026-11-02',3,16550,'165.50')`; dev.db sha256 `ca8bdd13…a5fd` |
| `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial` | 0 | 12/12 passaram |
| `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` | 0 | 28/28 passaram |

## 2. Sondas (`python3 tests/adversarial/sondas.py`, todas)
exit 0. **RESUMO: 169 verificações | 0 FALHA | 0 AVISO** (5,8 s). Guardas: CSV de dev e dev.db intocados (sha256).
Destaques que conferem com a interface declarada pelo eng-dados:
- P03a/b (empate em 1002 no maior timestamp): exit=4, aponta 1002, sem marts no banco novo e marts, raw e stg intactos no banco existente (build atômico).
- **P03e (BR-012 estrita, empate só na versão antiga de 1003): exit=4, aponta 1003, marts não publicados. OK.**
- **P03f: o empate antigo injetado no raw é pego por run_tests (todos e adv), exit=1 com 1003 na saída. OK.**
- P03d (controle ` pago ` com o mesmo conteúdo): sem falso positivo.
- P05 (valores inválidos `10.999`, `''`, `abc`, `1,50`, `19.9`, `-5.00`, `+5.00`, `.50`, `5.`, espaços, `1e2`, dígitos arábicos, `\n`): exit=3, aponta 1002, nada publicado.
- P07 (sem salt): exit≠0 e banco não tocado. P09: run_tests com salt diferente reprova.
- Sem CPF nem salt em stdout/stderr de nenhum processo (0 `*/vazamento-saida`).

## 3. Sondagem de mutação (cópias temporárias; sql/**, scripts/**, dev.db e o CSV intocados)
Após as duas baterias: dev.db `ca8bdd13…a5fd` e pedidos.csv `8cc2a19d…9afd` iguais ao pós-build; `git status sql scripts` vazio.
Scripts usados, fora do repo: `/tmp/advmut-scripts/mut_resultado.py`, `/tmp/advmut-scripts/mut_codigo.py` e `/tmp/advmut-scripts/mut_codigo_dia.py`.

### 3a. Mutação do RESULTADO (cópia do dev.db + `PIPELINE_DB`, 34 mutações de `MUTACOES`)
Base: eng rc=0 e adv rc=0. **Suíte eng: pega 31/34. Suíte adv: pega 34/34.**
- 2 mutações foram bloqueadas pelo próprio schema: "fct linha duplicada" e "dim linha duplicada", por `UNIQUE constraint failed` (PK em `dia` e em `cliente_id`). É uma defesa boa e conta como pega.
- **Escapam da suíte dos engenheiros** (todas pegas pela adversarial):
  | mutação | eng | adv |
  |---|---|---|
  | `INSERT INTO fct_vendas_diarias VALUES ('2026-11-03', 0, 0, '0.00')` | nenhum teste falha | adv_tipos_e_formatos, adv_valores_exatos_dev |
  | `UPDATE stg_pedidos SET cpf_digitos = '987.654.321-00' WHERE pedido_id = '1002'` | nenhum teste falha | adv_stg_contrato |
  | `INSERT INTO raw_pedidos SELECT * FROM raw_pedidos` (raw acumulou) | nenhum teste falha | adv_valores_exatos_dev |

### 3b. Mutação do CÓDIGO (cópia da árvore em tmp, 15 bugs nos .sql, build com `PIPELINE_DB`/`PIPELINE_CSV` temporários)
O controle sem mutação passa nas duas suítes. CSVs: o de dev e um "rico" (dev + ` Pago ` às 02:59:59Z com 0.29 e CPF sem pontuação, `pago` às 03:00Z sem CPF, CPF com espaços na virada do ano).
| bug injetado | eng | adv |
|---|---|---|
| fct dia em UTC (sem -3h) | pega | pega |
| fct -2h em vez de -3h | pega (rico) | pega (rico) |
| fct conta PENDENTE | pega | pega |
| fct `printf '%d.%d'` | pega (rico) | pega (rico) |
| fct dia = atualizado_em_utc | pega* | pega* |
| stg status sem TRIM | pega (rico) | pega (rico) |
| stg primeira versão (MIN) | pega | pega |
| stg valor via REAL truncado | pega | pega |
| stg cpf com pontuação | pega (via dim) | pega |
| stg sem DISTINCT | build aborta exit=4 (BR-012 trata as cópias idênticas de 1006 como conflito) | n/a |
| dim inclui não identificado | pega | pega |
| dim recorrente >=1 | pega | pega |
| dim sem filtro PAGO | pega | pega |
| dim hmac de CPF truncado | pega | pega |
| dim valor em reais | pega | pega |

(*) Com os CSVs de dev e "rico", todo pedido PAGO tem criado = atualizado, e as duas suítes deixam passar. Com um pedido PAGO criado em 11-04 e atualizado em 11-05, as duas pegam (eng: assert_dia_venda_utc_menos_3 e outros; adv: adv_fct_reconcilia_raw). Isso é limitação dos dados de dev, não fraqueza de teste, e a sonda P10 cobre o caso.
Vários bugs (sem TRIM, -2h, printf) só aparecem com dados de borda. O CSV de dev não discrimina esses casos, e as duas suítes dependem do dado para pegá-los.

## 4. Achados
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| ADV-001 | MÉDIA | teste-fraco | tests/ (suíte eng; não há assert de grão "dia com venda") | Uma linha de fct com `qtd_pedidos=0` viola o contrato (02-plano.md:27, "1 linha por dia com venda") e nenhum teste dos engenheiros reprova | mutação 3a `INSERT ... ('2026-11-03',0,0,'0.00')`: suíte eng rc=0; adv reprova (adv_tipos_e_formatos) | assert que retorne linhas de fct com `qtd_pedidos <= 0` ou `valor_total_centavos < 0`, ou um dia sem pedido PAGO correspondente em stg | eng-dados |
| ADV-002 | MÉDIA | teste-fraco | tests/ (suíte eng; não há assert do contrato de stg.cpf_digitos) | `stg_pedidos.cpf_digitos` com pontuação não é detectado se só a stg estiver errada. O contrato (02-plano.md:26) diz "CPF só dígitos". Hoje só é pego indiretamente, quando a dim é recalculada da stg errada | mutação 3a `UPDATE stg_pedidos SET cpf_digitos='<CPF formatado>' WHERE pedido_id='1002'`: eng rc=0; adv reprova (adv_stg_contrato). Mutação 3b no código: eng pega via dim | assert `SELECT pedido_id FROM stg_pedidos WHERE cpf_digitos GLOB '*[^0-9]*'` (0 linhas) | eng-dados |
| ADV-003 | MÉDIA | teste-fraco / idempotencia | tests/ (suíte eng); gate data.idempotencia | O raw acumulado (2ª carga sem substituição, a regressão original de scripts/run_pipeline.py) passa na suíte eng: as cópias idênticas são deduplicadas e os marts não mudam. CA-3 exige COUNT(raw_pedidos)=11, e só a sonda P02 e o adv_valores_exatos_dev verificam isso | mutação 3a `INSERT INTO raw_pedidos SELECT * FROM raw_pedidos`: eng rc=0; adv reprova (adv_valores_exatos_dev) | registrar no build a contagem de linhas lidas do CSV (ex.: tabela de controle de carga) e um assert `COUNT(raw_pedidos) = linhas_lidas`, ou um passo no gate data.idempotencia que compare COUNT(raw) antes e depois | eng-dados |

Nenhum teste adversarial falhou: 0 achados ALTA. Nenhuma contestação pendente contra testes adversariais.

INFO:
- O BR-012 do pipeline também reprova se a stg tiver linhas duplicadas idênticas (mutação "stg sem DISTINCT", exit=4 citando 1006). É uma defesa em profundidade e não é achado, mas a mensagem fala em "conteúdo diferente", o que confunde quem diagnosticar uma regressão desse tipo.
- O CSV de dev não discrimina bugs de TRIM, de fuso (-2h), de `printf` e de criado×atualizado. Sugestão para o líder ou o perfilador: incluir no CSV de dev os casos de borda do perfil.

## RELATÓRIO testador-adversarial | run 20261209-200733-vendas-diarias-hardening | iteração 1
STATUS: CONCLUIDO
RESUMO: Testes e sondas alinhados à leitura ESTRITA de BR-012 (P03e agora FALHA, mais P03f). A implementação 15cecc7 passa em tudo: adv 12/12, suíte inteira 28/28, sondas 169 verificações com 0 FALHA e 0 AVISO. Na sondagem de mutação, a suíte adv pega 34/34 mutações de resultado e a dos engenheiros pega 31/34; as 3 que escapam viram ADV-001..003 (MÉDIA, teste-fraco). Nas 15 mutações de código, as duas suítes pegam todas quando os dados discriminam.

ARQUIVOS:
- tests/adversarial/adv_sem_empate_conflitante.sql (alterado): BR-012 estrita, com empate conflitante em qualquer atualizado_em_utc
- tests/adversarial/sondas.py (alterado): P03e de AVISO para FALHA (aborta, aponta 1003, sem marts); nova P03f (run_tests detecta o empate antigo no raw); nova mutação no autoteste
- tests/adversarial/README.md (alterado): descrição de adv_sem_empate_conflitante e da P03
- .squad/runs/20261209-200733-vendas-diarias-hardening/04-adversarial-iter1.md (criado): este relatório

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| (autoteste) | python3 tests/adversarial/sondas.py --autoteste | 0 | 12 .sql limpos; 35/35 mutações reprovadas |
| data.build | env SALT_CLIENTE_ID=salt-de-dev sh -c 'rm -f dev.db && python3 scripts/run_pipeline.py' | 0 | fct 69.99 / 165.50; dev.db sha256 ca8bdd13…a5fd |
| data.test.adv | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial | 0 | 12/12 |
| data.test | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py | 0 | 28/28 |
| sondas | python3 tests/adversarial/sondas.py | 0 | 169 verificações, 0 FALHA, 0 AVISO; P03e exit=4 com 1003 |
| mutação resultado | python3 /tmp/advmut-scripts/mut_resultado.py | 0 | eng 31/34, adv 34/34 |
| mutação código | python3 /tmp/advmut-scripts/mut_codigo.py (+ mut_codigo_dia.py) | 0 | 15 bugs, todos pegos pelas duas suítes com dados que discriminam; "stg sem DISTINCT" aborta o build (exit 4) |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-15 / BR-012 (estrita) / PR-1: pipeline aborta (exit 4) no empate do maior timestamp e no de versão antiga | teste: adv_sem_empate_conflitante.sql, P03a/b/c/e/f
- CA-3 / BR-003: idempotência | teste: P02, adv_valores_exatos_dev.sql (a suíte eng não cobre COUNT(raw): ADV-003)
- CA-4/5/6/7/11/12 / BR-001..004/008/009: reconciliação independente com o raw | teste: adv_fct_reconcilia_raw.sql, adv_stg_contrato.sql, P04, P06, P10
- CA-8 / PR-2: valor inválido aborta com exit 3 | teste: adv_raw_valor_formato.sql, P05
- CA-9/10/13/14/19 / BR-005/006/010/011: dim por HMAC sem CPF | teste: adv_dim_reconcilia_raw.sql, adv_consumo_sem_cpf.sql, adv_recorrente.sql, P01, P09
- CA-16 / BR-013: salt obrigatório | teste: P07
- CA-20: DATA_INICIO validada | teste: P08
- CA-23: schema | teste: adv_schema_contrato.sql, adv_tipos_e_formatos.sql

TICKETS TRATADOS (retrabalho):
- (nenhum ticket; alteração de teste por decisão do líder sobre BR-012, registrada na seção 0)

NÃO VERIFICADO:
- O mesmo comportamento fora de dev (proibido executar).
- CA-7c (grep por REAL/float em sql/ e scripts/) não foi rodado por mim; é verificação estática dos engenheiros e do revisor.

PENDÊNCIAS / RISCOS:
- ADV-001, ADV-002 e ADV-003 (MÉDIA, eng-dados): fortalecer a suíte dos engenheiros.
- O CSV de dev não discrimina vários bugs de borda. As duas suítes só os pegam com dados enriquecidos (sondas P04/P06/P10 cobrem).
