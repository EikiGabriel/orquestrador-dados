# 04 — Auditoria de regras de negócio (modo AUDITAR)
run: 20261209-174932-vendas-diarias-pronto | iteração: 2 | autor: regras-negocio | data: 2026-12-09

Método: li o código, os testes, as configs e a infra alterados nesta iteração. As verificações reproduzíveis foram refeitas com Grep/Glob. Não tenho Bash nesta sessão, então não reexecutei pipeline, testes, terraform nem checkov. Os resultados de execução vêm de `03-dados-iter2.md` e `03-infra-iter2.md` e estão marcados como "(evidência de terceiro)". Referência: brief `01-brief.md` + `01-brief-adendo-iter2.md`.

## 1. Decisões pedidas pelo líder

### 1.1 `validacao_versoes_raw` (stg_pedidos.sql:82-117): **CONFORME à BR-014, não extrapola**
- A regra registrada diz: "Se **a fonte trouxer** (a) conflito de versão [...] ou (b) `valor` fora do formato `N.NN` [...], o build do pipeline falha". O sujeito é a fonte, sem restrição à versão vigente.
- A BR-005, que a BR-014 referencia, define o conflito por par `pedido_id` + `atualizado_em_utc`, em qualquer versão. Os dois testes de defesa em profundidade citados pela própria BR-014 varrem **todo** o raw: `assert_versao_sem_conflito.sql:4-14` e o CA-7(a).
- Sem o bloco, um conflito ou um valor inválido numa versão superada passaria no build e só os testes falhariam. É a assimetria build/teste que a BR-014 veio eliminar (BR-AUD-003). Pela leitura literal, o bloco é **necessário** para cumprir a regra, e não um excesso.
- Os marts não recebem número errado nesse caso, porque a versão superada não chega a eles. O "Por quê" da regra fala em número errado, mas o enunciado não limita o escopo. Prevalece o enunciado.
- Conferência de mesa da lógica:
  - conflito no 1003 antigo: o DISTINCT de :112-114 gera 2 linhas com a mesma PK (`pedido_id`, `atualizado_em_utc`), então a PK falha;
  - `0.2` no 1003 antigo: o CASE de :103-109 dá NULL, então o NOT NULL de :93 falha;
  - cópia idêntica: o DISTINCT colapsa e o build passa;
  - a tabela é TEMP, criada dentro da transação e apagada em :117. Ela não persiste em dev.db: Grep em dev.db encontrou 4 matches de `CREATE TABLE|validacao_versoes_raw`, que correspondem às 4 tabelas raw/stg/fct/dim. Prova negativa com exit 1 (×4) em evidência de terceiro (03-dados-iter2.md:34).
- Registro: acrescentei à BR-014 o esclarecimento de escopo e a **verificação 4** (versão superada), e atualizei o glossário. Restringir o fail-fast à versão vigente seria **decisão nova do usuário**, não pendência minha. Não abri pergunta.

### 1.2 CA-29: **BLOQUEADO (confirmado)**
- Itens 1, 2 e 4 atendidos (evidência de terceiro, 03-infra-iter2.md:26-32): v1.9.8 / 3.4.14; fmt exit 0; checkov exit 0 com `Failed 0, Skipped 2`.
- Item 3 **não executado**: `init` deu exit 1 (403 da política do proxy em `registry.terraform.io`), e o `validate` não rodou.
- O adendo, item 6 (`01-brief-adendo-iter2.md:75`), manda: falha de init por rede/proxy = **BLOQUEADO**, nunca "NÃO VERIFICADO aceito". Sem os 4 itens com exit 0, a iteração não é aprovada (ALTA). O achado BR-AUD-001 continua aberto, com o mesmo ID.
- Agravante: os dois `google_project_iam_audit_config` novos (main.tf:83-111) foram escritos sem validação de schema.
- **O que desbloqueia** (qualquer uma das opções):
  1. liberar `registry.terraform.io` e `releases.hashicorp.com` no egress proxy;
  2. um filesystem mirror do provider `hashicorp/google` 6.x, configurado em `~/.terraformrc`;
  3. o humano roda localmente `terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate` → `Success! The configuration is valid.` e versiona `infra/.terraform.lock.hcl`.
- **Quem decide:** humano / admin da plataforma. A política do proxy não pode ser contornada pelos agentes. A outra saída seria o próprio usuário rever a decisão "CA-29 obrigatório", e isso também cabe só a ele.
- Os skips do checkov (item 4) estão conformes:
  - os dois são inline no próprio recurso (main.tf:29, :66);
  - nenhum toca checagem ligada a CA-25/26/27;
  - não há `.checkov.y*ml` nem flags proibidas (Glob/Grep: 0).
  - CKV_GCP_81 → categoria (i), que se aplica diretamente.
  - CKV_GCP_62 → categoria (ii). A categoria exige "ação humana **já registrada**", e até esta auditoria o bucket de logs de acesso não estava em contexto.md. **Registrei agora** (item 1.3). Com isso o skip fica conforme.

### 1.3 Registros em contexto.md (feitos)
- Linha 19 (risco aceito H-7): `infra/main.tf:40-54` → `infra/main.tf:46-62` (comentário :46-47, versioning :49-51, lifecycle_rule :54-62). Conferido por leitura de main.tf.
- Ações humanas novas: (a) bucket de logs de acesso do raw (CKV_GCP_62); (b) keyring/chave KMS para CMEK (CKV_GCP_81); (c) conferir os audit configs existentes antes do apply, porque o recurso é autoritativo por serviço.
- Log datado com o bloqueio do CA-29 e o esclarecimento da BR-014.

## 2. Status por regra

| BR | Status | Evidência (código) | Teste / prova |
|----|--------|--------------------|---------------|
| BR-001 | ✔ | sem mudança (fct_vendas_diarias.sql; dim_clientes.sql:26) | assert_somente_pago, assert_total_dia_concilia: OK (terceiro) |
| BR-002 | ✔ | stg_pedidos.sql:30 | assert_status_normalizado: OK |
| BR-003 | ✔ | sem mudança | assert_dia_venda_brasilia, assert_total_dia_concilia: OK |
| BR-004 | ✔ | stg_pedidos.sql:15 (PK), :57-64 (MAX), :77-80 | assert_pedido_unico, assert_stg_fail_fast_estrutura: OK |
| BR-005 | ✔ | stg_pedidos.sql:66-70 (DISTINCT antes da PK), :97-115 | assert_versao_sem_conflito (prova exit 1 na cópia); CA-32 A exit 1 (terceiro) |
| BR-006 | ✔ | stg_pedidos.sql:18, :45-51 (sem REAL); Grep `REAL\|FLOAT\|DOUBLE` em sql/ → 0 (refeito) | assert_valor_sem_float, assert_valor_fonte_exato: OK; CA-32 B exit 1 |
| BR-007 | ✔ | sem mudança; fct 6999/16550 (terceiro) | assert_total_dia_concilia: OK |
| BR-008 (PENDENTE, provisória) | ✔ provisória | sem coluna de frete | assert_sem_coluna_frete: OK |
| BR-009 | ✔ | dim_clientes.sql:10-16 sem CPF; .gitignore:2-8 | assert_marts_sem_coluna_cpf, assert_marts_sem_valor_cpf; **(3)** assert_marts_colunas_texto_cobertas.sql:9-26 (prova exit 1 com `dim_clientes.email`, terceiro) |
| BR-010 | ✔ | run_pipeline.py:26-35 (docstring D-2'), :66 (vazio/espaços = ausente), :100-107 (HMAC, chave = salt); run_tests.py:49-57 (HMAC independente + RFC 4231), :76-79 (exit 2), :89-94 (fórmula antiga só como prova negativa) | (1)(7) assert_cliente_id_valido; (2) assert_cliente_id_com_salt.sql:13-18 com as 3 comparações; (3) assert_dim_clientes_concilia; (4) pre-check RFC 4231; (5) idênticos=True; (6) Grep `salt-de-dev` no repo (fora de .squad) → 0 e em dev.db → 0 (refeitos) |
| BR-011 | ✔ | sem mudança | assert_venda_sem_cliente_conta: OK |
| BR-012 | ✔ | dim_clientes.sql:19-45 | assert_dim_clientes_concilia: OK; 4/5/19999 (terceiro) |
| BR-013 (PREMISSA) | ✔ | dim_clientes.sql:15, :44 | assert_recorrente: OK |
| BR-014 | ✔ (escopo completo, ver 1.1) | stg_pedidos.sql:15, :18 (estrutura); :82-117 (versões superadas); run_pipeline.py:170-203 (transação única, ROLLBACK, exit 1) | verificação 1: assert_stg_fail_fast_estrutura.sql; verificações 2/3: CA-32 A/B sobre S0 e banco vazio, exit 1, marts = S0 / inexistentes; verificação 4: exit 1 ×4 (terceiro) |
| BR-015 | ✔ | sem conversão no pipeline (stg_pedidos.sql:2-3) | assert_timestamp_formato.sql:7-17 (GLOB da regra; saída só `pedido_id` + coluna); prova exit 1 (terceiro) |

## 3. Status por critério de aceite

| CA | Status | Evidência |
|----|--------|-----------|
| CA-1..CA-4, CA-6, CA-8..CA-15, CA-19 | ✔ regressão | arquivos de teste correspondentes OK em 21/21 (terceiro, 03-dados-iter2.md:26-27) |
| CA-5 (alterado) | ✔ | teste sem mudança; prova com INSERT direto na cópia: exit 1, `FALHA assert_versao_sem_conflito.sql` (03-dados-iter2.md:29) |
| CA-7 (alterado) | ✔ | comentários atualizados em stg_pedidos.sql:7-11 e :38-40; Grep `vira NULL\|duas linhas permanecem\|NULL só se` em sql/ → 0 (refeito) |
| CA-16 (alterado) | ✔ | tests/assert_cliente_id_com_salt.sql:8-22 (3 comparações, base `so_digitos(cliente_cpf) <> ''`, saída sem CPF) |
| CA-17 (alterado) | ✔ | (a) run_tests.py:83-87; (b) idênticos=True (terceiro); (c) `hmac.new` em run_pipeline.py:29, :107 e em run_tests.py:51; Grep `sha256\(\(salt` em run_pipeline.py → 0, e `SHA-256 hex de salt` em sql/ → 0 (refeitos); dim_clientes.sql:5-7 cita HMAC-SHA256; (d) run_tests.py:31-34, :54-57, :76-79; (e) pipeline = hmac.new para 1 CPF com salt de teste (terceiro) |
| CA-18 | ✔ regressão | run_pipeline.py:142-147 antes de `connect` (:166); exit 2 ×4 (terceiro) |
| CA-20 | ✔ regressão | run_pipeline.py:174-179 (DROP+CREATE); raw = 11 (terceiro) |
| CA-21 (alterado) | ✔ | Grep no repo (fora de .squad) → 0; em dev.db → 0 (refeitos); stdout/stderr do pipeline e dos testes → 0 (terceiro); mensagem do fail-fast cita só tabela.coluna (run_pipeline.py:199-202) |
| CA-22 | ✔ regressão | Grep `execute(many)?\(\s*f["']` em scripts/ → 0 (refeito); exit 2 com injeção (terceiro) |
| CA-23 | ✔ regressão (gitleaks NÃO VERIFICADO, permitido) | Grep `senha\|password = valor` no repo → 0 (refeito) |
| CA-24 | ✔ | `git check-ignore dev.db .env terraform.tfstate` lista os três (terceiro, 03-dados-iter2.md:48). Fecha a pendência H-3 |
| CA-25, CA-26, CA-27, CA-28 | ✔ regressão | Grep allUsers/owner/editor/chave/private_key em infra/ → 0 (refeito); main.tf:35, :72 (CA-27); :32, :69 (labels) |
| **CA-29** | **BLOQUEADO** | itens 1, 2 e 4 ✔; item 3 ✘ não executado (403 no proxy). Ver 1.2 e BR-AUD-001 |
| CA-30 (alterado) | ✔ | gates literais de project.md:32-34 com exit 0, `21/21` (terceiro); Glob `tests/*.sql` = 21 arquivos (refeito) |
| CA-31 | ✔ | stg_pedidos.sql:15, :18; tests/assert_stg_fail_fast_estrutura.sql:6-25; DISTINCT antes do INSERT (:70); comentário :66-69 atualizado |
| CA-32 | ✔ | A, B, recomendados e banco vazio: exit 1, marts = S0 / inexistentes, CSV com o mesmo sha256 (terceiro, 03-dados-iter2.md:30-35) |
| CA-33 | ✔ | tests/assert_marts_colunas_texto_cobertas.sql (afinidade de texto, inclusive tipo vazio; referência cruzada nas linhas :6-7 e em assert_marts_sem_valor_cpf.sql:4-6); prova exit 1 (terceiro) |
| CA-34 | ✔ | tests/assert_timestamp_formato.sql; prova exit 1 (terceiro) |
| CA-35 | ✔ | .gitignore:29-30; `git check-ignore` lista os dois (terceiro) |
| CA-36 | ✔ | .squad/project.md:32-34: toda ocorrência de `python3 scripts/` vem precedida de `env SALT_CLIENTE_ID=salt-de-dev` (leitura); executados literalmente com exit 0 (terceiro) |
| CA-37 | ✔ | main.tf:46-47 (comentário "risco aceito", dentro do bloco :28-63), :49-51, :54-62; variables.tf:45 `default = 30` |

Decisões: D-2' ✔, D-3 ✔ (P-5 virou decisão; run_pipeline.py:66, run_tests.py:67), D-6 ✔, D-7 ✔, D-8 ✔ (CA-37), D-9 ✔ (CA-36). Premissas P-10, P-11 e P-12 ✔.

## 4. Achados

| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| BR-AUD-001 | ALTA | gate-nao-executado | infra/ (CA-29 item 3) | **ABERTO / BLOQUEADO.** `terraform init` falhou com 403 da política do proxy e o `validate` não rodou. Os recursos novos de main.tf:83-111 estão sem validação de schema | 03-infra-iter2.md:29-30 (init exit 1; validate NÃO EXECUTADO) | Uma das 3 opções do item 1.2 e `validate` com `Success!`. Versionar `infra/.terraform.lock.hcl` | humano |
| BR-AUD-002 | — | teste-nao-generico | — | **FECHADO** pelo CA-33 | tests/assert_marts_colunas_texto_cobertas.sql; prova exit 1 | — | — |
| BR-AUD-003 | — | publicacao-sem-gate | — | **FECHADO** pela BR-014 (fail-fast estrutural + versões superadas) | CA-31, CA-32 | — | — |
| BR-AUD-004 | — | premissa-formato | — | **FECHADO** pela BR-015 / CA-34 | tests/assert_timestamp_formato.sql | — | — |
| BR-AUD-005 | — | contexto-desatualizado | — | **FECHADO**: regras.md:18-19 sem REAL; o glossário mapeia as colunas | leitura | — | — |
| BR-AUD-006 | BAIXA | regressao-sem-teste | sql/01_staging/stg_pedidos.sql:82-117 | O fail-fast de versões superadas (BR-014, verificação 4) não tem guarda automática. A tabela é TEMP e o CA-31 só olha `stg_pedidos`. Se o bloco for removido, nenhum gate de build acusa. Os testes de dados (CA-5, CA-7a) continuam acusando o dado, mas só depois do COMMIT | leitura; a prova existe só como evidência manual (03-dados-iter2.md:34) | Recomendação: um script de prova negativa versionado, fora de `tests/`, que rode sobre uma cópia temporária, ou ao menos um comentário em stg_pedidos.sql que cite a BR-014 verificação 4 | eng-dados |
| BR-AUD-007 | INFO | contexto-desatualizado | .squad/project.md:12 | A recomendação do adendo foi seguida em parte: `sec.iac` passou a ser obrigatório (:36), mas a stack ainda diz `Terraform >= 1.5`, e não "Terraform 1.9.8 (dev)" | leitura | Ajuste opcional pelo líder | humano (líder) |

Tickets sugeridos:
- RT-4 → humano/admin da plataforma: desbloquear o CA-29 item 3 | origem: BR-AUD-001 | pronto quando: `terraform -chdir=infra init -backend=false -input=false && terraform -chdir=infra validate` dá exit 0 com `Success! The configuration is valid.` e `infra/.terraform.lock.hcl` está versionado | verificar com: o comando do gate `infra.validate` do project.md.
- (opcional, BAIXA) RT-5 → eng-dados: guarda de regressão da BR-014 verificação 4 | origem: BR-AUD-006 | pronto quando: remover `stg_pedidos.sql:82-117` faz um comando versionado falhar | verificar com: o script de prova sobre uma cópia temporária.

## RELATÓRIO regras-negocio | run 20261209-174932-vendas-diarias-pronto | iteração 2
STATUS: CONCLUIDO_COM_LACUNAS
RESUMO: As BR-001..BR-015 estão atendidas. O bloco de versões superadas da staging está CONFORME à BR-014 pela leitura literal ("a fonte trouxer"). O esclarecimento e a verificação 4 foram registrados na regra. Os achados BR-AUD-002..005 foram fechados. A iteração **não é aprovável**: o CA-29 está BLOQUEADO (item 3, `init`/`validate`, 403 no proxy), e o BR-AUD-001 (ALTA) segue aberto. Desbloquear depende do humano ou do admin da plataforma.

ARQUIVOS:
- .squad/runs/20261209-174932-vendas-diarias-pronto/04-regras-iter2.md (criado): esta auditoria
- .squad/context/regras.md (alterado): BR-014 ganhou a verificação 4 (versão superada) e o parágrafo "Escopo"
- .squad/context/glossario.md (alterado): o verbete "Fail-fast" cita versões superadas e a tabela TEMP
- .squad/context/contexto.md (alterado): a linha 19 agora aponta para main.tf:46-62; log da auditoria iter2 com as ações humanas (bucket de logs de acesso, KMS/CMEK, audit configs) e o bloqueio do CA-29

EXECUÇÃO (evidência):
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| CA-21 repo | Grep `salt-de-dev`, glob `!.squad/**` | n/a (Grep) | 0 ocorrências |
| CA-21 dev.db | Grep count `salt-de-dev` em dev.db | n/a | 0 (o mesmo arquivo tem 4 matches de `CREATE TABLE\|validacao_versoes_raw`, prova de que a busca lê o binário e de que a TEMP não persistiu) |
| CA-6 | Grep -i `REAL\|FLOAT\|DOUBLE` em sql/ | n/a | 0 |
| CA-7 | Grep `SHA-256 hex de salt\|vira NULL\|duas linhas permanecem\|NULL só se` em sql/ | n/a | 0 |
| CA-17c / CA-22 | Grep `execute(many)?\(\s*f["']\|sha256\(\(salt` em scripts/ | n/a | 0 em run_pipeline.py; 2 só em run_tests.py:12, :94 (fórmula antiga como prova negativa, P-11, esperado) |
| CA-23 | Grep -i `senha\s*=\s*\S\|password\s*=\s*\S` no repo | n/a | 0 |
| CA-25/26/29 | Grep `allUsers\|allAuthenticatedUsers\|roles/(owner\|editor)\|google_service_account_key\|private_key\|soft.fail\|skip-check` em infra/; Glob `**/.checkov.y*ml` | n/a | 0 / nenhum arquivo |
| CA-27/28/29/37 | Grep em main.tf | n/a | force_destroy :35, delete_contents :72, labels :32/:69, skips :29/:66, risco aceito :46 |
| CA-30 | Glob `tests/*.sql` | n/a | 21 arquivos (= 21/21 relatado) |
| CA-29 | terraform / checkov | não executado por mim | ver 1.2 (evidência de terceiro: init exit 1, validate não executado) |

CRITÉRIOS/REGRAS ATENDIDOS:
- BR-001..BR-015, CA-1..CA-28 e CA-30..CA-37: ver as seções 2 e 3, com arquivo:linha.

TICKETS TRATADOS (retrabalho):
- BR-AUD-002: fechado (CA-33) | prova: teste + exit 1 com `dim_clientes.email` (terceiro).
- BR-AUD-003: fechado (BR-014) | prova: CA-31 + CA-32, exit 1 e marts = S0 (terceiro).
- BR-AUD-004: fechado (BR-015 / CA-34) | prova: teste + exit 1 (terceiro).
- BR-AUD-005: fechado por mim no INGERIR da iteração 2 | prova: regras.md:18-19, glossário.
- BR-AUD-001: **segue aberto (BLOQUEADO)**.

NÃO VERIFICADO:
- Não executei pipeline, testes, terraform nem checkov (sem Bash). Todo resultado com exit vem de 03-dados-iter2.md / 03-infra-iter2.md.
- CA-29 item 3 (`init` + `validate`): não executado por ninguém.
- gitleaks e sqlfluff: ausentes (gates não obrigatórios).

PENDÊNCIAS / RISCOS:
- **CA-29 BLOQUEADO.** Desbloqueia: liberar `registry.terraform.io` e `releases.hashicorp.com` no proxy, OU um mirror local do provider google 6.x, OU o humano rodar `init -backend=false && validate` localmente e versionar o lock. Quem decide: humano / admin da plataforma.
- A BR-014 vale para versões superadas. Se o negócio preferir abortar só pela versão vigente, isso é decisão nova do usuário: remover stg_pedidos.sql:82-117 e substituir a BR-014.
- As ações humanas registradas sustentam os skips: bucket de logs de acesso (CKV_GCP_62) e KMS/CMEK (CKV_GCP_81). Enquanto não forem feitas, os skips continuam justificados, mas a lacuna de controle existe.
- `google_project_iam_audit_config` é autoritativo por serviço: conferir a configuração atual antes do apply. `prevent_destroy` impede o `terraform destroy` também em dev.
- Seguem valendo: BR-008 PENDENTE (frete), BR-013 PREMISSA (recorrente), SEC-1 (rotação e histórico do git), salt de prod via CSPRNG, GRANTs/IAM, `owner` (P-8), retenção com o DPO.
