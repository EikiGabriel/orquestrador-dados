# 04 - Segurança, iter 2 (modo G, incremental): diff e3e9585..fc7db92 + worktree

ACHADOS:
| ID | Sev | Categoria | Arquivo:linha | Problema | Correção | Dono |
|---|---|---|---|---|---|---|
| SEC-07 | ALTA | dado-pessoal-no-historico / segredo-no-historico | commit e3e9585: dev.db, .squad/runs/.../01-impacto.md, .squad/quality/events.jsonl:21 | O HEAD (fc7db92) está limpo, mas o commit anterior da branch ainda guarda o dev.db (raw/stg com CPF), a senha completa do warehouse em 01-impacto.md e um trecho de 6 caracteres dela em events.jsonl:21. Um merge normal da branch leva tudo isso para master. A branch é só local (`git remote -v` vazio), então dá para limpar sem reescrever histórico publicado. | Humano: fazer squash da branch antes do merge (`git merge --squash` ou `git reset --soft 6931642` seguido de um único commit), apagar a ref antiga e rodar `git reflog expire --expire=now --all && git gc --prune=now`. Verificação: `git rev-list --all \| xargs -n1 git ls-tree -r --name-only \| grep -c '^dev.db$'` dá 0, e a varredura em python -I (abaixo) dá 0 em todos os commits. | humano/líder |
| SEC-08 | ALTA | segredo-hardcoded (pré-existente) | master 6931642 e cffc1d1: pipeline/config.ini [warehouse] senha | A senha completa de svc_pipeline está no config.ini de master desde o commit inicial. O squash não resolve isso. A credencial continua válida até ser rotacionada. Não consegui verificar se master já foi publicado em algum remoto. | Humano: rotacionar a senha de svc_pipeline agora, com novo valor só no secret manager. Se master já foi publicado ou clonado, a rotação basta e a purga (`git filter-repo --path pipeline/config.ini --invert-paths` ou BFG) é opcional e coordenada. Se não foi, fazer a purga antes de publicar. | humano |
| SEC-09 | ALTA | segredo-em-log (reincidência de REV-01) | .squad/quality/events.jsonl:145-146 (worktree, não commitado) | Dois comandos `git grep -F` do líder, às 16:39:11 e 16:39:13 (depois do commit fc7db92), ficaram registrados pelo hook PostToolUse com 8 dos 15 caracteres da senha. Isso entra no próximo checkpoint. | Líder: redigir as linhas 145-146 para [REDACTED] antes do próximo commit e repetir a varredura. Daqui em diante, buscar o segredo só por script python -I que lê `git show cffc1d1:pipeline/config.ini`, sem nunca passar literal ou trecho na linha de comando. | líder |

SEC- anteriores:
- SEC-01 (RT-1): RESOLVIDO no HEAD. O .gitignore tem `*.db`, `.env`, `*.tfstate*` e `.terraform/`. O loop check-ignore e o `git ls-files | grep dev.db` não imprimem nada, e o dev.db sai do tree em fc7db92 (o arquivo local continua). O resíduo no histórico ficou no SEC-07.
- SEC-02: a parte dos agentes está RESOLVIDA (01-impacto.md com [REDACTED] em fc7db92, sem nenhuma ocorrência no tree). A rotação segue pendente no SEC-08.
- REV-01 (RT-3): RESOLVIDO em fc7db92 (events.jsonl sem a senha e sem trechos de 6 ou mais caracteres no tree do commit). Reincidiu no worktree: ver SEC-09.
- SEC-03, 04, 05 e 06: continuam ABERTOS no backlog (RT-4/5/6/9). A infra não mudou nesta iteração e o checkov ainda aponta CKV_GCP_62.

Verificados sem achado no delta: scripts/run_checks.py roda tudo em mkdtemp, remove a cópia com rmtree (não sobrou nenhum /tmp/run_checks_*) e usa `-I` no subprocess. As f-strings SQL (linhas 51, 55 e 84) só recebem constantes do código ou nomes vindos de sqlite_master da cópia temporária, sem entrada externa. O salt vem do env e não aparece literal no código (CA-43). Os tests/adversarial são só SELECT. Os alertas do detect-secrets são hashes hex (golden HMAC e SHAs no estado.json), ou seja, falsos positivos.

| gate | comando | exit | resultado |
|---|---|---|---|
| RT-1 | loop check-ignore em 4 caminhos; git ls-files \| grep dev.db | 0 | nada impresso |
| manual segredo | python -I: valor de cffc1d1:pipeline/config.ini comparado (inteiro e trechos de 6+) com cada commit e com o worktree, sem imprimir | 0 | cffc1d1/6931642: config.ini; e3e9585: 01-impacto.md e events.jsonl:21; fc7db92: 0; worktree: events.jsonl:145-146 (trecho de 8) |
| sec.iac | checkov -d infra --quiet --compact | 0* | só CKV_GCP_62 (SEC-04, fora do delta); o proxy bloqueou o prismacloud, sem efeito no resultado |
| sec.secrets | gitleaks detect --no-git ... | - | NÃO VERIFICADO (ausente); fiz a análise manual acima e rodei detect-secrets, que não achou segredo real |

NÃO VERIFICADO: gitleaks (ausente); terraform plan (exige credencial); se os CPFs do dev.db/CSV são reais (se forem, o SEC-07 sobe para CRÍTICA caso a branch seja publicada sem squash); se master tem remoto ou clones fora desta máquina.

Ações humanas, em ordem: (1) rotacionar a senha de svc_pipeline; (2) redigir events.jsonl:145-146 antes do próximo commit (líder); (3) fazer o merge da branch só com squash e depois rodar reflog expire + gc; (4) decidir a purga de pipeline/config.ini em master.

<!-- squad:resumo
status: CONCLUIDO
achados: C=0 A=3 M=0 B=0
categorias: dado-pessoal-no-historico, segredo-no-historico, segredo-hardcoded, segredo-em-log
cmds: ok=10 falha=0 nv=3
-->
