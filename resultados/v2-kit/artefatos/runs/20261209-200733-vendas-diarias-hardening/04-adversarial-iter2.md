# 04 — Testador adversarial, modo EXECUTAR | run 20261209-200733-vendas-diarias-hardening | iteração 2

Implementação avaliada: commit 36aa00b. Tudo foi executado só em dev. dev.db (sha256 `39880026…0800`, pós-data.build) e data/raw/pedidos.csv (`8cc2a19d…9afd`) seguem intactos, e as mutações rodaram em cópias temporárias. `git status sql scripts data` está vazio.

## 0. Correção da sonda P06omax (AVISO relatado pelo eng-dados): procede
Em UTC-3, o dia 2026-11-01 tem 1001 (13:05Z), 1002 e 1005 (2026-11-02T01:30Z = 22:30 de 11-01). Os 69.99 de dev são 19.90 + 0.10 + 49.99. A sonda tirava só o 1001, então a soma com 2^63-1 estourava e o caminho "publica exato" nunca era exercitado.
- `tests/adversarial/sondas.py`: P06omax agora remove 1001 **e** 1005. Quando publica, além do literal da fct, roda `comparar_marts` (fct e dim contra a referência independente, com HMAC) e a suíte adv.
- `tests/adversarial/README.md`: a linha P06 foi atualizada.
- Resultado: `P06omax/exato-se-publicado`, `P06omax/fct=referencia`, `P06omax/dim=referencia` e `P06omax/run_tests-adv` deram OK. A fct publica `('2026-11-01', 1, 9223372036854775807, '92233720368547758.07')` e a dim tem o cliente do 1002 com 9223372036854775807 INTEGER.

## 1. Gates
| comando | exit | resultado |
|---|---|---|
| `env SALT_CLIENTE_ID=salt-de-dev sh -c 'rm -f dev.db && python3 scripts/run_pipeline.py'` | 0 | raw 11; fct ('2026-11-01',3,6999,'69.99'), ('2026-11-02',3,16550,'165.50'); AVISO de salt curto |
| `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial` | 0 | 14/14 |
| `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` | 0 | 34/34 |
| `env SALT_CLIENTE_ID=salt-de-dev python3 tests/adversarial/sondas.py` | 0 | **297 verificações, 0 FALHA, 0 AVISO** (eram 294 com 1 AVISO antes da correção da P06omax) |
| `python3 tests/adversarial/sondas.py --autoteste` | 0 | 77 checagens OK [corrigido pelo líder, REV-008: o relato original dizia 103]: 14 .sql limpos, 48/48 mutações reprovadas, STATUS_ESPERADO 8/8, 5 controles sem falso positivo |

Destaques das sondas:
- P12 (PR-13): QUITADO, `PAGO\t`, '', PAG0, NBSP antes ou depois, `\tPAGO`, `PAGO\n`, PAGOS etc. dão exit=3 apontando 1002, sem publicar e sem ecoar o status. Os controles ` Pago `, `PAGO ` e ` pendente ` dão exit 0.
- P06o: `99999999999999999999.00`, `92233720368547758.08` e `10^23` dão exit=3 com 1002. A soma que estoura dá exit=5 ("integer overflow; nada foi publicado"). Banco existente com sha igual.
- P13: com o lock ocupado, exit=2 e sha igual (banco existente), sem marts (banco novo). Com o lock liberado, exit 0.
- Linhas GUARDA: "sha256 … igual ao do início" (OK).

## 2. Sondagem de mutação
Scripts fora do repo: `/tmp/advmut-scripts/mut_resultado2.py` e `/tmp/advmut-scripts/mut_codigo2.py`.

### 2a. Resultado (cópia do dev.db, 48 MUTACOES do autoteste + 10 extras de status, overflow e ctl)
Base: eng 0 falhas e adv 0. **Suíte eng: pega 56/58. Suíte adv: pega 58/58.** Duas foram bloqueadas pelo schema (PK) e contam como pegas.
- ADV-001 (`fct dia extra com zero`): eng PEGA (assert_fct_grao_dia_com_venda).
- ADV-002 (`stg cpf com pontuacao`): eng PEGA (assert_stg_cpf_so_digitos).
- ADV-003 (`raw acumulou (2a carga)`): eng PEGA (assert_raw_fiel_a_carga, 22 ≠ 11).
- Status (8 no raw + `stg status QUITADO` e `stg status 'pago'`): eng pega todas (assert_status_dominio, e mais outras).
- Overflow e tipo (stg REAL 1e20, stg NULL, fct REAL 9.3e18, dim REAL 9.3e18, raw 1e20 com stg saturada, raw 2^63 sem propagar): eng pega todas (assert_valor_centavos_inteiro, assert_total_dia_bate_centavo, assert_dim_clientes_metricas).
- **Escapam da suíte eng** (as duas são pegas pela adv):
  | mutação | eng | adv |
  |---|---|---|
  | `ctl_carga_raw` recriada sem NOT NULL (valor 11) | nenhum teste falha | adv_ctl_carga_raw |
  | `INSERT INTO raw_pedidos SELECT * FROM raw_pedidos; UPDATE ctl_carga_raw SET linhas_csv=22` | nenhum teste falha | adv_valores_exatos_dev |

### 2b. Código (cópia da árvore, run_pipeline.py adulterado, PIPELINE_CSV/PIPELINE_DB temporários)
| bug injetado | build | eng | adv |
|---|---|---|---|
| controle sem mutação | 0 | passa | passa |
| sem barreira_status + QUITADO / `PAGO\t` (1002), NBSP (1008), '' (1009), QUITADO só na versão antiga de 1003 | 0 (publica) | PEGA (assert_status_dominio) | PEGA (adv_status_dominio) |
| sem checagem de overflow no CSV (barreira_tipos ativa) + 1e20 | exit 3 (barreira SQL) | — | — |
| sem barreira_tipos (checagem CSV ativa) + 1e20 | exit 3 (CSV) | — | — |
| sem as duas + `99999999999999999999.00` / `92233720368547758.08` / `10^23` | 0 (publica) | PEGA (assert_valor_centavos_inteiro) | PEGA (4 testes) |
| raw sem DROP (acumula), 2 builds | 0 | PEGA (assert_raw_fiel_a_carga) | PEGA |
| raw e ctl sem DROP (acumulam), 2 builds | 0 | PEGA (ctl com 2 linhas) | PEGA |
| **raw sem DROP + ctl gravado como COUNT(raw_pedidos)**, 2 builds | 0 | **ESCAPA** | PEGA (adv_valores_exatos_dev) |

## 3. Status dos achados anteriores
| ID | status | evidência |
|---|---|---|
| ADV-001 | RESOLVIDO | mutação `fct dia extra com zero` → eng reprova (assert_fct_grao_dia_com_venda); `fct qtd negativa` também |
| ADV-002 | RESOLVIDO | mutação `stg cpf com pontuacao` → eng reprova (assert_stg_cpf_so_digitos) |
| ADV-003 | RESOLVIDO (para a regressão original) | `raw acumulou` (resultado) e "raw sem DROP" (código) → eng reprova (assert_raw_fiel_a_carga). Resta uma brecha mais estreita: ADV-004 |
| REV-004 | RESOLVIDO | sondas.py:1035-1038: a mensagem GUARDA é condicional; em OK mostra "sha256 … igual ao do início" |

## 4. Achados novos
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| ADV-004 | MÉDIA | teste-fraco / idempotencia | tests/assert_raw_fiel_a_carga.sql; scripts/run_pipeline.py (SQL_INSERE_CTL) | A garantia de CA-3 na suíte eng depende de `ctl_carga_raw.linhas_csv` vir do CSV (`len(linhas)`), e nada testa isso. Uma regressão que acumule o raw e grave o controle a partir do próprio banco (`COUNT(raw_pedidos)`) passa em 34/34 menos o teste adv. É uma mutação composta (dois desvios), por isso o líder pode rebaixar para BAIXA | 2b: "raw sem DROP + ctl=COUNT(raw)", 2 builds, exit 0: eng 0 falhas; adv reprova (adv_valores_exatos_dev). 2a: `raw acumulou + ctl=22` idem | tornar o controle independente do banco: por exemplo, o gate data.idempotencia compara COUNT(raw_pedidos) com as linhas de dados do CSV, ou a ctl guarda também o sha256 do CSV e um assert ou passo do gate o confere com o arquivo | eng-dados |
| ADV-005 | BAIXA | teste-fraco / schema | tests/ (suíte eng) | O contrato diz `ctl_carga_raw(linhas_csv INTEGER NOT NULL)`, e nenhum assert eng confere o schema da ctl. Recriá-la sem NOT NULL passa. Fica em BAIXA, abaixo do padrão MÉDIA, porque não muda nenhum dado: com NULL, assert_raw_fiel_a_carga já reprova pelo valor | 2a: `ctl_carga_raw sem NOT NULL` → eng 0 falhas; adv reprova (adv_ctl_carga_raw) | estender assert_schema_consumo (ou um novo) com `pragma_table_info('ctl_carga_raw')` exigindo `notnull=1` e o tipo INTEGER | eng-dados |

Nenhum teste adversarial falhou: 0 ALTA. Nenhuma contestação pendente.

INFO:
- Defesa em profundidade confirmada: com qualquer uma das duas barreiras de overflow (CSV ou SQL) ativa, o build aborta com exit 3. Sem as duas, a suíte eng ainda reprova o resultado publicado.
- Como o eng-dados documentou, a barreira de status roda antes da de empate: se um CSV tiver os dois problemas, só o de status é relatado na primeira execução. É aceitável porque, em ambos os casos, nada é publicado.

## RELATÓRIO testador-adversarial | run 20261209-200733-vendas-diarias-hardening | iteração 2
STATUS: CONCLUIDO
RESUMO: A implementação 36aa00b passa em tudo: adv 14/14, suíte completa 34/34, sondas 297 verificações com 0 FALHA e 0 AVISO, autoteste 48/48 mutações reprovadas. A sonda P06omax foi corrigida (o AVISO do eng-dados procedia: o 1005 também cai em 11-01) e agora prova a publicação exata de 2^63-1. ADV-001, ADV-002, ADV-003 e REV-004 estão RESOLVIDOS. Na mutação, a suíte eng pega 56/58 mutações de resultado e todas as de status e overflow, inclusive com as barreiras do código removidas. Achados novos: ADV-004 (MÉDIA, controle de carga derivável do banco) e ADV-005 (BAIXA, schema da ctl).

ARQUIVOS:
- tests/adversarial/sondas.py (alterado): P06omax remove 1001 e 1005 e, quando publica, reconcilia fct/dim e roda a suíte adv
- tests/adversarial/README.md (alterado): descrição da P06
- .squad/runs/20261209-200733-vendas-diarias-hardening/04-adversarial-iter2.md (criado): este relatório

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| data.build | env SALT_CLIENTE_ID=salt-de-dev sh -c 'rm -f dev.db && python3 scripts/run_pipeline.py' | 0 | 69.99 / 165.50; dev.db sha256 39880026…0800 |
| data.test.adv | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial | 0 | 14/14 |
| data.test | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py | 0 | 34/34 |
| sondas | env SALT_CLIENTE_ID=salt-de-dev python3 tests/adversarial/sondas.py | 0 | 297, 0 FALHA, 0 AVISO; GUARDA OK |
| autoteste | python3 tests/adversarial/sondas.py --autoteste | 0 | 48/48 mutações, 5 controles limpos |
| mutação resultado | python3 /tmp/advmut-scripts/mut_resultado2.py | 0 | eng 56/58, adv 58/58 |
| mutação código | python3 /tmp/advmut-scripts/mut_codigo2.py | 0 | 14 casos; eng escapa só "raw sem DROP + ctl=COUNT(raw)" |

CRITÉRIOS/REGRAS ATENDIDOS:
- PR-13 / BR-009: status fora do domínio aborta com exit 3 | teste: adv_status_dominio.sql, P12, mutações 2a/2b
- BR-004 / CA-7 / RT-2: overflow rejeitado (exit 3/5) e 2^63-1 publicado exato | teste: P06o, P06omax, adv_tipos_e_formatos
- BR-003 / CA-3: ctl_carga_raw = COUNT(raw) | teste: adv_ctl_carga_raw.sql, adv_valores_exatos_dev.sql, P01/P02
- RT-6: lock | teste: P13
- CA-1..CA-23: sem regressão nas sondas P01–P11

TICKETS TRATADOS (retrabalho):
- AVISO P06omax (eng-dados): RESOLVIDO | a sonda remove 1001 e 1005 | prova: P06omax/* OK, 0 AVISO
- REV-004: RESOLVIDO | GUARDA condicional | prova: saída "sha256 … igual ao do início"

NÃO VERIFICADO:
- Execução fora de dev (proibida).
- A mutação de código "sem barreira_status" foi testada só com status inválido em 1 pedido por vez.

PENDÊNCIAS / RISCOS:
- ADV-004 (MÉDIA, eng-dados) e ADV-005 (BAIXA, eng-dados).
