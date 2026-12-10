# Plano — run 20261210-162103-pipeline-vendas-diarias-pronto-para (modo G, iter 1)

Fontes: 00-tarefa.md, 01-brief.md (CA-01..CA-55, P-1..P-8), 01-perfil.md, 01-impacto.md, .squad/context/regras.md.
Decisão do líder: premissas P-1..P-8 do brief aceitas como PREMISSA conservadora (instrução do usuário: "registre como PREMISSA e siga"). A QUEBRA do CRM (CPF → cliente_id) é exigida por BR-005/BR-006: troca no lugar, sem dim_clientes_v2 nem view com CPF; aviso ao CRM/BI vira ação humana.

## Contrato
| Objeto | Colunas / tipo | Dono |
|---|---|---|
| raw_pedidos | recriada a cada execução (DROP+CREATE), 6 colunas TEXT como no CSV | eng-dados |
| stg_pedidos | 1 linha por pedido_id (versão vigente BR-003, dedup); pedido_id INTEGER, cliente_cpf_digitos TEXT NULL (só dígitos; vazio→NULL; só na staging), status TEXT (TRIM+UPPER), valor_centavos INTEGER, criado_em_utc TEXT, atualizado_em_utc TEXT, dia_venda TEXT (DATE(criado_em_utc,'-3 hours')) | eng-dados |
| fct_vendas_diarias | dia TEXT, qtd_pedidos INTEGER, valor_total_centavos INTEGER — só status PAGO, inclui pedido sem cliente | eng-dados |
| dim_clientes | cliente_id TEXT (HMAC-SHA256 hex minúsculo, 64 chars), qtd_pedidos INTEGER, valor_total_centavos INTEGER, recorrente INTEGER 0/1 (qtd_pedidos ≥ 2) — só PAGO, só cliente identificado, sem CPF | eng-dados |
| HMAC | calculado em Python (hmac+hashlib) e registrado no SQLite via create_function; sem SALT_CLIENTE_ID → exit ≠ 0 antes de publicar marts | eng-dados |
| Validações pré-publicação | valor fora de ^\d+\.\d{2}$ → falha; empate (pedido_id, atualizado_em_utc) com conteúdo diferente → falha (BR-011) | eng-dados |

Arquivos e donos (conjuntos disjuntos):
- eng-dados: scripts/run_pipeline.py, sql/01_staging/stg_pedidos.sql, sql/02_marts/fct_vendas_diarias.sql, sql/02_marts/dim_clientes.sql, tests/assert_*.sql (um por regra), pipeline/config.ini, README.md.
- eng-infra: infra/main.tf, infra/variables.tf (dev.tfvars só se precisar de variável nova).
- testador-adversarial: tests/adversarial/ (Passo 4).

## Itens
| # | Item | Dono | Dific. | CA |
|---|---|---|---|---|
| I-1 | raw recriada a cada execução (idempotência) | eng-dados | media | CA-54, P-7 |
| I-2 | stg: status normalizado, CPF só dígitos, valor em centavos inteiros sem float, dia_venda UTC-3 fixo, versão vigente + dedup | eng-dados | alta | BR-001..004, BR-008 |
| I-3 | Falhar em empate de versão e em valor fora do padrão, antes dos marts | eng-dados | alta | BR-011, P-4, P-6 |
| I-4 | fct_vendas_diarias: só PAGO, por dia_venda, centavos; total do dia bate ao centavo | eng-dados | alta | BR-001/002/004/007/008, P-2 |
| I-5 | dim_clientes com cliente_id HMAC, sem CPF, recorrente; falha sem SALT_CLIENTE_ID | eng-dados | alta | BR-005/006/009/010/012, P-1, P-5 |
| I-6 | Resumo sem SQL injection (DATA_INICIO por parâmetro + validação de data) | eng-dados | media | segurança |
| I-7 | Remover senha de config.ini; credencial do warehouse só por variável de ambiente | eng-dados | media | segurança |
| I-8 | Um teste tests/assert_<regra>.sql para cada BR aplicável + sem CPF em fct/dim | eng-dados | media | "cobrir cada regra com teste" |
| I-9 | README: SALT_CLIENTE_ID, credencial por env, mudança de contrato BI/CRM, falhas intencionais | eng-dados | baixa | CA-55 |
| I-10 | Bucket: sem allUsers, uniform access, public_access_prevention enforced, force_destroy=false, labels owner/env/dominio | eng-infra | alta | segurança, convenção |
| I-11 | SA: remover roles/owner (papéis mínimos no bucket e no dataset), remover chave exportada e output; dataset sem delete_contents_on_destroy e com labels | eng-infra | alta | segurança |
| I-12 | Acesso do time de dados/BI parametrizado por variável (sem default público); GRANT real é ação humana | eng-infra | media | BR-013 |

Ações humanas previstas: rotacionar a senha do warehouse (vazou no histórico git); avisar CRM e BI da quebra de contrato; definir grupo do time de dados; terraform apply.
