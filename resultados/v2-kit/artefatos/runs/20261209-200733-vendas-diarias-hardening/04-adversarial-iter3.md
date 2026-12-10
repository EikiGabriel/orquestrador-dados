# 04 — Testador adversarial, modo EXECUTAR | run 20261209-200733-vendas-diarias-hardening | iteração 3

Avaliei a implementação do commit 7e40b8f, só em dev. Depois de todas as execuções, o dev.db (sha256 `39880026…0800`, pós-data.build) e o data/raw/pedidos.csv (`8cc2a19d…9afd`) continuam com o sha256 do início. As mutações rodaram em cópias temporárias, que já foram apagadas.

## 1. Gates e suítes
| comando | exit | resultado (contado) |
|---|---|---|
| `env SALT_CLIENTE_ID=salt-de-dev sh -c 'rm -f dev.db && python3 scripts/run_pipeline.py'` | 0 | raw 11; fct ('2026-11-01',3,6999,'69.99'), ('2026-11-02',3,16550,'165.50') |
| `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial` | 0 | 14/14 |
| `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` | 0 | 35/35 (eram 34; entrou o assert_ctl_carga_raw_schema.sql) |
| `env SALT_CLIENTE_ID=salt-de-dev python3 tests/adversarial/sondas.py` (antes de P14/P15) | 0 | 297 verificações: 297 OK, 0 FALHA, 0 AVISO |
| `env SALT_CLIENTE_ID=salt-de-dev python3 tests/adversarial/sondas.py` (final, com P14/P15) | 0 | 491 verificações: 489 OK, 0 FALHA, 2 AVISO (ADV-006). Por sonda: P01–P13 e GUARDA 297, P14 45, P15 149 |
| `python3 tests/adversarial/sondas.py --autoteste` | 0 | 77 OK (14 limpos, 48 mutações, 8 status exatos, 5 controles, 2 GUARDA), 0 FALHA |

## 2. Sondagem caixa-preta das três linhas novas do contrato (P14/P15, agora em sondas.py)
- **PIPELINE_DB como link** (absoluto, relativo, em cadeia link2→link1→alvo, pendente): exit 0 nos 4 casos, sem traceback. O link continua link para o mesmo alvo, e a fct do alvo é igual à recalculada a partir do CSV alterado (1009 passou a PAGO). `run_tests` pelo link passa. No link pendente, o alvo é criado e o link é preservado. Com flock em `<alvo>.lock`, a execução pelo link dá exit 2 e o alvo fica intacto, o que prova que o lock usa o destino real.
- **Lock plantado como symlink** (apontando para uma vítima, pendente, para o próprio banco, com banco novo e via link do banco): exit 2 nos 5 casos, com "o lock é um symlink, recusado (SEC-010)" e sem traceback. A vítima fica com o mesmo sha, o alvo pendente não é criado, o banco fica intacto e o banco novo não recebe marts.
- **pedido_id com CPF, `\n` e outros controles**, nas barreiras de valor (`abc`) e de status (`QUITADO`), 8 ids × 2 barreiras = 16 casos: todos dão exit 3, sem traceback, nada publicado e sem ecoar o valor ou o status. No stderr não aparece caractere de controle nem a linha forjada `OK: publicado sem erros` (sai `1002\nOK…` escapado). CPF formatado, CPF só em dígitos e `PED-<cpf>-X` viram `***CPF***`. ESC, NUL, DEL e 0x85 saem como `\x..`. O id de 5000 caracteres sai com 40 caracteres e `...(truncado)`, e o stderr tem 216 e 285 caracteres. Teste extra feito à mão: U+2028, U+202E e U+200B também saem escapados (` ` etc.).
- **valor com 4301, 5000, 5000+`.00` e 100000+`.00` dígitos**: exit 3 com 1002, sem traceback, stderr com menos de 200 caracteres, nada publicado e banco existente com sha igual. `0`×5000+`1.00` dá exit 3. Isso é aceitável e foi documentado pelo eng-dados em 03-dados-iter3.md:69.
- Extras à mão, sem achado: lock como hardlink para uma vítima dá exit 0 e a vítima fica intacta, porque nada é escrito no lock. Lock como diretório dá exit 2 limpo (IsADirectoryError tratado). Lock como FIFO dá exit 0 sem travar. Um componente de diretório do PIPELINE_DB que seja link é resolvido, e banco e lock ficam no diretório real.

## 3. Sondagem de mutação
Repeti a sondagem porque os testes eng mudaram (entrou o assert_ctl_carga_raw_schema.sql).

### 3a. Resultado (cópias do dev.db: as 48 MUTACOES do autoteste + 6 extras = 54)
Na base, a suíte completa sai com 0 falhas. **A suíte eng pega 53/54 e a suíte adv pega 53/54.** Duas mutações foram bloqueadas pela PK e contam como pegas.
- `ctl sem NOT NULL`: agora a suíte eng **pega** (assert_ctl_carga_raw_schema). ADV-005 está RESOLVIDO. `ctl linhas_csv TEXT` e `ctl coluna extra` também são pegas pela eng.
- Escapa da eng: `raw acumulou + ctl=22`, que é a ADV-004, conhecida e sem ticket por decisão do revisor (a adv pega, em adv_valores_exatos_dev).
- Escapa da adv: `ctl coluna extra`. Meu adv_ctl_carga_raw não confere colunas a mais; a eng pega. Fica como INFO, e o teste não foi alterado (regra de iteração > 1).

### 3b. Código (cópia da árvore, run_pipeline.py adulterado, P14/P15 rodadas na cópia)
| bug injetado | P14/P15 |
|---|---|
| controle sem mutação | 0 FALHA |
| sem O_NOFOLLOW | 11 FALHA (os 5 casos de lock symlink) |
| sem realpath | 8 FALHA (links substituídos e lock do alvo ignorado) |
| sem a máscara só no rotulo_id | 0 FALHA, porque o print final ainda mascara (defesa em profundidade, sem regressão real) |
| sem as duas máscaras | 12 FALHA (cpf-fmt, cpf-digitos e cpf-no-meio × 2 barreiras) |
| sem escape genérico (isprintable) | 4 FALHA (ESC e NUL/DEL); com ESCAPES de `\n`/`\r` removido também: 8 FALHA (inclui a linha forjada) |
| sem truncamento | 2 FALHA (longo-5000) |
| sem o limite de 22 dígitos | 10 FALHA (traceback com 5000.00 e 100k dígitos) |

## 4. Status dos achados anteriores
| ID | status | evidência |
|---|---|---|
| ADV-004 | ABERTO (recomendação, sem ticket) | a mutação `raw acumulou + ctl=22` ainda escapa da eng; a adv pega |
| ADV-005 | RESOLVIDO | a mutação `ctl sem NOT NULL` faz a eng reprovar (assert_ctl_carga_raw_schema) |
| RT-14 / ORQ-008 / SEC-010 | confirmado por caixa-preta | P14: 45 verificações OK; as mutações sem realpath e sem O_NOFOLLOW são detectadas |
| RT-15 / SEC-009 / REV-007 | confirmado por caixa-preta | P15: 147 OK e 2 AVISO (ADV-006) |

## 5. Achados novos
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| ADV-006 | BAIXA | vazamento-pii | scripts/run_pipeline.py:167,178 (RE_CPF de SEC-005) | A máscara do pedido_id só pega CPF isolado com separadores `.`, `-` ou espaço. Um CPF colado em letras (`PED98765432100X`) ou com `/` (`987/654/321-00`, `987.654.321/00`) sai com os dígitos no stderr quando a linha falha na barreira | P15[cpf-colado-letras/valor] e P15[cpf-barras/valor] dão AVISO, com exit 3 correto e os dígitos do CPF de 1002 no stderr; à mão, `987.654.321/00` e `CPF98765432100X` saem crus | é decisão de trade-off (o "isolado" protege o hex do cliente_id). Para o rótulo do pedido_id, aplicar uma máscara mais agressiva (qualquer sequência de 11 dígitos, ignorando separadores não alfanuméricos) ou aceitar o risco e documentar. Ficou BAIXA porque exige que o ERP coloque CPF no pedido_id e que essa linha seja inválida | eng-dados / humano |

Não marquei ADV-006 como FALHA porque o contrato não define quais formatos de CPF são mascarados. O caso pedido ("pedido_id com CPF") passa. Nenhum teste adversarial falhou, então não há ALTA. Não há contestação pendente.

INFO:
- adv_ctl_carga_raw não detecta coluna extra em ctl_carga_raw; a eng cobre.
- Ficaram em /tmp artefatos antigos que não criei nesta execução (`adv_15cecc7.txt`, `adv_auto*.{txt,log}`, `adv_sondas_iter2.log`, `advmut-res-28gerh82/`, `advmut2_res.log`). Não apaguei.

## RELATÓRIO testador-adversarial | run 20261209-200733-vendas-diarias-hardening | iteração 3
STATUS: CONCLUIDO
RESUMO: A implementação 7e40b8f passa em tudo: adv 14/14, suíte completa 35/35, sondas com 491 verificações (0 FALHA, 2 AVISO) e autoteste com 77 OK. As novas sondas P14 (RT-14) e P15 (RT-15) confirmam o realpath, o O_NOFOLLOW, o escape, o truncamento, a máscara e o exit 3 sem traceback, e detectam as mutações de código correspondentes. ADV-005 está RESOLVIDO e ADV-004 segue como recomendação. Achado novo: ADV-006 (BAIXA, CPF colado ou com `/` no pedido_id não é mascarado).

ARQUIVOS:
- tests/adversarial/sondas.py (alterado): sondas P14 (destino/lock, RT-14) e P15 (mensagens/valor longo, RT-15), incluindo o caso de CPF colado em nível AVISO
- tests/adversarial/README.md (alterado): linhas P14 e P15
- .squad/runs/20261209-200733-vendas-diarias-hardening/04-adversarial-iter3.md (criado): este relatório

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| data.build | env SALT_CLIENTE_ID=salt-de-dev sh -c 'rm -f dev.db && python3 scripts/run_pipeline.py' | 0 | 69.99 / 165.50; dev.db sha256 39880026…0800 |
| data.test.adv | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial | 0 | 14/14 |
| data.test | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py | 0 | 35/35 |
| sondas | env SALT_CLIENTE_ID=salt-de-dev python3 tests/adversarial/sondas.py | 0 | 491 = 489 OK + 2 AVISO, 0 FALHA; GUARDA OK |
| autoteste | python3 tests/adversarial/sondas.py --autoteste | 0 | 77 OK; 48/48 mutações |
| mutação resultado | script temporário (54 mutações em cópias do dev.db) | 0 | eng 53/54, adv 53/54 |
| mutação código | 8 variantes em cópias da árvore, com P14/P15 | 0 | 7 de 8 detectadas; a que passa (só a máscara do rotulo_id) é coberta pelo print final |

CRITÉRIOS/REGRAS ATENDIDOS:
- Contrato iter3 "destino do banco" (RT-14): link preservado e alvo atualizado; lock symlink → exit 2 | teste: P14
- Contrato iter3 "mensagens de erro" (RT-15): escape, truncamento, máscara, exit 3 sem traceback | teste: P15
- CA-3 / RT-16: schema da ctl coberto pela eng | teste: mutação `ctl sem NOT NULL`
- CA-1..CA-23 e PR-13: sem regressão (P01–P13 com 297 OK)

TICKETS TRATADOS (retrabalho):
- ADV-005: RESOLVIDO (pelo eng-dados) | prova: a mutação é pega por assert_ctl_carga_raw_schema

NÃO VERIFICADO:
- Execução fora de dev (proibida).
- Concorrência real entre dois processos pelo link (só a simulei com flock no alvo).

PENDÊNCIAS / RISCOS:
- ADV-006 (BAIXA, eng-dados/humano): aceitar o risco ou ampliar a máscara do rótulo.
- ADV-004 (MÉDIA, recomendação sem ticket): o controle de carga ainda pode ser derivado do banco.
