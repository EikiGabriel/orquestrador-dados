# 04-seguranca-iter3 (seguranca, iteração 3; diff 36aa00b..7e40b8f)
Nenhum achado novo. Nenhum CRÍTICA/ALTA aberto. SEC-001 = AÇÃO HUMANA (não bloqueia).

| ID | Estado | Evidência |
|----|--------|-----------|
| SEC-001 | ABERTO (AÇÃO HUMANA) | senha só no histórico (090ec27); árvore limpa |
| SEC-008 | RESOLVIDO | ACL autoritativa main.tf:123-141 (OWNER projectOwners, WRITER SA, READER leitores_interno []); a validação da variável recusa allUsers, group:, domain:, serviceAccount: |
| SEC-009 | RESOLVIDO | rotulo_id (mascara → escapa → corta em 40) em todas as interpolações; mascarar no print final; sonda: ***CPF***, \n escapado, exit 3 |
| SEC-010 | RESOLVIDO | O_NOFOLLOW; lock como symlink → exit 2 sem criar o alvo |
Riscos avaliados sem achado: realpath (link para não-SQLite → exit 5 intacto); limites da máscara (TAB, colado a letra, fullwidth: casos forçados, cortados em 40); caminhos nas mensagens vêm do operador.

Gates: checkov exit 0 (14/0/1); fmt/validate 0 (cópia); sondas em cópia temporária (apagada). gitleaks não instalado.
NÃO VERIFICADO: gitleaks; plan/ACL efetiva/IAM do projeto (bindings no projeto valem para o dataset → gcloud projects get-iam-policy).
STATUS: CONCLUIDO_COM_LACUNAS
