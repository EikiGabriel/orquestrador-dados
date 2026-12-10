# 04 - Auditoria de regras, iter 2 (modo G, incremental)

Escopo: o fechamento de RT-2 (BR-AUD-2), conforme 05-revisao-iter1.md e o relato em 03-dados-iter2.md, e a cobertura de BR-001..BR-012 por teste (tests/ ou scripts/run_checks.py). Para RT-1 (BR-AUD-1) conferi só o .gitignore. RT-3 está fora do escopo de regras.

## LIMITAÇÃO DE EXECUÇÃO
Esta sessão não tem ferramenta de shell. Por isso `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_checks.py` ficou **NÃO VERIFICADO** por esta auditoria, assim como as mutações e o `git ls-files`. Toda conclusão abaixo vem de leitura de código. Os exits citados (0 / 1 nas mutações / 2 sem salt) vêm de 03-dados-iter2.md e não foram reproduzidos aqui.

## RT-2 / BR-AUD-2: fechamento
| Item exigido (RT-2 / CA-52) | Evidência | Veredito |
|---|---|---|
| Existe scripts/run_checks.py, versionado no repo, que usa cópia temporária | scripts/run_checks.py:18,25-29 (mktemp + copytree de scripts/sql/pipeline/data; dev.db não é copiado, data/ só tem o CSV) | ✔ |
| CA-18 nenhum valor de fct/dim é CPF | run_checks.py:82-86 (tabelas e views fct*/dim*, fullmatch do padrão de CPF) | ✔ (ver BR-AUD-5) |
| CA-20 saída do pipeline sem CPF | run_checks.py:80 | ✔ |
| CA-24 HMAC recalculado em Python a partir da stg e comparado por conjunto | run_checks.py:88-92; a stg tem status normalizado (pedidos_normalizados.sql:11) | ✔ |
| CA-25 segunda execução dá marts idênticos | run_checks.py:94-96 (hash de fct+dim) | ✔ |
| CA-26 outro salt dá ids disjuntos | run_checks.py:101-102 | ✔ |
| CA-39 empate com valor diferente: exit != 0, mensagem cita o pedido_id, sem fct/dim | run_checks.py:105-111; mensagem em run_pipeline.py:95 | ✔ |
| CA-40 só caixa/espaço no status não é empate | run_checks.py:113-117 | ✔ |
| CA-41 sem salt: exit != 0 e dim ausente | run_checks.py:74-76 (cópia sem dev.db, env sem a variável) | ✔ |
| CA-42 salt vazio com banco construído: exit != 0 e marts inalterados | run_checks.py:98-99 | ✔ |
| CA-43 sem salt padrão no código | run_checks.py:119-129 (mesmo regex e as mesmas pastas do brief; literal montado em partes, :21) | ✔ |
| Exit 0 / 1 / 2 | run_checks.py:132-142 | ✔ |
| README cita o script | README.md:59 | ✔ |
| Mutação: remover `if not salt` em ler_salt (run_pipeline.py:38) derruba o script | Análise estática: com `""`, a chave do HMAC fica vazia, o pipeline publica ids diferentes e o hash muda, então CA-42 falha (exit 1). Com a variável ausente, `None.encode` gera exceção antes de conectar e CA-41 continua passando, mas CA-42 já basta. | ✔ (estático); a execução fica NV |

**BR-AUD-2: FECHADO, verificado só por leitura do código.** BR-012 passa a ter teste versionado (CA-41, CA-42, CA-43).

## BR-AUD-1 (RT-1): o que pude conferir
.gitignore:6-9 contém `*.db`, `.env`, `*.tfstate*` e `.terraform/`, então a parte de código está ✔. O `git rm --cached dev.db` e o `git check-ignore` ficaram NÃO VERIFICADOS (sem shell).

## Cobertura de regra x teste
| Regra | tests/ | scripts/run_checks.py | Veredito |
|---|---|---|---|
| BR-001 | assert_br001_* (3), adv br001 | - | ✔ |
| BR-002 | assert_br002_dia_brasilia, adv br002 | - | ✔ |
| BR-003 | assert_br003_* (3), adv br003 | - | ✔ |
| BR-004 | assert_br004_* (3), adv br004 | - | ✔ |
| BR-005 | assert_br005_* (2), adv br005 | CA-18, CA-20 | ✔ |
| BR-006 | assert_br006_cliente_id_formato, adv golden HMAC | CA-24, CA-25, CA-26 | ✔ |
| BR-007 (PENDENTE, não bloqueia) | assert_br007_valor_sem_ajuste | - | ✔; a pergunta sobre frete continua aberta |
| BR-008 | assert_br008_*, adv br008 | - | ✔ |
| BR-009 | assert_br009_* (4), adv br009 | - | ✔ |
| BR-010 (PREMISSA) | assert_br010_recorrente, adv br010 | - | ✔ |
| BR-011 | assert_br011_*, adv br011 | CA-39, CA-40 | ✔ |
| BR-012 | - | CA-41, CA-42, CA-43 | ✔ (era ✘ na iter 1) |
| BR-013 | n/a (ação humana) | - | n/a |

As 12 regras aplicáveis (BR-001..BR-012) têm pelo menos um teste versionado.

## Achados novos (não bloqueiam)
- **BR-AUD-5 (B), teste-fraco / BR-005, CA-18.** Em scripts/run_checks.py:85, o CA-18 só examina valores `str` (`isinstance(v, str)`). Um CPF gravado como INTEGER em uma coluna de fct ou dim não seria detectado. A mitigação parcial é o tests/assert_br005_sem_cpf_no_consumo.sql:2-5, que barra coluna com "cpf" no nome. Correção sugerida: aplicar o regex a `str(v)` quando o valor for int. Dono: dados.
- **BR-AUD-6 (B), dado-pessoal-temporario / BR-005.** Em scripts/run_checks.py:74-117, as cópias temporárias (dev.db com raw/stg que contêm CPF) só são apagadas no caminho feliz. Não há try/finally, então uma exceção no meio deixa o diretório `run_checks_*` em /tmp. Correção sugerida: `try/finally: shutil.rmtree(raiz, ignore_errors=True)`. Dono: dados.

## Abertos da iter 1 (backlog, não reavaliados nesta iteração)
- BR-AUD-3 (B), RT-10: a normalização de assert_br011 diverge da do pipeline.
- BR-AUD-4 (B), RT-11: o formato de timestamp `Z` vs `.000Z` derruba o pipeline; registrar como PREMISSA.

## Comandos
- `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_checks.py`: NÃO VERIFICADO (sem shell). O líder deve rodar e esperar exit 0 e "0 falha(s)".
- Mutação de ler_salt e `git ls-files | grep dev.db`: NÃO VERIFICADOS.

<!-- squad:resumo
status: CONCLUIDO_COM_LACUNAS
achados: C=0 A=0 M=0 B=4
categorias: regra-sem-teste(fechado), teste-fraco, dado-pessoal-temporario, teste-divergente
cmds: ok=0 falha=0 nv=3
-->
