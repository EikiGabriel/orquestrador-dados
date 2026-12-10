## RELATÓRIO eng-orquestracao | run 20261209-200733-vendas-diarias-hardening | iteração 3
STATUS: CONCLUIDO
RESUMO: Reavaliei ORQ-008/009/010 contra 7e40b8f em modo LEVE, sem editar código. ORQ-008 está RESOLVIDO: com o realpath, o alvo do symlink é atualizado, o link continua link e o lock é único. O O_NOFOLLOW recusa `.lock` symlink com exit 2. ORQ-009 e ORQ-010 só foram DOCUMENTADOS (README.md:67-68, 87). O código não mudou nesses pontos e os dois comportamentos se reproduzem iguais ou seguem no código. Ficam ABERTOS como BAIXA residual e aceitáveis, porque não há perda nem duplicação. ORQ-006 e ORQ-007 continuam como ação humana.

OPERABILIDADE:
1. Disparo: manual (`python3 scripts/run_pipeline.py`), sem agendador nem dono, e `alertas: (não definido)`.
2. Reprocesso sem duplicar: sim. É um rebuild completo determinístico e o flock impede execuções concorrentes. Agora vale também via symlink (o lock fica no alvo).
3. Falha visível: sim, pelo exit code e pelo stderr. Ninguém é avisado (ORQ-006). Com stdout em pipe quebrado, o código fica ambíguo (ORQ-009, documentado).
4. Runbook: sim. A tabela 0..5 ganhou o 120 e há regras operacionais explícitas: saída para arquivo e banco/lock fora de diretório com limpeza automática.
5. Já justifica orquestrador? **Não.** É um pipeline linear, sem SLA nem dependências. Rever com mais de 3 pipelines interdependentes, SLA abaixo de 1 h ou carga incremental/backfill parcial.

REAVALIAÇÃO:
| ID | Situação | Evidência |
|----|----------|-----------|
| ORQ-008 | RESOLVIDO | run_pipeline.py:232-235 (`destino_real` = realpath) e :529. Com `link.db -> a.db`, deu exit 0: o link continua symlink, o inode/mtime de a.db mudou (714114 -> 714193) e não surgiu `link.db.lock`. Com `flock a.db.lock` segurado e execução via link, deu exit 2 "outra execução ... em andamento", então há exclusão mútua entre link e alvo. Com `.lock` symlink pendurado, deu exit 2 "o lock é um symlink, recusado" e o alvo não foi criado (:342-348). README.md:59. |
| ORQ-009 | SÓ DOCUMENTADO (ABERTO, BAIXA) | O código não mudou (grep sem `BrokenPipe`/`devnull`). Com `PYTHONUNBUFFERED=1 \| true`, ainda dá **exit 5** e "falha de E/S no build (BrokenPipeError)". Sem buffer, dá **exit 120** e o banco publica (inode 714193 -> 714124). O README.md:68 manda rodar com a saída para arquivo e explica 5 e 120, e o README.md:87 põe o 120 na tabela. Resíduo: a linha 85 da tabela (código 5) ainda manda "liberar disco/banco corrompido" sem citar BrokenPipeError. |
| ORQ-010 | SÓ DOCUMENTADO (ABERTO, BAIXA) | Não há checagem de inode depois do flock (grep sem `fstat`/`st_ino` em `adquirir_lock`), e `remover_orfaos` (:364-380) continua removendo qualquer `.tmp-*` sem olhar mtime. Não refiz a corrida de 600 mil linhas porque o código desse trecho não mudou, e a reprodução da iter2 continua válida. O README.md:67 agora proíbe diretório com limpeza automática e descreve a consequência. |

ACHADOS:
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| ORQ-009 | BAIXA | orquestracao-fragil | scripts/run_pipeline.py (prints de progresso); README.md:85 | Mitigado só por documentação. Um pipe quebrado ainda dá exit 5 ("nada foi publicado") ou 120 (já publicado). | exit 5 / exit 120 reproduzidos nesta iteração | Opcional: tratar BrokenPipeError de stdout à parte ou mandar o progresso para stderr, e citar BrokenPipeError na linha do código 5. Aceitável como está, desde que o agendamento use log em arquivo. | eng-dados |
| ORQ-010 | BAIXA | orquestracao-fragil | scripts/run_pipeline.py:339-380 | Mitigado só por documentação. Um `.lock` apagado durante a execução quebra a exclusão mútua e a segunda execução apaga o temporário vivo da primeira, que sai com 5. Não há perda. | sem `st_ino` no código; reprodução da iter2 | Opcional: comparar `fstat(fd).st_ino` com `stat(caminho).st_ino` depois do flock. Aceitável como está com banco fora de /tmp. | eng-dados |

EXECUÇÃO (evidência): `env SALT_CLIENTE_ID=salt-de-dev`, PIPELINE_DB em /tmp/tmp.GxqYzpCLHt (CSV padrão de dev). Não toquei em dev.db.
| gate | exit | resultado-chave |
|------|------|-----------------|
| normal `a.db` | 0 | criado |
| `PIPELINE_DB=link.db` (-> a.db) | 0 | link preservado, alvo atualizado, um único `a.db.lock` |
| lock do alvo segurado, execução via link | 2 | "outra execução ... em andamento" |
| `b.db.lock` symlink pendurado | 2 | "lock é um symlink, recusado"; alvo não criado |
| `PIPELINE_DB` link pendurado | 0 | cria o alvo `novo.db` e o lock ao lado dele (comportamento coerente) |
| stdout quebrado, sem buffer | 5 | BrokenPipeError tratado como E/S do build |
| stdout quebrado, com buffer | 120 | publicado (o inode mudou) |
| limpeza | 0 | `rm -rf /tmp/tmp.GxqYzpCLHt`; diretório inexistente e nenhum processo `run_pipeline.py` |

TICKETS TRATADOS (retrabalho):
- ORQ-008: RESOLVIDO | prova: testes de symlink, lock compartilhado e `.lock` symlink acima.
- ORQ-009: documentado; continua ABERTO como BAIXA residual aceitável.
- ORQ-010: documentado; continua ABERTO como BAIXA residual aceitável.
- ORQ-006 / ORQ-007: AÇÃO HUMANA, sem mudança.

NÃO VERIFICADO:
- Não refiz a corrida do `.lock` apagado com o CSV grande (ORQ-010). A conclusão vem da leitura do código, que não mudou.
- Symlink apontando para outro sistema de arquivos e flock em NFS.

PENDÊNCIAS / RISCOS:
- Humano: canal de alerta, dono, SLA e `timeout` no wrapper (ORQ-006); comunicado ao BI (ORQ-007).
- Ao agendar: saída para arquivo de log e banco/`.lock` fora de /tmp.
