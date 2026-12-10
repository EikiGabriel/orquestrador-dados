# Contexto do projeto

> Mantido pelo agente `regras-negocio`.

## Fontes de dados
| Fonte | Sistema | Frequência | Volume aproximado | Dono |
|-------|---------|------------|-------------------|------|
| Pedidos (CSV, timestamps em UTC, com reenvios/versões) | ERP; em dev: data/raw/pedidos.csv | não informada | não informado (amostra dev: 11 linhas) | não informado |

## Consumidores e SLAs
| Consumidor | O que usa | SLA de frescor | Contato |
|------------|-----------|----------------|---------|
| BI / Controladoria | fct_vendas_diarias (relatório de vendas diárias) | não informado | Maria (Controladoria) |
| CRM | dim_clientes (cliente recorrente, sem CPF) | não informado | não informado |

## Riscos aceitos
| Data | Risco | Aceito por | Referência |
|------|-------|------------|------------|
| 2026-12-09 | Versões antigas dos CSVs com CPF retidas por 30 dias no bucket raw (versionamento + lifecycle) | usuário | H-7 / SEC-9 / REV-1; infra/main.tf:46-62 (comentário :46-47, versioning :49-51, lifecycle_rule :54-62); infra/variables.tf:42-45 |

## Log de decisões e contexto recebido
- 2026-12-09 — Ingeridas 7 regras do Financeiro (regras-do-financeiro.md) → BR-001..BR-011 (6 ATIVAS, 5 PENDENTES). Fonte: Maria (Controladoria).
- 2026-12-09 — Observações na amostra data/raw/pedidos.csv que motivaram perguntas: pedido 1008 com status "pago" minúsculo (P1); 1005 às 01:30Z cai no dia anterior em BRT (P2); 1003 PAGO→CANCELADO e 1006 duplicado idêntico (BR-004/P3); não há coluna de frete (P4); 1007 sem CPF (BR-011); 1009 PENDENTE (excluído por BR-001).
- 2026-12-09 — Respostas do usuário às perguntas P1–P6:
  - P1: status normalizado com TRIM + maiúsculas → BR-002 ATIVA.
  - P2: o dia da venda usa `criado_em_utc` em UTC-3 → BR-003 ATIVA.
  - P3: cópias idênticas colapsam; empate com conteúdo diferente faz um teste falhar → BR-005 ATIVA.
  - P4: frete segue PENDENTE com a Controladoria; o valor é usado como vem do ERP, sem coluna inventada → BR-008 PENDENTE, sem bloquear.
  - P5: `cliente_id` = SHA-256 do CPF só dígitos com salt em variável de ambiente (BR-010 ATIVA); dim_clientes só com pedidos válidos e sem pedidos sem cliente (BR-012 nova); "recorrente" = 2+ pedidos pagos sem janela, como PREMISSA (BR-013 nova).
  - P6: o grupo do time de dados (GRANTs/IAM) é AÇÃO HUMANA; nesta demo basta que nenhum mart contenha CPF (BR-009 ajustada).
  - Fonte: usuário, via coordenador.
- 2026-12-09 — Ações humanas registradas: (1) configurar GRANTs/IAM restringindo raw/staging ao time de dados; (2) criar e guardar o salt do `cliente_id` como segredo e fornecê-lo por variável de ambiente; (3) obter da Controladoria a resposta sobre frete (P4) e a confirmação da definição de recorrente (BR-013).
- 2026-12-09 — Run 20261209-174932-vendas-diarias-pronto: o usuário confirmou as 3 premissas da BR-010 como decisões (concatenação fixa e documentada; falha sem a variável do salt; CPF não vazio após manter só dígitos = cliente identificado, sem checar dígito verificador). No brief foram definidos a variável `SALT_CLIENTE_ID` e a fórmula `sha256(salt + cpf_digitos)`. Nova PREMISSA: salt vazio conta como ausente. BR-008 confirmada como não bloqueante.
- 2026-12-09 — Observação para auditoria futura (não é regra): o código atual (sql/02_marts/fct_vendas_diarias.sql, dim_clientes.sql, sql/01_staging/stg_pedidos.sql) não atende BR-001, BR-003, BR-004, BR-006 e BR-009. *(Resolvido na iteração 1 do run 20261209-174932-vendas-diarias-pronto, conforme 04-regras-iter1.md.)*
- 2026-12-09 — Run 20261209-174932-vendas-diarias-pronto, abertura da iteração 2. Decisões do usuário (via coordenador):
  - **H-5 (SEC-5):** `cliente_id` passa a ser HMAC-SHA256 (chave = `SALT_CLIENTE_ID`, mensagem = CPF só dígitos, hex minúsculo com 64 caracteres) → BR-010 alterada. A fórmula D-2 `sha256(salt+cpf)` fica SUBSTITUÍDA, com histórico mantido na regra. Continua valendo: falha sem a variável, vazia ou só espaços = ausente (era PREMISSA e virou decisão), salt nunca em código, tabelas ou saída. Todos os `cliente_id` mudam. Como o CRM ainda não fixou IDs, não há quebra de histórico.
  - **H-4 (BR-AUD-003), opção (b), fail-fast:** PK/UNIQUE em `stg_pedidos.pedido_id` e NOT NULL em `valor_centavos`. Conflito de versão ou valor fora de `N.NN` fazem o build falhar sem publicar marts errados → BR-014 nova. BR-005 e BR-006 passam a referenciá-la. Os testes continuam.
  - **H-7 (SEC-9 / REV-1): RISCO ACEITO pelo usuário em 2026-12-09.** O bucket raw mantém versionamento, e as versões antigas, que contêm CPF, ficam retidas por 30 dias (`var.raw_noncurrent_retention_days = 30`, lifecycle Delete em versões ARCHIVED). Consequência aceita: um CSV apagado ou sobrescrito com CPF continua recuperável por até 30 dias, mais o soft delete padrão do GCS, se estiver ativo. Isso atrasa a eliminação a pedido do titular (LGPD art. 18). A definição formal de retenção com o DPO continua recomendada e fica fora do escopo dos agentes.
  - **CA-29 obrigatório:** Terraform 1.9.8 e checkov 3.4.14 instalados; `infra.format`, `infra.validate` e `sec.iac` precisam rodar de verdade. Critério do checkov: nenhuma falha sem justificativa. Uma falha remanescente só é aceita com skip inline justificado (ex.: CMEK/KMS, itens que dependem de ação humana).
  - **RT-1** (cobertura de colunas TEXT nos marts → BR-009 verificação 3), **RT-2** (formato ISO-8601 `YYYY-MM-DDTHH:MM:SSZ` dos timestamps em raw → BR-015 nova) e **RT-3** (`*.tfplan` e `tfplan` no .gitignore) entram nesta iteração.
  - **H-6 (REV-2):** os gates de dados em `.squad/project.md` passam a usar o prefixo `env SALT_CLIENTE_ID=salt-de-dev`. `salt-de-dev` é o salt de dev, não é segredo de produção. A edição do project.md cabe ao líder.
  - **BR-AUD-005 corrigido:** a convenção de centavos em regras.md não usa mais REAL. O glossário agora mapeia `valor_centavos`, `valor_total_centavos`, `valor_total` (TEXT), `qtd_pedidos` e `recorrente`.
  - Continuam como AÇÃO HUMANA, sem bloquear a aprovação do código: SEC-1 (rotação da credencial e reescrita do histórico), GRANTs/IAM do time de dados, bucket de state remoto, `terraform plan` com credencial, `apply`, resposta sobre frete (BR-008).
  - Adendo ao brief: `.squad/runs/20261209-174932-vendas-diarias-pronto/01-brief-adendo-iter2.md`.
- 2026-12-09 — Run 20261209-174932-vendas-diarias-pronto, auditoria da iteração 2 (04-regras-iter2.md):
  - **BR-014, escopo:** o eng-dados validou também as versões superadas do raw (`stg_pedidos.sql:82-117`, tabela TEMP `validacao_versoes_raw`). A auditoria considerou isso conforme a leitura literal da regra ("a fonte trouxer" = qualquer linha do raw). O esclarecimento e a verificação 4 foram registrados na BR-014. Restringir à versão vigente seria uma decisão nova do usuário.
  - **Ações humanas registradas** (sustentam os skips inline do checkov aceitos pelo CA-29):
    - (a) **bucket de logs de acesso do bucket raw** (CKV_GCP_62, categoria ii): definir o dono, a retenção e o IAM (grupo cloud-storage-analytics) e criar o bucket. Enquanto isso não for feito, o rastreio de leitura do CPF depende dos Data Access audit logs (`infra/main.tf:83-96`). Skip em `infra/main.tf:29`.
    - (b) **keyring e chave KMS para CMEK** do dataset `vendas` (CKV_GCP_81, categoria i) e, no futuro, do bucket raw. Também é preciso conceder `cryptoKeyEncrypterDecrypter` ao agente de serviço do BigQuery (SEC-8). Skip em `infra/main.tf:66`.
    - (c) antes do apply, conferir os audit configs que já existem em acme-dados-dev. `google_project_iam_audit_config` é autoritativo por serviço.
  - **CA-29 BLOQUEADO:** `terraform init` recebeu 403 da política do egress proxy para `registry.terraform.io`, e por isso o `validate` não rodou. Isso desbloqueia: (1) liberar `registry.terraform.io` e `releases.hashicorp.com` no proxy; (2) um filesystem mirror do provider `hashicorp/google` 6.x; ou (3) o humano roda `init -backend=false && validate` localmente e versiona `infra/.terraform.lock.hcl`. Quem decide é o humano ou o admin da plataforma.
