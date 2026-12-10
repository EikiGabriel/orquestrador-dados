# 02-plano — run 20261209-193334-vendas-diarias-regras-seguranca (modo G)

Referências: 00-tarefa.md, 01-brief.md (CA-1..CA-30), 01-perfil.md, 01-impacto.md, .squad/context/regras.md.

## Decisões do líder
- **D1 (PREMISSA, estratégia de compatibilidade):** troca in-place dos schemas de `fct_vendas_diarias` e `dim_clientes` (sem `_v2` nem view de compatibilidade). View de `valor_total` reintroduziria float (BR-004) e `dim_clientes` nunca pode ter CPF (BR-006). Comunicar BI/CRM = AÇÃO HUMANA.
- **D2:** `<base_vendas>` do brief = tabela `int_vendas_validas` (uma linha por pedido válido = versão vigente com status PAGO). Contém CPF só-dígitos → **não** é camada de consumo (sem prefixo fct_/dim_).
- **D3:** `cliente_id` é calculado no Python (SQLite não tem HMAC). Sugestão: `conn.create_function` com HMAC-SHA256 de `SALT_CLIENTE_ID`, chamado pelo SQL de `dim_clientes`; o eng-dados pode escolher outra forma desde que o contrato abaixo valha. Sem `SALT_CLIENTE_ID` (ausente ou vazia) o pipeline sai com exit ≠ 0 **antes de qualquer escrita** no banco.
- **D4:** gates de dados rodam com prefixo `SALT_CLIENTE_ID=salt-de-dev` (o `.squad/project.md` é protegido; o líder registra no final como recomendação de atualizar os comandos dos gates).
- **D5:** BR-003(c) empate ambíguo: o teste `tests/assert_*` sobre `raw_pedidos` deve acusar; o pipeline pode também falhar (desejável, não obrigatório).

## Itens por dono
### eng-dados (CA-1, CA-2, CA-4..CA-24 exceto infra, CA-22, CA-23)
1. `scripts/run_pipeline.py`: exigir SALT_CLIENTE_ID não vazia no início (CA-13/14, sem default); carga raw idempotente (recarrega do CSV, sem acumular — CA-19); HMAC (D3); consulta de resumo parametrizada, validando DATA_INICIO (CA-21) e usando `valor_total_centavos`; saída sem CPF (CA-23); todas as tabelas derivadas recriadas a cada execução.
2. `sql/**`: staging (status TRIM+UPPER, CPF só dígitos / NULL se vazio, valor em centavos INTEGER sem float, dia = DATE(criado_em_utc,'-3 hours')); `int_pedidos_vigentes` (versão de maior atualizado_em_utc, escolhida antes do filtro de status) e `int_vendas_validas` (D2); marts conforme contrato. A ordem de execução é alfabética por caminho: organize as pastas para staging → intermediária → marts.
3. `tests/assert_*.sql`: ≥ 1 por regra BR-001..BR-010 (ID na 1ª linha, um único comando SQL, 0 linhas = OK), incluindo os goldens de CA-10 e CA-17 e as checagens de raw (BR-003c, BR-004b, BR-010c).
4. `scripts/run_tests.py`: ler o banco de `pipeline/config.ini` (CA-22). PREMISSA conservadora: 0 testes encontrados ⇒ exit ≠ 0.
5. `pipeline/config.ini`: remover a seção/credenciais do warehouse com valor literal (CA-24); se necessário, referenciar nomes de variáveis de ambiente.
6. Script de conferência do HMAC (CA-12) em `scripts/` (ex.: `scripts/verificar_cliente_id.py`, exit ≠ 0 se divergir) — citar no relatório.

### eng-infra (CA-25..CA-30)
1. `infra/main.tf`, `infra/variables.tf`, `infra/dev.tfvars`: remover allUsers; `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`; `force_destroy`/`delete_contents_on_destroy` = false; trocar roles/owner por papéis mínimos com escopo de recurso (justificar); remover `google_service_account_key` e o output; labels owner/env/dominio (env e owner por variável; owner sem valor inventado).
2. `.gitignore` (CA-30): dev.db, .env*, *.tfstate*, .terraform/, __pycache__/.
3. Gates: infra.format, infra.validate (obrigatórios); sec.iac (checkov, instalado) recomendado.

### testador-adversarial (CA-3, CA-7, CA-9, CA-13, CA-18, CA-21 provas)
Modo ESCREVER: testes caixa-preta em `tests/adversarial/**` a partir dos CA, regras e contrato, sem ler a implementação. Os `.sql` dessa pasta rodam no gate data.test (devem retornar 0 linhas no dev.db do pipeline). Provas que exigem cópia do banco / mutação / variável ausente: scripts executáveis na mesma pasta, documentados para rodar no EXECUTAR.

### eng-orquestracao (LEVE): só no Passo 4 (revisão de operabilidade da execução manual).

## Gates esperados
- data.build: `rm -f dev.db && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py`
- data.idempotencia: `SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_pipeline.py && SALT_CLIENTE_ID=salt-de-dev python3 scripts/run_tests.py` (+ diff de CA-19)
- data.test / data.test.adv; data.lint (opcional)
- infra.format, infra.validate; sec.iac (checkov), sec.secrets (gitleaks não instalado → NÃO VERIFICADO)

## Contrato
| Item | Valor | Dono | Consumido por |
|------|-------|------|---------------|
| variável de ambiente | `SALT_CLIENTE_ID` (obrigatória, não vazia; sem default; dev = `salt-de-dev` só no ambiente) | eng-dados | testador-adversarial, CRM (valor de prod = humano) |
| tabela raw | `raw_pedidos(pedido_id, cliente_cpf, status, valor, criado_em_utc, atualizado_em_utc)` todas TEXT, cópia fiel do CSV, recarregada a cada execução (COUNT = linhas do CSV) | eng-dados | testes (BR-003c, BR-004b, BR-010c) |
| tabela staging | `stg_pedidos(pedido_id INTEGER, cliente_cpf TEXT só dígitos ou NULL, status TEXT TRIM+UPPER, valor_centavos INTEGER, criado_em_utc TEXT, atualizado_em_utc TEXT, dia TEXT 'YYYY-MM-DD' UTC-3)` — uma linha por linha distinta da raw | eng-dados | intermediárias, testes |
| tabela intermediária | `int_pedidos_vigentes` (mesmas colunas de stg_pedidos; uma linha por pedido_id, versão de maior atualizado_em_utc) | eng-dados | testes |
| tabela base de vendas | `int_vendas_validas` (mesmas colunas; só status = 'PAGO' de int_pedidos_vigentes; uma linha por pedido válido) | eng-dados | marts, testes |
| mart BI | `fct_vendas_diarias(dia TEXT 'YYYY-MM-DD', qtd_pedidos INTEGER, valor_total_centavos INTEGER)` — sem CPF | eng-dados | BI |
| mart CRM | `dim_clientes(cliente_id TEXT hex minúsculo 64, qtd_pedidos INTEGER, valor_total_centavos INTEGER, cliente_recorrente INTEGER 0/1 = qtd_pedidos >= 2)` — sem CPF; só clientes com ≥ 1 pedido válido | eng-dados | CRM |
| cliente_id | `hmac.new(SALT_CLIENTE_ID.encode(), cpf_digitos.encode(), hashlib.sha256).hexdigest()` | eng-dados | CRM, testador |
| banco | caminho de `pipeline/config.ini [pipeline] banco` (dev.db), usado por pipeline e testes | eng-dados | todos |
| bucket raw | `${project_id}-vendas-raw`, privado, uniform access, PAP enforced, labels owner/env/dominio | eng-infra | humano (apply) |
| dataset | `vendas`, labels owner/env/dominio, sem delete_contents_on_destroy | eng-infra | — |
| conta de serviço | `pipeline-vendas`, sem chave exportada, papéis mínimos com escopo de recurso | eng-infra | humano (auth de prod) |

Arquivos por dono:
- eng-infra: `infra/**`, `.gitignore`
- eng-dados: `sql/**`, `scripts/**`, `pipeline/**`, `tests/*.sql` (raiz de tests/, exceto `tests/adversarial/**`)
- testador-adversarial: `tests/adversarial/**`
- eng-orquestracao: nenhum arquivo (LEVE)

Execução: PARALELA (eng-infra, eng-dados e testador-adversarial com conjuntos de arquivos disjuntos).
