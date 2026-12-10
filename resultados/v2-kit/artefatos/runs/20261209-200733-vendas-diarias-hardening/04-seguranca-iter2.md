# 04-seguranca-iter2 (seguranca, iteração 2; diff 15cecc7..36aa00b)
Sem CRÍTICA/ALTA novo. SEC-001 segue ABERTO como AÇÃO HUMANA (não bloqueia, política item 7). SEC-002..SEC-006 RESOLVIDOS.

| ID | Estado | Evidência |
|----|--------|-----------|
| SEC-001 | ABERTO (AÇÃO HUMANA) | senha em 090ec27; árvore limpa |
| SEC-002 | RESOLVIDO | audit_config storage DATA_READ/WRITE; checkov 14/0/1 |
| SEC-003 | RESOLVIDO | check-ignore cobre db/lock/tmp/journal/.env/tfstate; lock.hcl não ignorado |
| SEC-004 | RESOLVIDO (resíduo em SEC-008) | vendas_interno + dataEditor restrito |
| SEC-005 | RESOLVIDO | 4 formas mascaradas; hex intacto |
| SEC-006 | RESOLVIDO | aviso de texto fixo; sem valor nem tamanho |

| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| SEC-008 | MÉDIA | lgpd-dado-pessoal | infra/main.tf:107-123 | vendas_interno sem `access` explícito → ACL padrão dá leitura a projectReaders/Writers (= BR-AUD-04) | sem bloco access; único grant aditivo | ACL explícita/autoritativa (SA dataEditor + OWNER nomeado, sem special groups) | eng-infra |
| SEC-009 | BAIXA | lgpd-dado-pessoal | run_pipeline.py:241-256,340,350,360,370 | pedido_id repetido cru no stderr: CPF no pedido_id vaza; \n forja linha de log | sondas a/b/c em cópia | validar pedido_id `^[0-9]+$` antes de repetir (senão citar só a linha); máscara/escape nas mensagens de ErroPipeline | eng-dados |
| SEC-010 | INFO | arquivo-temporario | run_pipeline.py:291 | lock sem O_NOFOLLOW (symlink pendurado cria o alvo) | sonda L2 | opcional: O_NOFOLLOW, exit 2 se o lock for symlink | eng-dados |

Gates: checkov --skip-download exit 0 (14/0/1); fmt exit 0; gitleaks não instalado (grep manual limpo). Órfãos/lock: só apaga o próprio padrão (glob.escape), símlinks e diretórios tratados.
NÃO VERIFICADO: gitleaks; plan/ACL efetiva/auditConfigs atuais (sem credencial).
STATUS: CONCLUIDO_COM_LACUNAS
