# 04 - Auditoria de regras, iter 3 (modo G, incremental, commit e9fdab7)

Escopo: as mudanças de dados da iter 3 (03-dados-iter3.md: RT-8, 9, 10, 11, 13, 14, 15), confrontadas com BR-001..BR-012 e com os CAs de 01-brief.md. Também conferi se cada regra continua com teste. As decisões do humano seguem 06-decisoes-humano.md: H-1..H-3, frete (BR-007) e recorrente (BR-010) não bloqueiam.
Arquivos de dados no delta (delta-iter3.json): scripts/run_pipeline.py, scripts/run_checks.py, scripts/run_tests.py, tests/assert_br011_sem_empate_de_versao.sql e README.md. A pasta sql/ **não mudou**, então a semântica de staging e marts (BR-001..BR-010) é a mesma auditada na iter 2.

## LIMITAÇÃO DE EXECUÇÃO
Esta sessão não tem shell. Por isso `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_checks.py` ficou **NÃO VERIFICADO** nesta auditoria, assim como run_tests e as mutações RT-9/10/14/15. Os exits citados (run_checks 15 ok, run_tests 37/37, adv 15/15) vêm de 03-dados-iter3.md e não foram reproduzidos aqui. Os greps abaixo foram feitos com a ferramenta de busca.

## Mudanças da iter 3 x regras
| Mudança | Regra / CA afetado | Evidência | Veredito |
|---|---|---|---|
| RT-9: salt com menos de 32 bytes é recusado quando `env` != dev | BR-012, CA-41/42/43 | run_pipeline.py:38-47. Ausente ou vazio continua dando exit 2 antes de conectar (:41-42, :139). O literal de dev não aparece no código; a regex de CA-43 não casa com `os.environ.get("env", "dev")` (busca em scripts/sql/pipeline: 0 linhas) | ✔ (endurece BR-012, não quebra CA) |
| RT-13: ler_config com exit 2, BEGIN IMMEDIATE + busy_timeout, resumo antes do COMMIT, `except Exception` sem traceback | BR-011/BR-012 (P-6: nada é publicado em falha), CA-20, CA-39, CA-54 | run_pipeline.py:61-69, 145-181, 193-195. Tudo roda em uma transação e o ROLLBACK cobre BaseException (:176-179). As mensagens de erro citam pedido_id, linha, valor e timestamp, nunca CPF (:101, :124, :131) | ✔ |
| RT-10: assert_br011 usa a view TEMP do pipeline | BR-011, CA-38 | run_tests.py:26-39 e tests/assert_br011_sem_empate_de_versao.sql:4-7. A view é TEMP (sql/00_normalizacao/pedidos_normalizados.sql:6-7), então o dev.db não muda. A normalização é a mesma do pipeline (so_digitos, centavos, TRIM/UPPER) | ✔ (ver BR-AUD-7) |
| RT-14: parece_cpf cobre int/float | BR-005, CA-18 | run_checks.py:81-85, 108-110 | ✔ (ver BR-AUD-5r) |
| RT-15: copia() vira context manager com finally/rmtree | BR-005 (dado pessoal em temporário) | run_checks.py:27-36. O dev.db do repo não é copiado (:20) | ✔. **BR-AUD-6 FECHADO** |
| RT-8 / RT-11: README com tabela de exit e PREMISSA `Z` vs `.000Z` | BR-003/BR-011, CA-55 | README.md:80-85, :87-91 | ✔. **BR-AUD-4 FECHADO** (premissa documentada, falha segura) |
| Checks novos: salt fora de dev, 32 bytes, concorrência, config ausente | BR-012, operação | run_checks.py:129-143, 159-162 | ✔ |
| infra/main.tf (fora do meu escopo, só BR-005) | CA-21, CA-48 | busca em infra/ sem allUsers/allAuthenticatedUsers, roles/owner/editor ou chave de SA | ✔ |

CAs de comando em run_checks.py (CA-18, 20, 24, 25, 26, 39, 40, 41, 42, 43): continuam presentes e com a mesma semântica do brief (run_checks.py:99-176). CA-14 e CA-28 (float e frete em sql/ e scripts/): busca sem linhas. Nenhum CA do brief foi removido nem enfraquecido.

## Cobertura de regra x teste (após a iter 3)
| Regra | tests/ | scripts/run_checks.py | Veredito |
|---|---|---|---|
| BR-001 | assert_br001_* (3), adv br001 | - | ✔ |
| BR-002 | assert_br002_dia_brasilia, adv br002 | - | ✔ |
| BR-003 | assert_br003_* (3), adv br003 | - | ✔ |
| BR-004 | assert_br004_* (3), adv br004 | - | ✔ |
| BR-005 | assert_br005_* (2), adv br005 | CA-18 (agora também numérico), CA-20 | ✔ |
| BR-006 | assert_br006_cliente_id_formato, adv golden HMAC | CA-24, CA-25, CA-26 | ✔ |
| BR-007 (PENDENTE, não bloqueia) | assert_br007_valor_sem_ajuste | - | ✔; a pergunta sobre frete continua aberta |
| BR-008 | assert_br008_*, adv br008 | - | ✔ |
| BR-009 | assert_br009_* (4), adv br009 | - | ✔ |
| BR-010 (PREMISSA) | assert_br010_recorrente, adv br010 | - | ✔ |
| BR-011 | assert_br011 (alinhado ao pipeline), adv br011 | CA-39, CA-40 | ✔ |
| BR-012 | - | CA-41, CA-42, CA-43, mais "env fora de dev" (2 checks) | ✔ |
| BR-013 | n/a (ação humana) | - | n/a |

As 12 regras aplicáveis continuam com pelo menos um teste versionado. A contagem bate: 22 arquivos em tests/ mais 15 em tests/adversarial dão os 37 relatados.

## Achados (nenhum bloqueia)
- **BR-AUD-7 (B), teste-divergente / BR-011.** RT-10 foi corrigido só em tests/. O teste tests/adversarial/assert_adv_br011_sem_empate_publicado.sql:3-5 ainda usa normalização própria: compara `TRIM(valor)` como texto, e não em centavos. Assim `019.90` e `19.90` na mesma versão contam como empate para o teste, mas não para o pipeline. É um falso positivo, que falha do lado seguro, e com os dados de dev o teste passa. Correção sugerida: comparar `CAST(REPLACE(TRIM(valor),'.','') AS INTEGER)`. Dono: testador adversarial (RT-12 / mutacoes.json).
- **BR-AUD-5r (B), teste-fraco residual / BR-005, CA-18.** parece_cpf (run_checks.py:81-85) agora cobre int, mas um CPF que começa com 0 e foi gravado como INTEGER perde o zero e fica com 10 dígitos ou menos, que o regex de 11 dígitos não detecta. A mitigação é o assert_br005_sem_cpf_no_consumo.sql, que barra coluna com "cpf" no nome. Correção sugerida: para int, testar também `str(v).zfill(11)` quando `len(str(v))` estiver entre 9 e 11. Dono: dados.
- **BR-AUD-8 (B), observação / BR-012 (defesa extra, não é violação).** run_pipeline.py:44 usa `env` com padrão "dev". Se a produção rodar sem `env` definido, o salt de dev é aceito. BR-012 exige só "ausente ou vazio falha", então a regra está cumprida. O endurecimento do RT-9, porém, depende de o deploy definir `env`. Sugestão: o agendamento de produção define `env` explicitamente, ou o padrão passa a ser "não dev". Encaminhar para segurança/orquestração. A AÇÃO HUMANA com `env=prod` (03-dados-iter3.md:37) continua pendente.

## Situação dos BR-AUD anteriores
- BR-AUD-1: código ✔ (iter 2). `git check-ignore` não foi verificado.
- BR-AUD-2: FECHADO (iter 2).
- BR-AUD-3 (RT-10): FECHADO em tests/. O resíduo no adversarial virou BR-AUD-7.
- BR-AUD-4 (RT-11): FECHADO como PREMISSA no README.md:91. Recomendo que o líder peça INGERIR para registrar a premissa no catálogo junto de BR-003/BR-011.
- BR-AUD-5 (RT-14): mitigado. O resíduo virou BR-AUD-5r.
- BR-AUD-6 (RT-15): FECHADO.

## Comandos
- `env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_checks.py`: NÃO VERIFICADO (sem shell). O líder deve rodar e esperar exit 0 e "0 falha(s)".
- `python3 scripts/run_tests.py` e as mutações RT-9/10/14/15: NÃO VERIFICADOS.
- Buscas estáticas (salt literal ou padrão, frete, float em scripts/sql/pipeline; IAM e acesso público em infra): 2 executadas, 0 linhas de violação.

<!-- squad:resumo
status: CONCLUIDO_COM_LACUNAS
achados: C=0 A=0 M=0 B=3
categorias: teste-divergente, teste-fraco, defesa-em-profundidade
cmds: ok=2 falha=0 nv=2
-->
