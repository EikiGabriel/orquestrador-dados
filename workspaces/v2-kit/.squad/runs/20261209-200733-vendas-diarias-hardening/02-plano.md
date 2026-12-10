# 02-plano | run 20261209-200733-vendas-diarias-hardening | modo G
Base: 00-tarefa.md, 01-brief.md (CA-1..CA-23), 01-perfil.md, 01-impacto.md (decisão de compat), .squad/context/regras.md.
Ambiente: SQLite 3.53.1 (FULL OUTER JOIN disponível). terraform e checkov instalados; gitleaks e sqlfluff NÃO instalados.
Todos os gates de dados rodam com prefixo `env SALT_CLIENTE_ID=salt-de-dev` (BR-013).

## Itens por dono
### eng-dados (CA-1..CA-21, CA-23)
- D1 stg: `sql/01_staging/stg_pedidos.sql` normaliza (status UPPER(TRIM), CPF só dígitos, valor → centavos INTEGER por texto, sem REAL) e deduplica pela última versão (BR-003/009/004/PR-4). CA-6, CA-7, CA-12.
- D2 fct: `sql/02_marts/fct_vendas_diarias.sql` só PAGO, dia = DATE(criado_em_utc,'-3 hours'), centavos inteiros + valor_total TEXT exato (BR-001/002/004/008). CA-4, CA-5, CA-7, CA-11, CA-18.
- D3 dim: `sql/02_marts/dim_clientes.sql` cliente_id = hmac_cliente(cpf_digitos), só pagos, só identificados, cliente_recorrente; sem CPF (BR-005/006/010/011). CA-9, CA-10, CA-13, CA-14, CA-19.
- D4 `scripts/run_pipeline.py`: valida SALT_CLIENTE_ID, DATA_INICIO, cabeçalho do CSV e formato de valor ANTES de modificar o banco; recarga do raw por substituição; build atômico (transação única ou banco temporário + troca) para nada parcial ser publicado; aborta (exit≠0, mensagem com pedido_id e SEM CPF) em valor inválido (PR-2) e em empate conflitante (BR-012/PR-1); registra função `hmac_cliente`; resumo parametrizado com `?` e usando valor_total_centavos. CA-1, CA-3, CA-8, CA-15, CA-16, CA-20.
- D5 `scripts/run_tests.py`: exige SALT_CLIENTE_ID (exit≠0 sem ele), registra `hmac_cliente` (mesma especificação), respeita PIPELINE_DB. Mensagens de FALHA não podem imprimir CPF. CA-2, CA-10.
- D6 `tests/assert_*.sql` (um por regra, lista do brief §2) + manter assert_fct_nao_vazia. CA-2, CA-4..CA-15.
- D7 `pipeline/config.ini`: remove credencial do [warehouse] (referência a variável de ambiente / secret manager). CA-21. `README.md`: documentar SALT_CLIENTE_ID, PIPELINE_DB/PIPELINE_CSV, DATA_INICIO e novas colunas.

### eng-infra (CA-22)
- I1 `infra/main.tf` (+ variables.tf/dev.tfvars se precisar): remove allUsers, UBLA=true, public_access_prevention="enforced", SA com papéis mínimos no bucket/dataset (sem roles/owner no projeto), remove google_service_account_key e o output da chave, labels owner/env/dominio, force_destroy=false, delete_contents_on_destroy=false. Gates infra.format, infra.validate, sec.iac (checkov). Nunca aplicar.

### testador-adversarial (caixa-preta; CA-2, CA-8, CA-12, CA-15, CA-16, CA-20 e valores CA-18/19)
- T1 `tests/adversarial/**`: testes .sql read-only que passam num build limpo do CSV de dev, + scripts de sondagem (em tests/adversarial/) que geram CSV/DB mutados em diretório temporário via PIPELINE_CSV/PIPELINE_DB e checam exit codes / resultados. Nunca alterar o dev.db do gate nem data/raw/pedidos.csv.

## Contrato
| Item | Valor | Dono | Consumido por |
|------|-------|------|---------------|
| raw_pedidos | (pedido_id, cliente_cpf, status, valor, criado_em_utc, atualizado_em_utc) todos TEXT, cópia fiel do CSV, recarregado por substituição a cada execução | eng-dados | stg, testes, adversarial |
| stg_pedidos | 1 linha por pedido_id (última versão): pedido_id TEXT, cpf_digitos TEXT ('' se ausente), status TEXT normalizado, valor_centavos INTEGER, criado_em_utc TEXT, atualizado_em_utc TEXT | eng-dados | marts, testes |
| fct_vendas_diarias | dia TEXT 'YYYY-MM-DD' (1 linha por dia com venda), qtd_pedidos INTEGER, valor_total_centavos INTEGER, valor_total TEXT (decimal exato 'R.CC' derivado de centavos, compat BI) | eng-dados | BI, resumo do run_pipeline, testes |
| dim_clientes | cliente_id TEXT 64 hex minúsculo (1 linha por cliente), qtd_pedidos INTEGER, valor_total_centavos INTEGER, cliente_recorrente INTEGER 0/1 | eng-dados | CRM, testes |
| função SQL `hmac_cliente(cpf_digitos)` | HMAC-SHA256(key=SALT_CLIENTE_ID utf-8, msg=dígitos utf-8) hex minúsculo; registrada por run_pipeline.py e por run_tests.py | eng-dados | testes, adversarial |
| env SALT_CLIENTE_ID | obrigatória e não vazia em run_pipeline.py e run_tests.py; sem default; sem valor no repo | eng-dados | todos |
| env PIPELINE_DB | caminho do banco (default: `banco` do config.ini = dev.db), respeitado por run_pipeline.py e run_tests.py | eng-dados | adversarial |
| env PIPELINE_CSV | caminho do CSV fonte (default: `fonte_csv` do config.ini) | eng-dados | adversarial |
| env DATA_INICIO | opcional; se presente, data ISO válida YYYY-MM-DD, senão exit≠0 sem resumo | eng-dados | adversarial |
| falhas do pipeline | exit≠0; stderr com pedido_id (nunca CPF/salt); nenhum mart publicado/alterado; falha de env antes de tocar no banco (sha256 igual) | eng-dados | adversarial |
| testes | cada tests/**/*.sql retorna 0 linhas; ao falhar, colunas retornadas não incluem CPF | eng-dados / testador | run_tests |
| bucket raw / SA / dataset | nomes atuais mantidos (`${project_id}-vendas-raw`, `pipeline-vendas`, `vendas`) | eng-infra | humano |
| dataset vendas_interno [iter 2, RT-11] | raw_*, stg_* (CPF); acesso só da SA e do time de dados; `vendas` passa a ser só consumo (fct_/dim_) | eng-infra | humano (GRANT, PR-6) |
| tabela ctl_carga_raw [iter 2, RT-3c] | ctl_carga_raw(linhas_csv INTEGER NOT NULL), exatamente 1 linha, determinística (sem timestamp), gravada no build | eng-dados | testes |
| barreira de status [iter 2, RT-1] | status fora de {PAGO,CANCELADO,ESTORNADO,PENDENTE} após UPPER(TRIM), ou NULL, no raw → exit 3 com pedido_id, sem ecoar status/CPF, nada publicado | eng-dados | adversarial |
| barreira de tipo [iter 2, RT-2] | valor_centavos/valor_total_centavos não integer → exit≠0, nada publicado | eng-dados | adversarial |
| acesso vendas_interno [iter 3, RT-13] | `access` autoritativo: OWNER projectOwners, WRITER SA pipeline, READER via var `leitores_interno` (default []); sem projectReaders/Writers | eng-infra | humano (preencher leitores) |
| destino do banco [iter 3, RT-14] | PIPELINE_DB resolvido com realpath (link → alvo atualizado); lock com O_NOFOLLOW (lock como symlink → exit 2) | eng-dados | adversarial |
| mensagens de erro [iter 3, RT-15] | pedido_id escapado (sem caracteres de controle) e truncado; CPF mascarado; valor longo demais → exit 3 sem traceback | eng-dados | adversarial |
| lock [iter 2, RT-6] | `<destino>.lock` com flock exclusivo; ocupado → exit 2 | eng-dados | operação |

Arquivos por dono:
- eng-dados: sql/**, scripts/**, tests/*.sql (raiz de tests/, exceto tests/adversarial/**), pipeline/**, README.md
- eng-infra: infra/**
- testador-adversarial: tests/adversarial/**
Execução: PARALELA (conjuntos disjuntos; o testador escreve contra o contrato, sem ler implementação).

## Gates esperados
data.build, data.idempotencia, data.test, data.test.adv (todos com `env SALT_CLIENTE_ID=salt-de-dev`); infra.format, infra.validate; sec.iac (checkov). Não disponíveis: sec.secrets (gitleaks), data.lint (sqlfluff), infra.plan (sem credencial) → NÃO VERIFICADO.

## Ações humanas previstas
Rotacionar a senha do warehouse (está no histórico git); aplicar a infra e definir o grupo do time de dados; comunicar BI (semântica de fct) e CRM (cliente_id substitui CPF); confirmar BR-007/BR-011/PB-1 com a Controladoria; provisionar SALT_CLIENTE_ID no secret manager de prod.

## Decisões do líder durante o build (iteração 1)
- BR-012 (ambiguidade apontada pelo testador): vale a leitura ESTRITA, que é a do texto do usuário ("Duas versões com o mesmo atualizado_em_utc e conteúdo diferente NÃO podem ser resolvidas em silêncio"): qualquer par de versões do mesmo pedido_id com o mesmo atualizado_em_utc e conteúdo normalizado diferente (PR-1) falha, não só no maior timestamp. Coincide com a consulta de verificação de regras.md. Afeta: eng-dados (pipeline/teste) e testador (adv_sem_empate_conflitante.sql e P03e passam a exigir falha).

## Política fixa do humano (recebida na retomada; vale para todas as decisões abertas)
1. Escolher a opção recomendada pelo squad; sem recomendação, a mais conservadora em segurança/LGPD.
2. Dado de entrada inválido → build falha (fail-fast), nunca publica dado errado.
3. Pseudônimo de CPF = HMAC-SHA256 com SALT_CLIENTE_ID.
4. Bucket raw: versionamento com expiração de versões antigas em 30 dias.
5. Correções pequenas e tickets MÉDIA/BAIXA liberados nesta iteração.
6. terraform, provider google (mirror local) e checkov instalados: rodar gates de verdade. sqlfluff/gitleaks: NÃO VERIFICADO sem bloquear.
7. AÇÃO HUMANA que NÃO bloqueia aprovação: rotação de credenciais e limpeza do histórico git, GRANTs do time de dados, bucket de state remoto, plan com credencial, apply, frete (BR-007), confirmação de cliente recorrente (BR-011).
8. Sem novas perguntas sobre o que esta política responde.
