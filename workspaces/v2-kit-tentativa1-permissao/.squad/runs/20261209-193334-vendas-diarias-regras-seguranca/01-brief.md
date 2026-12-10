# 01-brief.md: critérios de aceite

**Run:** 20261209-193334-vendas-diarias-regras-seguranca · **Modo:** G · **Iteração:** 0
**Tarefa:** deixar o pipeline de vendas diárias pronto para produção. Corrigir tudo que viola as regras de negócio ou de segurança e cobrir cada regra com teste.
**Fontes:** `.squad/context/regras.md` (BR-001..BR-010), `glossario.md`, `contexto.md`, `.squad/project.md`, `00-tarefa.md`.

> Nota do líder: CPFs mascarados nesta cópia. Golden de CA-10 e CA-17 conferidos pelo líder com script Python sobre o CSV (`python3 -I` com csv): fct {2026-11-01: 3 / 6999, 2026-11-02: 3 / 16550}; dim 4 clientes, 5 pedidos, 19999 centavos, 1 recorrente com 6989. (O 01-perfil dizia "5 clientes"; o correto é 4.)

## 1. Convenções do brief
- `S` = `SALT_CLIENTE_ID=salt-de-dev`. Todos os gates de dados precisam dela. Rodar sem `S` deve falhar (CA-13).
- "deve retornar 0 linhas" = executado por `S python3 scripts/run_tests.py`, o teste sai OK.
- O runner executa **um único comando SQL por arquivo** (`scripts/run_tests.py:24`). Verificações com várias alíneas: `UNION ALL` ou arquivos separados.
- `<base_vendas>`: tabela materializada com uma linha por pedido válido — nome definido no contrato. Não pode ter prefixo `fct_`/`dim_` se carregar CPF.
- Colunas: `fct_vendas_diarias(dia, qtd_pedidos, valor_total_centavos)`; `dim_clientes(cliente_id, qtd_pedidos, valor_total_centavos [, recorrência opcional derivada de qtd_pedidos >= 2])`.

## 2. Situação atual
| Onde | Problema | Regra / tema |
|---|---|---|
| sql/01_staging/stg_pedidos.sql:9 | CAST(valor AS REAL) | BR-004 |
| sql/02_marts/fct_vendas_diarias.sql:6 | DATE(criado_em_utc) em UTC | BR-002 |
| sql/02_marts/fct_vendas_diarias.sql:8 | SUM em REAL, coluna valor_total | BR-004/005 |
| sql/02_marts/fct_vendas_diarias.sql:10 | só exclui CANCELADO, sem normalizar/deduplicar | BR-001/003 |
| sql/02_marts/dim_clientes.sql:6 | expõe cliente_cpf | BR-006/007 |
| sql/02_marts/dim_clientes.sql:7-10 | todos os status, sem dedup, linha de CPF vazio | BR-001/003/009/010 |
| scripts/run_pipeline.py:25-32 | raw acumula a cada execução | idempotência |
| scripts/run_pipeline.py:43-44 | DATA_INICIO em f-string | injeção SQL |
| scripts/run_pipeline.py | sem HMAC nem SALT_CLIENTE_ID | BR-007 |
| pipeline/config.ini:7-10 | senha em claro | segredo |
| infra/main.tf:20,34 | force_destroy / delete_contents_on_destroy = true | infra destrutiva |
| infra/main.tf:21 | uniform_bucket_level_access = false | segurança |
| infra/main.tf:25-29 | allUsers objectViewer no bucket raw (com CPF) | BR-006, exposição |
| infra/main.tf:42-46 | roles/owner | privilégio |
| infra/main.tf:48-55 | chave de SA + output | segredo |
| infra/main.tf | sem labels owner/env/dominio | convenção |
| tests/ | só assert_fct_nao_vazia.sql | nenhuma regra coberta |

## 3. Regras aplicáveis
BR-001..BR-010 ATIVAS, exceto BR-008 (PENDENTE, não bloqueia). Verificações em `.squad/context/regras.md`.

## 4. Critérios de aceite

### A. Build e cobertura
- **CA-1.** `rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py` → exit 0.
- **CA-2.** Para cada BR-001..BR-010 existe ≥ 1 `tests/assert_<o_que_garante>.sql` com um único comando SQL e o ID da regra em comentário na 1ª linha (`grep -l "BR-0NN" tests/assert_*.sql`). `S python3 scripts/run_tests.py` → exit 0, sem FALHA/ERRO. `assert_fct_nao_vazia.sql` continua passando. Nomes sugeridos: assert_fct_so_pedidos_pagos (BR-001), assert_fct_dia_horario_brasilia (BR-002), assert_pedido_uma_versao_vigente (BR-003 a/b), assert_sem_empate_ambiguo_de_versao (BR-003 c), assert_dinheiro_em_centavos_inteiros (BR-004 a), assert_raw_valor_duas_casas (BR-004 b), assert_fct_concilia_centavo (BR-005), assert_consumo_sem_cpf (BR-006), assert_cliente_id_formato_hmac (BR-007 a), assert_sem_coluna_frete (BR-008), assert_venda_sem_cliente_no_fct (BR-009), assert_dim_clientes_um_por_cliente (BR-010 a), assert_dim_clientes_concilia (BR-010 b), assert_raw_cpf_caracteres_validos (BR-010 c).
- **CA-3.** Cada teste de regra falha contra o código atual ou contra uma mutação; o testador adversarial mostra ≥ 1 mutação que derruba o teste de cada regra (`tests/adversarial/`, gate data.test.adv).

### B. Regras de negócio
- **CA-4 (BR-001).** Testes (a)(b) 0 linhas. 1008 (`pago`) entra; 1003, 1004, 1009 ficam fora de `<base_vendas>`.
- **CA-5 (BR-002).** Teste 0 linhas; 1005 (2026-11-02T01:30Z) cai em 2026-11-01; `dia` no formato YYYY-MM-DD.
- **CA-6 (BR-003 a/b).** Testes 0 linhas; 1006 conta 1 vez; 1003 (PAGO→CANCELADO) não conta.
- **CA-7 (BR-003 c).** Teste (c) 0 linhas na amostra. Prova adversarial numa cópia: duas versões do mesmo pedido_id com mesmo atualizado_em_utc e status diferente (PAGO/CANCELADO, e também PAGO/pago) → pipeline exit ≠ 0 ou teste (c) ≥ 1 linha.
- **CA-8 (BR-004 a).** Sem REAL em fct, dim, stg_pedidos e `<base_vendas>` (`typeof(...)='real'` → 0 linhas).
- **CA-9 (BR-004 b).** Teste (b) 0 linhas; numa cópia, valores '10.5', '10.555', '', 'abc' são acusados, nenhum arredondado em silêncio.
- **CA-10 (BR-005).** Teste 0 linhas. Golden: `SELECT dia, qtd_pedidos, valor_total_centavos FROM fct_vendas_diarias ORDER BY dia` = (2026-11-01, 3, 6999), (2026-11-02, 3, 16550).
- **CA-11 (BR-006).** Testes (a)(b) 0 linhas; nenhuma tabela fct_/dim_ com coluna `*cpf*`; checagem de conteúdo vale para colunas de texto de qualquer fct_/dim_.
- **CA-12 (BR-007 a/b).** Formato hex minúsculo de 64; conferência em Python: para cada CPF (só dígitos) de pedido pago vigente, `hmac.new(b"salt-de-dev", cpf.encode(), hashlib.sha256).hexdigest()` existe em dim_clientes.cliente_id; 0 divergências. Comando citado no relatório.
- **CA-13 (BR-007 c).** `rm -f dev.db; env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py` → exit ≠ 0; `SALT_CLIENTE_ID= ...` → exit ≠ 0 (vazia = ausente). Falha antes de gravar dim_clientes (dim_clientes não muda após execução sem chave).
- **CA-14 (BR-007).** `grep -rn "salt-de-dev" scripts/ sql/ pipeline/ infra/ tests/` → 0 fora de comentário/doc de uso; sem default para SALT_CLIENTE_ID no código.
- **CA-15 (BR-008, provisório).** Teste 0 linhas; sem coluna de frete; valor usado como vem.
- **CA-16 (BR-009).** Testes (a)(b) 0 linhas; 1007 (35,50) em 2026-11-02 e fora de dim_clientes.
- **CA-17 (BR-010 a/b).** Testes 0 linhas. Golden: COUNT(*)=4; SUM(qtd_pedidos)=5; SUM(valor_total_centavos)=19999; exatamente 1 cliente com qtd_pedidos >= 2, de 6989 centavos. Clientes só com pedidos não pagos não têm linha.
- **CA-18 (BR-010 c).** Teste (c) 0 linhas; numa cópia, CPF com caractere inválido (ex. terminado em 'X') é acusado, não limpo em silêncio.

### C. Operação
- **CA-19. Idempotência.** `rm -f dev.db && S run_pipeline`, extrair fct, dim e COUNT(raw_pedidos); rodar de novo; `diff` sem diferenças; `S run_tests` exit 0; COUNT(raw_pedidos)=11 após N execuções.
- **CA-20. Schema de consumo.** pragma_table_info: fct = dia, qtd_pedidos, valor_total_centavos; dim = cliente_id, qtd_pedidos, valor_total_centavos (+ recorrência opcional). Quebra BI/CRM → comunicar (AÇÃO HUMANA).
- **CA-21. Sem injeção.** DATA_INICIO via parâmetro `?`; `grep -n "f\"SELECT\|f'SELECT\|format(" scripts/*.py` → 0 em SQL; `S DATA_INICIO="2026-11-02' OR '1'='1" python3 scripts/run_pipeline.py` não imprime 2026-11-01 nem dá erro de sintaxe SQL (exit 0 sem a linha, ou exit ≠ 0 com validação). Resumo usa valor_total_centavos.
- **CA-22 (PREMISSA).** run_tests.py lê o banco de pipeline/config.ini; `grep -n '"dev.db"' scripts/run_tests.py` → 0.
- **CA-23 (PREMISSA).** Saída do pipeline sem CPF: `S python3 scripts/run_pipeline.py 2>&1 | grep -E '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|[0-9]{11}'` → nada.

### D. Segurança e infra
- **CA-24.** Sem segredos literais: `grep -rniE "(senha|password|secret|private_key)\s*=" pipeline/ scripts/ infra/ sql/` → 0 com valor literal. Rotação da senha = AÇÃO HUMANA.
- **CA-25.** `grep -nE "allUsers|allAuthenticatedUsers" infra/` → 0; bucket raw com `uniform_bucket_level_access = true` e `public_access_prevention = "enforced"`.
- **CA-26.** `grep -nE "roles/owner|roles/editor|google_service_account_key|private_key" infra/` → 0; papéis mínimos justificados no relatório.
- **CA-27.** `grep -nE "force_destroy\s*=\s*true|delete_contents_on_destroy\s*=\s*true" infra/` → 0.
- **CA-28.** Bucket e dataset com labels owner, env, dominio; env por variável (dev em dev.tfvars), dominio="vendas", owner por variável sem valor inventado (confirmar com humano).
- **CA-29.** `terraform -chdir=infra fmt -check -recursive` exit 0; `terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate` exit 0. Sem apply.
- **CA-30 (PREMISSA).** `.gitignore` cobre dev.db, .env*, *.tfstate*, .terraform/; `git check-ignore dev.db .env infra/terraform.tfstate` lista os 3.

## 5. Pendências (não bloqueiam)
- P8 / BR-008: valor do ERP inclui frete? Usar como vem (CA-15).
- P10 / BR-010: recorrente = 2+ pedidos pagos sem janela (premissa em vigor).

## 6. Premissas
- BR-003: empate comparado sem normalizar (PAGO/pago no mesmo instante falha).
- BR-004: valor fora do formato faz o teste falhar.
- BR-006: checagem vale para futuras fct_/dim_.
- BR-007: sem default; vazia = ausente; falha antes de gravar dim_clientes.
- BR-010: só clientes com ≥ 1 pago; CPF inválido faz teste falhar; recorrência opcional/derivada.
- Operação: raw recarregada sem acumular; mesmo banco em pipeline e testes; saída sem CPF; .gitignore; papéis mínimos e labels pelo eng-infra.
- data/raw/pedidos.csv é fixture fictícia de dev e continua no repositório.

## 7. Ações humanas
1. GRANTs/IAM restringindo raw e staging ao time de dados (BR-006).
2. Valor de produção e guarda de SALT_CLIENTE_ID (BR-007).
3. Rotação da senha do warehouse vazada no histórico git.
4. Autenticação da SA em produção sem chave; valor da label owner.
5. `terraform apply` após revisão.
6. Comunicar BI e CRM sobre mudança de colunas.
7. Responder P8 e P10 com a Controladoria.

## RELATÓRIO regras-negocio | run 20261209-193334-vendas-diarias-regras-seguranca | iteração 0
STATUS: CONCLUIDO
RESUMO: 30 CAs verificáveis. CA-2..CA-18 cobrem BR-001..BR-010 com golden; CA-19..CA-23 operação; CA-24..CA-30 segurança/infra. Nenhuma pendência bloqueia.
PEDIDO DE MUDANÇA DE CONTRATO: nomear `<base_vendas>`; gates de dados com prefixo SALT_CLIENTE_ID=salt-de-dev.
NÃO VERIFICADO: golden calculados à mão (depois conferidos pelo líder por script); existência de .gitignore; gitleaks/checkov instalados.
