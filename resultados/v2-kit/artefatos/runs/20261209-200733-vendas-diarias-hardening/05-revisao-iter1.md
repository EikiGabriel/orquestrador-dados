# 05-revisao-iter1 (revisor, iteração 1)
VEREDITO: MUDANÇAS_SOLICITADAS
Motivo: REV-001 ALTA aberto. A decisão do líder sobre PR-13 (status fora do domínio aborta) não foi implementada nem testada. Medição do revisor: QUITADO, `PAGO<TAB>` e PAG0 dão exit 0 e passam 28/28.

## Rubrica
| dimensão | nota | evidência |
|---|---|---|
| correcao | 1 | Valores de dev corretos e provados. Bordas abertas: REV-001 (status sai em silêncio) e REV-002 (valor com mais de 19 dígitos vira REAL e é publicado) |
| regras | 1 | BR-001..006, 008..010, 012 (estrita) e 013 atendidas e testadas. PR-13 sem implementação nem teste; regras.md desatualizado (REV-005) |
| seguranca | 1 | Sem CRÍTICA. SEC-001 é AÇÃO HUMANA. Abertos: SEC-002/003/004 (MÉDIA) e SEC-005/006 (BAIXA) |
| testes | 1 | Gates verdes e CAs com teste. A suíte eng é fraca em ADV-001..003; status fora do domínio sem teste |
| escopo | 2 | Endurecimento coerente com o pedido; nenhum engenheiro escreveu fora dos seus arquivos |

## Gates reexecutados (todos batem com o relatado)
data.build 0 | data.idempotencia 0 (diff vazio, raw=11) | data.test 0 (28/28) | data.test.adv 0 (12/12) | sondas 0 (169, 0 FALHA) | autoteste 0 | infra.format 0 | infra.validate 0 | checkov 1 (CKV_GCP_62) | greps CA-7c/16d/17/21 sem ocorrências | CA-16a/b/c e CA-20c exit 2 com banco intacto | gitleaks/sqlfluff/plan: NÃO VERIFICADO.
CA-1..CA-23: todos atendidos (CA-3: ver ADV-003; CA-7: ver REV-002; CA-22: ver RT-10).

## Decisões aplicando a política
- SEC-004: dataset restrito `vendas_interno` para raw_/stg_, aditivo (RT-11). O líder atualiza o Contrato.
- SEC-006: só aviso em stderr para salt com menos de 32 bytes, sem falhar, porque o salt de dev foi definido pelo usuário (RT-9).
- SEC-002: google_project_iam_audit_config para storage DATA_READ/WRITE + checkov:skip justificado (RT-10).
- PR-13: fail-fast (RT-1). PR-8..PR-12 aceitas.

## Achados
| ID | Sev | Categoria | Arquivo:linha | Problema | Dono |
|----|-----|-----------|---------------|----------|------|
| REV-001 | ALTA | regra-violada | run_pipeline.py:182-194,253; stg:34 | Status fora do domínio não aborta; a venda some sem aviso | eng-dados (+ testador) |
| REV-002 | MÉDIA | dinheiro-float | stg:41-42; run_pipeline.py:89,263-268 | Overflow de INTEGER vira REAL e é publicado com exit 0 | eng-dados |
| REV-004 | BAIXA | teste-fraco | sondas.py:828-829 | Linhas GUARDA mostram "foi alterado!" mesmo em OK | testador |
| REV-005 | MÉDIA | doc-desatualizada | regras.md (BR-012 "(o maior)"; PR-13) | Texto das regras diverge das decisões do líder | líder → regras-negocio |
| REV-006 | INFO | doc-desatualizada | run_pipeline.py:222-224 | Mensagem da barreira da stg fala em "conteúdo diferente" | eng-dados (opcional, RT-4) |
Viram ticket: ADV-001/002/003, ORQ-001/002/003/004/005, BR-AUD-01, SEC-002/003/004/005/006.
Ficam como AÇÃO HUMANA: SEC-001, ORQ-006, ORQ-007, IMP-002, plan/apply, GRANTs, BR-007, BR-011.

## Tickets
- RT-1 → eng-dados: barreira de domínio de status no raw logo depois da carga, com a normalização SQL UPPER(TRIM). Qualquer valor fora de {PAGO,CANCELADO,ESTORNADO,PENDENTE} ou NULL → exit 3 com pedido_id, sem ecoar status nem CPF, nada publicado. Criar tests/assert_status_dominio.sql (retorna pedido_id) e atualizar a docstring | pronto quando: QUITADO, `PAGO<TAB>`, PAG0 e '' → exit 3 sem banco; ` Pago ` → exit 0; o assert pega a injeção; gates verdes | verificar com: loop com PIPELINE_CSV/PIPELINE_DB em mktemp (ver relatório do revisor).
- RT-2 → eng-dados: barreira de tipo antes da publicação: stg valor_centavos NULL ou typeof<>'integer', fct/dim typeof(valor_total_centavos)<>'integer' → exit 3/5, nada publicado | pronto quando: `99999999999999999999.00` → exit≠0 sem banco; dev segue exit 0.
- RT-3 → eng-dados: (a) tests/assert_fct_grao_dia_com_venda.sql (qtd<=0, valor<0 ou dia sem PAGO na stg); (b) tests/assert_stg_cpf_so_digitos.sql (GLOB '*[^0-9]*'); (c) tabela ctl_carga_raw(linhas_csv INTEGER NOT NULL), 1 linha determinística, + tests/assert_raw_fiel_a_carga.sql | pronto quando: as 3 mutações do 04-adversarial §3a reprovam a suíte eng.
- RT-4 → eng-dados: OSError/IsADirectoryError/PermissionError em ler_csv e KeyError do config → exit 2. OSError em mkstemp/replace → exit 5 ("nada foi publicado" só se o replace não ocorreu). Falha do resumo depois da publicação → exit 0 com aviso, ou código documentado. Opcional: REV-006 | pronto quando: PIPELINE_CSV=<diretório> → exit 2 sem traceback.
- RT-5 → eng-dados: README com BR-012 estrita, tabela de códigos 2/3/4/5 com a ação de cada um, runbook de reprocesso, procedimento para banco corrompido ou temporário órfão, modo 0600 intencional, fail-fast de status e salt de prod com 32 bytes ou mais do secret manager | verificar com: `grep -nE "maior|exit|código|0600|32 bytes|domínio" README.md`.
- RT-6 → eng-dados: lock exclusivo fcntl.flock em `<destino>.lock` (exit 2 se ocupado); com o lock na mão, remover `.<basename>.tmp-*` órfãos | pronto quando: órfão plantado é removido; execução concorrente sai com exit≠0 sem corromper o banco.
- RT-7 → eng-dados: .gitignore versionado (*.db, .*.db.tmp-*, *.db-journal, *.db-wal, *.db-shm, *.lock, __pycache__/, .env*, infra/.terraform/, *.tfstate*, crash.log); não ignorar infra/.terraform.lock.hcl | verificar com: git check-ignore --no-index.
- RT-8 → eng-dados: máscara de CPF em run_tests.py pega 11 dígitos com separadores opcionais [.\- ], sem mascarar o hex de 64 | verificar com: python3 -c com r.mascarar sobre as 4 formas + hex.
- RT-9 → eng-dados: aviso em stderr "SALT_CLIENTE_ID com menos de 32 bytes: aceitável só em dev" (sem valor nem tamanho), sem falhar | pronto quando: aviso com salt-de-dev e exit 0; sem aviso com 32 bytes ou mais; sondas 0 FALHA.
- RT-10 → eng-infra: google_project_iam_audit_config "storage" (DATA_READ, DATA_WRITE) com comentário de autoritativo; `#checkov:skip=CKV_GCP_62:...` no bucket raw | pronto quando: fmt/validate exit 0; checkov exit 0, Failed 0, Skipped 1.
- RT-11 → eng-infra: google_bigquery_dataset "vendas_interno" (labels, delete_contents_on_destroy=false, CMEK opcional) + roles/bigquery.dataEditor da SA nele; comentários sobre o uso de cada dataset; leitores = AÇÃO HUMANA | pronto quando: fmt/validate 0; checkov sem falha nova; nomes preservados.
- RT-12 → testador-adversarial: (a) sonda P12 de PR-13: QUITADO, `PAGO\t`, `PAGO `, '' e PAG0 → exit≠0 com pedido_id, nada publicado, banco intacto; controle ` Pago ` → exit 0. (b) adv_status_dominio.sql. (c) P06 com `99999999999999999999.00` → exit≠0. (d) mensagens GUARDA. README atualizado | pronto quando: autoteste exit 0; 0 FALHA contra a versão corrigida; P12/P06 falham contra 15cecc7.

## Ações do líder
Atualizar o Contrato (vendas_interno, ctl_carga_raw, barreira de status exit 3); REV-005 → regras-negocio; commitar as mudanças do testador e do auditor no checkpoint.
