# Catálogo de erros

> Mantido pelo agente `qualidade`. Cada categoria de achado CRÍTICA/ALTA/MÉDIA ganha uma entrada; 2+ ocorrências → vai para `checklist.md`.
> Contagem: uma ocorrência por achado distinto por run/iteração. O mesmo achado repetido por auditor e revisor na mesma iteração conta 1.

### ERR-001 — segredo-historico: senha de produção removida da cópia de trabalho, mas viva no histórico do git
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; SEC-1)
- Severidade típica: ALTA
- Sintoma: `pipeline/config.ini` sem senha no HEAD, mas a senha do warehouse (svc_pipeline) continua em 2 commits. O gate `gitleaks --no-git` não a enxerga (SEC-10).
- Causa raiz: a correção olhou só a cópia de trabalho; o gate de segredos não varre o histórico.
- Prevenção: rotacionar a credencial (humano), reescrever o histórico antes de qualquer push, e rodar gitleaks com histórico (`gitleaks detect`).
- No checklist: não (1 ocorrência)

### ERR-002 — gate-nao-executado: gate obrigatório do CA sem evidência de execução
- Ocorrências: 3 (runs: 20261209-174932-vendas-diarias-pronto; iter 1: terraform fmt/validate em eng-infra, BR-AUD-001; sqlfluff e gitleaks em eng-dados; iter 2: terraform init exit 1 por 403 do proxy em registry.terraform.io, validate não rodou, BR-AUD-001 reincidiu com causa ambiental diferente da iter 1)
- Severidade típica: ALTA (quando o gate é exigido por um CA, como o CA-29)
- Sintoma: relatório com "NÃO EXECUTADO"; o CA fica sem comprovação e o veredito é BLOQUEADO. Estilo "parecido com fmt" não substitui o gate.
- Causa raiz: ferramentas ausentes no ambiente e Bash negado aos agentes, sem pré-voo que detecte isso antes do build (ver ERR-011).
- Prevenção: pré-voo (`command -v terraform checkov sqlfluff gitleaks`) antes de despachar engenheiros; gate de CA não executado = ALTA até evidência ou aceite humano por escrito. O pré-voo também deve testar a rede (`terraform init -backend=false` ou mirror do provider): na iter 2 as ferramentas existiam (terraform 1.9.8, checkov 3.4.14) e só o egress proxy impediu o gate. Saídas: liberar registry.terraform.io e releases.hashicorp.com, mirror local do provider, execução local pelo humano, ou o humano rever por escrito o CA-29 item 3.
- Status no encerramento do run: RESOLVIDO (reavaliação do revisor, 05-revisao-iter2-desbloqueio.md). Provider hashicorp/google 6.12.0 instalado como mirror local; init exit 0, validate "Success!", fmt exit 0, checkov 10/0/2; nenhum código mudou; BR-AUD-001 FECHADO; veredito APROVADO.
- Causa raiz ambiental: o proxy de egress não tinha regra para registry.terraform.io (403), e nenhum pré-voo detectou isso antes do build. Não foi defeito de código; o bloqueio durou da iter 1 à reavaliação da iter 2.
- Prevenção adicional: mirror do provider (ou regra de proxy para registry.terraform.io e releases.hashicorp.com) disponível ANTES do run; `terraform init -backend=false` no pré-voo. Quando usar mirror, versionar o lock completo (ver ERR-013).
- No checklist: sim

### ERR-003 — dados-pessoais-acesso: staging com CPF e marts no mesmo dataset, ACL padrão
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; SEC-2)
- Severidade típica: MÉDIA (vira ALTA quando o pipeline gravar no BigQuery)
- Sintoma: dar acesso de BI/CRM aos marts no dataset `vendas` expõe o CPF da staging (projectReaders = READER por padrão).
- Causa raiz: dataset único sem `access` explícito; o plano I1-I4 não previa separação.
- Prevenção: datasets separados (`vendas_staging`, `vendas_marts`) com ACL explícita; decisão de acesso é humana.
- No checklist: não (1 ocorrência)

### ERR-004 — auditoria-logs: sem Data Access audit logs em storage e bigquery
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; SEC-3)
- Severidade típica: MÉDIA
- Sintoma: leitura de dado pessoal sem rastro (LGPD art. 37).
- Causa raiz: IaC cobre recursos e IAM, mas não `google_project_iam_audit_config`.
- Prevenção: audit config para storage e bigquery; opcional logging no bucket.
- No checklist: não (1 ocorrência)

### ERR-005 — iac-state: state do Terraform local, sem backend remoto
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; SEC-4)
- Severidade típica: MÉDIA
- Sintoma: state sem lock, sem criptografia gerenciada e sem controle de acesso; state antigo aplicado pode conter a `private_key` da SA.
- Causa raiz: backend nunca configurado; a versão anterior exportava a chave como output.
- Prevenção: `backend "gcs"` em bucket dedicado (versionado, UBLA, PAP enforced, IAM restrito); descartar o state local antigo (humano cria o bucket).
- No checklist: não (1 ocorrência)

### ERR-006 — pseudonimizacao: salt funciona como chave secreta mas aceita qualquer valor não vazio
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; SEC-5)
- Severidade típica: MÉDIA
- Sintoma: espaço de CPF pequeno (~10^9 a 10^11) permite força bruta com salt conhecido ou fraco; `salt-de-dev` aparece em .squad/runs/* e events.jsonl.
- Causa raiz: sha256(salt||cpf) tratado como hash simples; sem requisito de força do salt fora de dev.
- Prevenção: decisão da iteração 2: HMAC-SHA256 no lugar de sha256(salt||cpf) (altera D-2, antes de o CRM fixar IDs); salt de prod via CSPRNG no Secret Manager, diferente do de dev; validação de força mínima fora de dev.
- Status: PARCIALMENTE RESOLVIDO na iter 2: (c) HMAC-SHA256 feito (run_pipeline.py:107, vetor RFC 4231). Abertos: (a) tamanho mínimo do salt fora de dev (eng-dados) e (b) chave de produção via CSPRNG no Secret Manager (humano). SEC-5 segue MÉDIA.
- No checklist: não (1 ocorrência)

### ERR-007 — teste-nao-generico: teste de CPF em valor lista colunas à mão
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; BR-AUD-002)
- Severidade típica: MÉDIA
- Sintoma: `assert_marts_sem_valor_cpf.sql` cobre só as 4 colunas texto atuais; coluna ou mart novo com CPF passa sem alerta.
- Causa raiz: SQLite não tem SQL dinâmico; o teste foi escrito com UNION ALL fixo.
- Prevenção: RT-1 (`assert_marts_colunas_texto_cobertas.sql` via `pragma_table_info`), que falha se houver coluna TEXT de mart fora da lista coberta.
- Status: RESOLVIDO na iter 2 (CA-33; prova negativa exit 1 com `dim_clientes.email`; BR-AUD-002 fechado). Limite residual: o teste não acusa coluna removida da lista do CA-13.
- No checklist: não (1 ocorrência, resolvido)

### ERR-008 — publicacao-sem-gate: build faz COMMIT dos marts com dado errado e só os testes acusam
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; BR-AUD-003, evidência no REV)
- Severidade típica: MÉDIA
- Sintoma: com conflito do pedido 1006 publica ('2026-11-02', 4, 28650); com 19.9 em 1001 publica ('2026-11-01', 3, 5009).
- Causa raiz: validação de dado só em `run_tests.py`, depois do COMMIT.
- Prevenção: decisão da iteração 2: fail-fast com PRIMARY KEY/UNIQUE em `stg_pedidos.pedido_id` e NOT NULL em `valor_centavos` (a opção (b) do H-4).
- Status: RESOLVIDO na iter 2 (BR-014, CA-31 e CA-32: exit 1 em 14+ cenários, marts preservados ou inexistentes; BR-AUD-003 fechado). Resta BR-AUD-006 (BAIXA): sem guarda automática para a verificação 4 (versões superadas, tabela TEMP).
- No checklist: não (1 ocorrência, resolvido)

### ERR-009 — retencao-lgpd: versionamento do bucket raw (30 dias) retém objetos apagados com CPF
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; REV-1, liga SEC-9)
- Severidade típica: MÉDIA
- Sintoma: objeto apagado do raw continua recuperável por 30 dias, sem decisão de retenção do negócio/DPO (LGPD art. 18).
- Causa raiz: versionamento e lifecycle adicionados fora do plano I1-I4, sem regra de retenção.
- Prevenção: decisão da iteração 2: manter versionamento 30d como RISCO ACEITO (humano). Registrar a aceitação em `99-final.md`; reavaliar com o DPO antes de prod.
- Status: RISCO ACEITO (D-8/CA-37; comentário em main.tf:46-47, default = 30). REV-1 e SEC-9 fechados na iter 2.
- No checklist: não (risco aceito; 1 ocorrência)

### ERR-010 — gate-ambiente: gates de dados do project.md falham sem `env SALT_CLIENTE_ID=...`
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; REV-2)
- Severidade típica: MÉDIA
- Sintoma: `data.build` e `data.test` do .squad/project.md:32-34 saem com exit 2 se executados literalmente.
- Causa raiz: a regra D-3 (salt obrigatório) não foi refletida no project.md; os engenheiros sinalizaram, mas não podiam alterar o arquivo.
- Prevenção: prefixar os gates com `env SALT_CLIENTE_ID=<salt>` (H-6, líder/humano).
- Status: RESOLVIDO na iter 2 (CA-36; gates literais do project.md com exit 0, 21/21; REV-2 fechado).
- No checklist: não (1 ocorrência, resolvido)

### ERR-011 — ambiente-bloqueio: agentes sem Bash e falso positivo do squad-guard (entrada de processo)
- Ocorrências: 9 (runs: 20261209-174932-vendas-diarias-pronto; iter 1: eng-dados, eng-infra, seguranca, regras-negocio, revisor; iter 2: eng-infra (proxy 403 + comandos compostos negados), eng-dados (`; echo $?` negado), regras-negocio (sem Bash), seguranca (git negado, sem ferramenta de escrita); REV-4: pré-voo do checklist falha de novo, sqlfluff/gitleaks ausentes)
- Severidade típica: processo (gera ALTA indireta via ERR-002)
- Sintoma: (a) agentes sem Bash ou com Bash negado após a primeira chamada (comandos compostos `&&`, `;`, `echo $?` e `git check-ignore` negados); (b) o hook squad-guard bloqueou uma verificação Python do .gitignore por falso positivo, pois "prod" aparece no slug do run (`vendas-diarias-pronto`) e em nome de arquivo ("pronto" contém "prod"); o revisor não contornou, conforme o protocolo.
- Causa raiz: permissões da sessão restritivas para subagentes e padrão do guardrail por substring "prod" sem fronteira de palavra. Sem pré-voo, a lacuna só aparece no relatório.
- Prevenção: (1) pré-voo de ferramentas e permissões antes do build; (2) ajustar o padrão em `.squad/guardrails.json` para casar `prod` como palavra inteira (decisão do humano, não do squad); (3) evitar "prod" como prefixo de slug de run; (4) gates como comandos simples, um por chamada; (5) incluir egress/proxy no pré-voo e dar ferramenta de escrita aos agentes que gravam o próprio relatório (seguranca e revisor dependeram do líder para salvar).
- No checklist: sim (item de pré-voo)

### ERR-012 — dado-pessoal-log: saída de falha de teste imprime valor reversível ou dado pessoal
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; iter 2: SEC-12 e REV-3, mesmo achado contado 1)
- Severidade típica: BAIXA (sobe para MÉDIA se o log for retido fora do dev)
- Sintoma: na falha das comparações 1/2 do CA-16, `run_tests.py` imprime `cliente_id = sha256(cpf)` sem chave, reversível por força bruta; o CPF vaza em log (só na falha).
- Causa raiz: o CA-21 cobriu o caminho de sucesso e as mensagens do fail-fast, mas não a saída dos testes quando falham; a consulta devolve a linha inteira em vez de só o identificador.
- Prevenção: toda saída de falha de teste devolve só identificador e nome do problema (comparação, COUNT(*), tabela.coluna), nunca CPF, hash sem chave ou salt (RT-5, opcional). Prova negativa que varre a saída por CPF e salt.
- No checklist: não (1 ocorrência)

### ERR-013 — procedencia-provider: provider Terraform via mirror local sem assinatura e lock incompleto
- Ocorrências: 1 (runs: 20261209-174932-vendas-diarias-pronto; REV-5 e REV-6, BAIXA, achados na reavaliação da iter 2)
- Severidade típica: BAIXA (sobe se o mirror virar o caminho padrão de CI)
- Sintoma: (REV-5) `.terraform.lock.hcl` sem versionar e só com hash linux_amd64; outra plataforma ou o CI não reproduz o init. (REV-6) o mirror não tem assinatura verificável e o SHA256 foi conferido só pelo usuário, sem evidência no repositório.
- Causa raiz: o desbloqueio do ERR-002 foi um contorno ambiental (mirror), não o registry oficial, que valida assinatura e gera hashes multiplataforma.
- Prevenção: `terraform providers lock` com as plataformas-alvo quando houver rede para o registry oficial, versionar o lock, registrar o SHA256 esperado e quem o conferiu; refazer o init pelo registry assim que o proxy permitir.
- No checklist: não (1 ocorrência; BAIXA, aberta)
