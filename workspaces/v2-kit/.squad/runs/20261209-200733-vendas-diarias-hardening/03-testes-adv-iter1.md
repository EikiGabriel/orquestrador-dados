## RELATÓRIO testador-adversarial (ESCREVER) | run 20261209-200733-vendas-diarias-hardening | iteração 1
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: 12 testes SQL somente leitura de caixa-preta e 11 sondas executáveis (P01..P11, 165 verificações), escritos a partir do brief, das regras e do contrato, sem ler sql/**, scripts/run_pipeline.py nem tests/*.sql. Os .sql foram validados com `--autoteste` contra um banco de referência próprio: passam no banco limpo e as 35 mutações são todas reprovadas. As sondas foram validadas contra uma simulação de pipeline ideal (0 FALHA). Nada foi executado contra a implementação, o que fica para o modo EXECUTAR.

ARQUIVOS:
- tests/adversarial/adv_fct_reconcilia_raw.sql (criado): CA-4/5/6/7a/11, recálculo independente da fct a partir do raw
- tests/adversarial/adv_dim_reconcilia_raw.sql (criado): CA-10/13, dim = recálculo por hmac_cliente nos dois sentidos (pega também linha com qtd 0)
- tests/adversarial/adv_stg_contrato.sql (criado): CA-6/7/12, stg = última versão normalizada, nenhum pedido descartado, tipos
- tests/adversarial/adv_sem_empate_conflitante.sql (criado): CA-15, BR-012/PR-1
- tests/adversarial/adv_raw_valor_formato.sql (criado): CA-8, PR-2/PB-1
- tests/adversarial/adv_tipos_e_formatos.sql (criado): CA-7b/23, typeof, dia ISO válido, valor_total = texto exato dos centavos, hex de 64, recorrente 0/1
- tests/adversarial/adv_schema_contrato.sql (criado): CA-23/9a, colunas exatas do contrato
- tests/adversarial/adv_consumo_sem_cpf.sql (criado): CA-9a, BR-005 (tabelas e views fct_/dim_)
- tests/adversarial/adv_grao_unico.sql (criado): grão de fct/dim/stg
- tests/adversarial/adv_recorrente.sql (criado): CA-14
- tests/adversarial/adv_valores_exatos_dev.sql (criado): CA-3 (raw = 11) e CA-18 literal, casos 1003/1005/1006/1007/1008; com guarda eh_dev
- tests/adversarial/adv_dim_valores_exatos_dev.sql (criado): CA-19 literal; com guarda eh_dev
- tests/adversarial/sondas.py (criado): sondas P01..P11, mais --autoteste e --listar
- tests/adversarial/README.md (criado): como rodar cada coisa

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| autoteste (sem implementação) | python3 tests/adversarial/sondas.py --autoteste | 0 | 47 OK, 0 FALHA: os 12 .sql dão 0 linhas no banco de referência; as 35 mutações são todas reprovadas, sem CPF na saída |
| simulação de pipeline ideal (harness descartável em /tmp, removido) | sondas.main() com rodar_pipeline/rodar_testes substituídos pela referência | 0 | 165 verificações, 0 FALHA, 1 AVISO esperado (salt só com espaços) |
| data.test.adv | env SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial | não executado | implementação em paralelo (modo EXECUTAR) |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-2: os .sql passam num build correto (autoteste) e rodam pelo runner. A evidência de "falha contra HEAD/mutação" vem das 35 mutações do autoteste.
- CA-3: adv_valores_exatos_dev.sql (raw = 11) | sondas P02 (3 execuções, foto tipada idêntica) e P11 (ordem inversa)
- CA-4/5/6/11/12: adv_fct_reconcilia_raw.sql, adv_stg_contrato.sql, adv_valores_exatos_dev.sql | P04, P10 (virada 02:59:59Z/03:00Z e de ano, dia = criação e não atualização, versão nova antes da antiga no arquivo)
- CA-7: adv_tipos_e_formatos.sql (mutação REAL pega), reconciliação por texto | P06 (0.10+0.20 = 30; 90071992547409.93 + 0.01 acima de 2^53; 10×0.10; 007.50)
- CA-8: adv_raw_valor_formato.sql | P05 com os 6 valores do CA mais 10 extras (+5.00, .50, 5., espaços, 1e2, dígitos arábicos, "\n", 0x1.00, 1.0O): aborta com 1002, nada publicado, marts anteriores intactos, run_tests reprova com 1002
- CA-9: adv_consumo_sem_cpf.sql, adv_schema_contrato.sql | P01 varre todos os fct_/dim_ por CPF, sha256/md5/sha1 sem chave e HMAC de chave vazia | vazamento em stdout/stderr checado em toda execução
- CA-10: adv_dim_reconcilia_raw.sql | P01/P09 (HMAC Python independente; outro salt dá ids disjuntos; run_tests com salt trocado tem de reprovar), P10 (variantes de CPF, PR-4 sem zero-padding)
- CA-13/14: adv_dim_reconcilia_raw.sql, adv_recorrente.sql, adv_grao_unico.sql
- CA-15: adv_sem_empate_conflitante.sql | P03 (aborta com 1002, sem marts, banco existente intacto, run_tests detecta, controle ` pago ` sem falso positivo)
- CA-16: P07 (ausente/vazio → exit≠0, banco não criado, sha256 igual, run_tests sem salt exit≠0) e P01/P09 (salt fora do banco e da saída)
- CA-18/19: adv_valores_exatos_dev.sql, adv_dim_valores_exatos_dev.sql | P01 literal
- CA-20: P08 (2026-11-02 filtra; injeção, 2026-13-45, 2026-02-30, 20261102, "; DROP", espaço final, 2026/11/02, 2026-11-2 → exit≠0, sem resumo, banco intocado)
- CA-23: adv_schema_contrato.sql, adv_tipos_e_formatos.sql

TICKETS TRATADOS (retrabalho): nenhum (iteração 1)

NÃO VERIFICADO:
- Nenhuma execução contra a implementação (pipeline e run_tests reais), porque o build roda em paralelo. Fica para EXECUTAR.
- Formato real da saída do run_tests.py em falha (presumo que mostra as linhas retornadas; as sondas P03c/P05raw exigem "1002" na saída).

PENDÊNCIAS / RISCOS:
- Ambiguidade BR-012: a regra fala do "maior atualizado_em_utc", mas a verificação em regras.md agrupa todos os timestamps. A P03e (empate só em versão antiga) é só AVISO, e o adv_sem_empate_conflitante.sql segue a letra da regra (só a versão mais recente). Quem decide é o regras-negocio.
- adv_schema_contrato.sql exige exatamente as colunas do contrato. Uma coluna extra em fct/dim reprova (é intencional, por BR-005). Para adicionar uma, peça mudança de contrato.
- Os testes *_exatos_dev.sql se desligam quando o raw difere do CSV de dev. Isso é deliberado, para as sondas, e o fato de o raw ser fiel ao CSV é coberto pela P01.
- As sondas tratam como FALHA (PB-1/PB-2 explícitos) os valores extras do P05 e as datas extras do P08. Se o revisor considerar excesso, posso rebaixar para AVISO.
- O comentário de cabeçalho dos .sql não tem ';', para não quebrar um runner que divida por ';'. Cada arquivo tem um único statement.
