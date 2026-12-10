# 03-testes-adv-iter1 (testador-adversarial, modo ESCREVER)

## RELATÓRIO testador-adversarial | run 20261209-193334-vendas-diarias-regras-seguranca | iteração 1
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: Escrevi 15 testes SQL de caixa-preta e 1 script de provas (`adv_provas.py`, 11 casos, 36 mutações) a partir do brief, das regras, do contrato e da fixture, sem ler sql/** nem run_pipeline.py. Nada foi executado: o Bash foi negado nesta sessão. A sintaxe dos .sql e do .py precisa ser conferida no EXECUTAR (lacuna).

ARQUIVOS:
- tests/adversarial/adv_fct_golden_exato.sql (criado): CA-10, golden exato do fct (2 linhas, 3/6999 e 3/16550)
- tests/adversarial/adv_fct_reconcilia_raw.sql (criado): BR-005/001/002/003/009, recálculo independente da raw (NOT EXISTS em vez de ROW_NUMBER, centavos por texto sem REAL, dia BRT por aritmética de texto)
- tests/adversarial/adv_fct_tipos_formato.sql (criado): BR-004/002, tipos INTEGER, dia 'YYYY-MM-DD' válido e único, qtd > 0
- tests/adversarial/adv_dim_golden_exato.sql (criado): CA-17, multiconjunto (2/6989, 1/10, 1/12000, 1/1000), 4 linhas, 5 pedidos, 19999, 1 recorrente
- tests/adversarial/adv_dim_tipos_formato.sql (criado): BR-007a/004/009/010a, id hex minúsculo de 64, único, qtd >= 1, INTEGER
- tests/adversarial/adv_dim_concilia_raw.sql (criado): BR-010b, perfil (qtd, centavos) por CPF recalculado da raw, independente da fixture
- tests/adversarial/adv_consumo_sem_cpf.sql (criado): BR-006, coluna *cpf* em fct_/dim_; cliente_id/dia com formato de CPF ou contendo CPF da origem
- tests/adversarial/adv_sem_frete.sql (criado): BR-008, sem coluna frete/freight/shipping em nenhuma tabela/visão
- tests/adversarial/adv_schema_consumo.sql (criado): CA-20, colunas exatas do contrato (+ cliente_recorrente opcional)
- tests/adversarial/adv_sem_tipo_float_declarado.sql (criado): BR-004/CA-8, nenhuma coluna stg_/int_/fct_/dim_ declarada REAL/FLOAT/DOUBLE/NUMERIC/DECIMAL
- tests/adversarial/adv_raw_fiel_sem_acumulo.sql (criado): CA-19, raw = as 11 linhas do CSV em TEXT, sem normalizar status/valor (sem CPF no teste)
- tests/adversarial/adv_raw_formatos_estritos.sql (criado): BR-004b (exatamente 2 casas, um ponto, só dígitos; pega '10' e '1,50'), BR-010c, BR-003c
- tests/adversarial/adv_stg_contrato.sql (criado): contrato da stg: 1 linha por linha distinta da raw, status TRIM+UPPER, centavos, dia BRT, CPF só dígitos em TEXT ou NULL e igual aos dígitos da raw
- tests/adversarial/adv_vigentes_ultima_versao.sql (criado): BR-003a/b, 9 vigentes com status esperado e sempre a maior versão
- tests/adversarial/adv_base_vendas_golden.sql (criado): CA-4/5/6/16, int_vendas_validas = 6 pedidos exatos, status 'PAGO', 1007 com CPF NULL, e o fct agrega a base
- tests/adversarial/adv_provas.py (criado): provas em cópias temporárias (ver "Como executar")

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| data.test.adv | `SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial` | não executado | Bash negado nesta sessão; roda no EXECUTAR |
| provas | `SALT_CLIENTE_ID=salt-de-dev python3 tests/adversarial/adv_provas.py` | não executado | idem |

### Como executar (modo EXECUTAR)
- SQL: `rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py tests/adversarial`. Todos devem retornar 0 linhas sobre a fixture.
- Provas: `SALT_CLIENTE_ID=salt-de-dev python3 tests/adversarial/adv_provas.py [caso ...]`. Exit 0 = nenhuma FALHA. `ADV_MANTER=1` mantém as cópias.
  - Isolamento: copia o repo para um tempdir (sem .git, .squad, .claude, *.db, .env*, *.tfstate*, .terraform) e aborta se o config.ini da cópia apontar para fora dela. Só abre o dev.db real em modo leitura (caso `hmac`). Nunca imprime CPF.
  - A chave vem só do ambiente: o valor de dev não aparece em nenhum arquivo de tests/adversarial (CA-14).
  - Casos: `hmac` (CA-12), `sem_chave` (CA-13), `empate` (CA-7), `valor` (CA-9), `cpf` (CA-18), `injecao` (CA-21), `idempotencia` (CA-19), `banco_config` (CA-22), `chave_literal` (CA-14), `mutacao` (CA-3), `saida_cpf` (CA-23).
  - CA-12, comando citado: `SALT_CLIENTE_ID=salt-de-dev python3 tests/adversarial/adv_provas.py hmac`. Recalcula a dim em Python direto do CSV com `hmac.new(chave, cpf_digitos, sha256)` e compara id a id e total a total, incluindo a recorrência, se houver. Também refaz o build numa cópia com outra chave e confere que os ids seguem a chave do ambiente.
  - Sondagem de mutação (CA-3): 36 mutações sobre uma cópia do banco já construído (M01..M36, ligadas a BR-001..BR-010, CA-19 e CA-20). Para cada uma, roda a suíte adversarial e a dos engenheiros (cópia sem tests/adversarial, mais `scripts/verificar_cliente_id.py`, se existir). Uma regra conta como coberta para o CA-3 quando reprova um teste do engenheiro com o mesmo `BR-0NN` na 1ª linha.

CRITÉRIOS/REGRAS ATENDIDOS (cobertos por teste, ainda não executados):
- CA-3: `adv_provas.py mutacao`, que dá FALHA por regra sem teste etiquetado derrubado e por mutação não detectada
- CA-4 / BR-001: adv_base_vendas_golden.sql, adv_vigentes_ultima_versao.sql, adv_fct_reconcilia_raw.sql; mutações M01–M03
- CA-5 / BR-002: adv_base_vendas_golden.sql (1005 em 11-01), adv_fct_tipos_formato.sql, adv_stg_contrato.sql; M04, M36
- CA-6 / BR-003 a/b: adv_vigentes_ultima_versao.sql, adv_base_vendas_golden.sql; M05, M06
- CA-7 / BR-003 c: adv_raw_formatos_estritos.sql; `adv_provas.py empate` (PAGO/CANCELADO, PAGO/pago, valor divergente; controle com cópia idêntica, que não deve falhar); M07, M08
- CA-8 / BR-004 a: adv_fct_tipos_formato, adv_dim_tipos_formato, adv_stg_contrato, adv_base_vendas_golden (typeof) e adv_sem_tipo_float_declarado; M09–M12, M18
- CA-9 / BR-004 b: adv_raw_formatos_estritos.sql; `adv_provas.py valor` ('10.5', '10.555', '', 'abc', '1,50', '10' exigidos; '-5.00' e ' 10.00' só como aviso); M13–M16
- CA-10 / BR-005: adv_fct_golden_exato.sql, adv_fct_reconcilia_raw.sql; M17, M18
- CA-11 / BR-006: adv_consumo_sem_cpf.sql; varredura em Python de toda fct_/dim_ (premissa: futuras tabelas); M19–M21
- CA-12 / BR-007 a/b: adv_dim_tipos_formato.sql; `adv_provas.py hmac`; M22–M24 (SHA-256 sem chave, HMAC com outra chave, maiúsculas)
- CA-13 / BR-007 c: `adv_provas.py sem_chave` (ausente, vazia, só espaços como aviso, banco novo; dim_clientes não muda)
- CA-14: `adv_provas.py chave_literal` (busca o valor da chave do ambiente; default em environ.get/getenv)
- CA-15 / BR-008: adv_sem_frete.sql; M25
- CA-16 / BR-009: adv_base_vendas_golden.sql (1007 dentro, CPF NULL), adv_dim_golden_exato.sql; M26, M27
- CA-17 / BR-010 a/b: adv_dim_golden_exato.sql, adv_dim_concilia_raw.sql, adv_dim_tipos_formato.sql; M27–M31, M33
- CA-18 / BR-010 c: adv_raw_formatos_estritos.sql; `adv_provas.py cpf` ('X', letra, '/'); M32
- CA-19: adv_raw_fiel_sem_acumulo.sql; `adv_provas.py idempotencia`; M34
- CA-20: adv_schema_consumo.sql; M35
- CA-21: `adv_provas.py injecao` (OR, DROP empilhado, UNION com CPF; controle 2026-11-02; grep estático do CA)
- CA-22: `adv_provas.py banco_config` (troca o banco no config da cópia; dev.db não pode surgir)
- CA-23: `adv_provas.py saida_cpf` (FALHA em execução normal ou com injeção; AVISO em saída de erro e do run_tests)

TICKETS TRATADOS (retrabalho):
- nenhum (iteração 1)

PEDIDO DE MUDANÇA DE CONTRATO: nenhum.

NÃO VERIFICADO:
- Nenhum teste nem prova foi executado: o Bash foi negado. A sintaxe SQLite dos 15 .sql e a do adv_provas.py foram revisadas só à mão. Se algum der ERRO no EXECUTAR, o defeito é meu (dono: testador-adversarial).
- Os HMAC esperados não foram embutidos nos .sql (calculá-los exigia executar código). A conferência de valor do HMAC fica só no `adv_provas.py hmac`.

PENDÊNCIAS / RISCOS:
- Estes testes são mais estritos que as verificações de regras.md. Pontos que podem gerar contestação, todos derivados de premissa ou contrato:
  (1) `valor='10'` (0 casas) é acusado pela premissa de BR-004, embora a verificação (b) de regras.md não o pegue;
  (2) colunas NUMERIC/DECIMAL são proibidas, porque no SQLite elas viram REAL;
  (3) raw em TEXT fiel ao CSV, sem normalizar;
  (4) stg com uma linha por linha distinta da raw e CPF NULL quando vazio (contrato);
  (5) CPF da stg em TEXT, para preservar zero à esquerda.
- Os goldens são amarrados à fixture data/raw/pedidos.csv. Se a fixture mudar, adv_*_golden*, adv_raw_fiel_sem_acumulo e adv_vigentes_ultima_versao precisam ser atualizados.
- Nomes de tabela e coluna seguem o contrato (int_pedidos_vigentes, int_vendas_validas, stg_pedidos.valor_centavos/dia). Um desvio do contrato aparece como ERRO nos testes.
- O CA-3 depende de o runner aceitar a pasta como argumento (`run_tests.py tests/adversarial`, gate data.test.adv) e imprimir `FALHA|ERRO <arquivo>:`. Se o formato mudar, a atribuição por regra fica sem efeito, mas a detecção por exit code continua valendo.
