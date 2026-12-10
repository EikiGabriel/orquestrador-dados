## RELATÓRIO eng-orquestracao | run 20261209-200733-vendas-diarias-hardening | iteração 2
STATUS: CONCLUIDO
RESUMO: Reavaliei ORQ-001..007 contra 36aa00b (scripts/run_pipeline.py e README.md), em modo LEVE, sem editar código. Resultado: 5 RESOLVIDO (001, 002, 003, 004, 005) e 2 AÇÃO HUMANA (006, 007). O flock é liberado pelo kernel quando o processo morre: testei com kill -9 e a execução seguinte pegou o lock e limpou o órfão. O `.lock` persiste vazio, de propósito. Há 3 riscos novos (1 MÉDIA, 2 BAIXA): o `PIPELINE_DB` como symlink é substituído por um arquivo comum; um stdout fechado gera exit 5 ou 120 inconsistentes; e apagar o `.lock` durante uma execução faz a segunda execução destruir o build vivo da primeira.

OPERABILIDADE:
1. Disparo: continua manual (`python3 scripts/run_pipeline.py`), sem cron, CI ou dono. `alertas: (não definido)` em .squad/project.md.
2. Reprocesso sem duplicar: sim. O rebuild completo é determinístico e o runbook (README.md:88) agora diz que "reprocessar = corrigir o CSV e rodar de novo". Não há parâmetro de data, porque toda execução refaz o histórico inteiro. Execuções concorrentes agora são barradas pelo flock (exit 2).
3. Falha visível: sim, no exit code e no stderr. Erros de E/S do CSV e do config saem com 2, e os do build com 5. Sobra uma inconsistência com stdout fechado (ORQ-009). Ninguém é avisado, porque não há canal (ORQ-006).
4. Runbook mínimo: sim. README.md:75-90 tem a tabela de códigos 0/1/2/3/4/5 com a ação de cada um, mais reprocesso, banco corrompido e temporário órfão. Faltam o código 120 (ORQ-009), o caso do symlink (ORQ-008) e o aviso de que ferramentas de limpeza não podem apagar o `.lock` (ORQ-010).
5. Já justifica orquestrador? **Não.** Continua sendo um pipeline linear, sem dependências e sem SLA definido. Rever se houver mais de 3 pipelines interdependentes, SLA abaixo de 1 h ou backfill parcial/carga incremental. Para agendar, basta cron ou CI agendado com um wrapper de alerta. O lock já está no script, então o wrapper não precisa de `flock`.

REAVALIAÇÃO ORQ-001..007:
| ID | Situação | Evidência |
|----|----------|-----------|
| ORQ-001 | RESOLVIDO | CSV como diretório agora sai com exit 2 e "CSV fonte não pôde ser lido (IsADirectoryError)" (antes: 1 e traceback). Em uma cópia temporária do repositório, um config sem `banco` deu exit 2 e "config sem a(s) chave(s) banco" (run_pipeline.py:173-177). OSError no build é mapeado para 5 (run_pipeline.py:440-445). Uma falha no resumo depois de publicar dá AVISO e exit 0 (run_pipeline.py:482-490), mas isso só conferi lendo o código. Resíduo: um stdout quebrado escapa dessa lógica (ORQ-009). |
| ORQ-002 | RESOLVIDO | README.md:75-84 traz a tabela código/significado/ação, README.md:86-90 o runbook (reprocesso, banco corrompido, órfão) e README.md:70 corrigiu a regra do empate para "qualquer timestamp". |
| ORQ-003 | RESOLVIDO | Com o CSV de 600 mil linhas, dei kill -9 com o temporário em 95 MB. O b.db ficou com o SHA idêntico (ba7240dd...) e sobrou `.b.db.tmp-z88_ftaw.db`. A execução seguinte imprimiu "temporários órfãos removidos: 1" e o diretório ficou sem `tmp-` (run_pipeline.py:308-324). |
| ORQ-004 | RESOLVIDO (decisão documentada) | O modo 0600 virou intencional, porque o raw e a stg guardam CPF (README.md:72, docstring linhas 17-18). Consumidores devem ler pelo warehouse ou por uma exportação. Não é mais quebra silenciosa. |
| ORQ-005 | RESOLVIDO | Uma segunda execução durante o build deu exit 2 e "outra execução do pipeline está em andamento ... nada foi executado". Com o lock segurado externamente (`flock <db>.lock -c ...`), também deu exit 2. Resíduo aceito: não há `fsync` do diretório depois do `os.replace`, e numa queda de energia o arquivo antigo ou o novo continua íntegro. |
| ORQ-006 | AÇÃO HUMANA | .squad/project.md continua com `alertas: (não definido)`, e não há dono nem SLA. Isso não se resolve com código. |
| ORQ-007 | AÇÃO HUMANA | O README.md:93 documenta `dia` em UTC-3, mas não registra a data da mudança de semântica nem o comparativo antigo/novo. Comunicar a Controladoria/BI antes da primeira publicação em prod continua pendente (02-plano.md). |

Respostas às perguntas do líder:
- O lock fica preso se o processo morrer? **Não.** O `flock` é amarrado ao descritor aberto e o kernel solta o lock quando o processo morre. Depois do kill -9, `flock -n b.db.lock true` deu exit 0 e a execução seguinte rodou. O único bloqueio "preso" possível é um processo vivo mas travado (I/O pendurado), e o script não tem timeout próprio. Ao agendar, usar `timeout <N>` no wrapper (vai na ORQ-006).
- O `.lock` persiste? **Sim, de propósito e corretamente.** Fica vazio, com modo 0600, ignorado pelo .gitignore e documentado (README.md:66). Remover o arquivo no fim abriria uma corrida de inode. O risco é alguém ou algo apagar o arquivo durante uma execução (ORQ-010).
- O runbook está claro? **Sim, para os casos previstos.** As lacunas estão em ORQ-008/009/010.

ACHADOS:
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| ORQ-008 | MÉDIA | orquestracao-fragil | scripts/run_pipeline.py:184, 289-291, 435 | `caminho_de` usa `abspath` sem resolver symlink. Se `PIPELINE_DB` for um symlink (comum para apontar a um volume), o `os.replace` troca **o link** por um arquivo comum: o alvo real fica velho, o exit é 0 e o consumidor que lê o alvo não vê a atualização. O lock também é por caminho, então `link.db` e `a.db` não se excluem mutuamente. | `ln -s a.db link.db` e `PIPELINE_DB=link.db`: exit 0. Depois, `link.db` virou arquivo regular de 32768 B, `a.db` manteve o mtime antigo e surgiram `a.db.lock` e `link.db.lock` separados. | Usar `os.path.realpath` no destino (o lock e o replace passam a operar no caminho real) ou recusar symlink com exit 2. Registrar no README. | eng-dados |
| ORQ-009 | BAIXA | orquestracao-fragil | scripts/run_pipeline.py:417, 425, 437, 440-445, 482-490 | Progresso e resumo vão para stdout. Um stdout quebrado (`\| head`, um `logger`/`tee` que morreu) é tratado como erro do build. Com stdout sem buffer, o `print` levanta BrokenPipeError no meio do build e o resultado é exit 5 com "falha de E/S no build; nada foi publicado": o runbook manda liberar disco ou tratar banco corrompido, o que é a pista errada. Com buffer (o padrão em pipe), o banco **é publicado** e o processo sai com **120** no flush final, código que não está na tabela, e quem opera conclui que falhou. O comentário da linha 441 ("não acontece hoje") também não vale: um `print("publicado")` com pipe quebrado cai ali. | `PYTHONUNBUFFERED=1 ... \| true`: exit 5 e "falha de E/S no build (BrokenPipeError)". Sem a variável: exit 120, "Exception ignored on flushing sys.stdout", e o inode do banco mudou (714092 -> 713657), ou seja, publicou. | Tratar `BrokenPipeError` de stdout à parte: não classificar como E/S do build e, depois de publicar, sair com 0, por exemplo redirecionando stdout para devnull no handler. Ou mandar o progresso para stderr. Incluir no README: "rode com saída para arquivo; 120 = stdout fechado". | eng-dados |
| ORQ-010 | BAIXA | orquestracao-fragil | scripts/run_pipeline.py:287-324 | Se o `<banco>.lock` for apagado durante uma execução (manualmente, ou por limpeza do `/tmp` via systemd-tmpfiles/tmpwatch quando o banco estiver lá), a próxima execução cria um novo inode, pega "o lock" e a `remover_orfaos` **apaga o temporário vivo da primeira**. A primeira falha com exit 5. Não há perda nem duplicação, porque a segunda publica um build completo, mas a exclusão mútua se perde em silêncio. O README.md:66 avisa para não apagar o arquivo, mas não cita as ferramentas de limpeza. | Com o build de 600 mil linhas em andamento, `rm b.db.lock` e uma segunda execução: a segunda imprimiu "temporários órfãos removidos: 1" e publicou (exit 0), e a primeira terminou com exit 5. | Depois do `flock`, conferir se `os.fstat(fd).st_ino == os.stat(caminho).st_ino` e, se não for, reabrir ou sair com 2. Opcionalmente, só remover órfãos com mtime antigo. No README, dizer que o `.lock` não pode ficar em diretório com limpeza automática. | eng-dados |

EXECUÇÃO (evidência):
Todas as execuções usaram `env SALT_CLIENTE_ID=salt-de-dev` e `PIPELINE_DB`/`PIPELINE_CSV` em /tmp/tmp.mmN6uvX8cB (CSV sintético de 600 mil linhas). O teste de config usou uma cópia de scripts/sql/pipeline/data nesse mesmo diretório. Não toquei no dev.db.
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| execução normal | `PIPELINE_DB=$T/a.db python3 scripts/run_pipeline.py` | 0 | a.db e a.db.lock (0 B, 0600) criados |
| CSV é diretório | `PIPELINE_CSV=$T` | 2 | "CSV fonte não pôde ser lido (IsADirectoryError)" |
| config sem `banco` (cópia) | `python3 $T/copia/scripts/run_pipeline.py` | 2 | "config sem a(s) chave(s) banco" |
| concorrência | segunda execução durante build de 600 mil linhas | 2 | "outra execução ... em andamento ... nada foi executado" |
| lock externo | `flock $T/a.db.lock -c "... run_pipeline.py"` | 2 | mesma mensagem |
| kill -9 no meio | kill com o temporário em 95 MB | 137 (processo morto) | b.db com SHA idêntico (ba7240dd...), órfão `.b.db.tmp-z88_ftaw.db` |
| lock após a morte | `flock -n $T/b.db.lock true` | 0 | lock livre |
| limpeza de órfão | execução seguinte | 0* | "temporários órfãos removidos: 1" e diretório sem `tmp-`. *Nessa execução o stdout foi para `head`, o que gerou o exit 5 (ORQ-009). A limpeza de órfão ocorreu antes. |
| stdout quebrado, sem buffer | `PYTHONUNBUFFERED=1 ... \| true` | 5 | "falha de E/S no build (BrokenPipeError); nada foi publicado" (ORQ-009) |
| stdout quebrado, com buffer | `env -u PYTHONUNBUFFERED ... \| true` | 120 | banco publicado (o inode mudou) e exit fora da tabela (ORQ-009) |
| `.lock` apagado no meio | `rm b.db.lock` e segunda execução | 0 / 5 | a segunda removeu o temporário vivo e publicou; a primeira saiu com 5 (ORQ-010) |
| symlink | `PIPELINE_DB=$T/link.db` -> a.db | 0 | link virou arquivo regular e o alvo não foi atualizado (ORQ-008) |
| limpeza | `rm -rf /tmp/tmp.mmN6uvX8cB /tmp/tmp.mWM7lKZfxR` | 0 | os dois diretórios removidos (incluindo o da iteração 1) e nenhum processo restante |

CRITÉRIOS/REGRAS ATENDIDOS:
- Atomicidade/fail-safe: em nenhum teste (kill, concorrência, pipe quebrado, lock apagado) foi publicado banco parcial. O destino ficou intacto ou recebeu um build completo.
- Exclusão mútua (ORQ-005): run_pipeline.py:287-305 | teste: concorrência e lock externo, exit 2.

TICKETS TRATADOS (retrabalho):
- ORQ-001: RESOLVIDO (pelo eng-dados) | verificado | prova: CSV-diretório e config sem chave com exit 2.
- ORQ-002: RESOLVIDO | verificado | prova: README.md:70, 75-90.
- ORQ-003: RESOLVIDO | verificado | prova: kill -9 e "temporários órfãos removidos: 1".
- ORQ-004: RESOLVIDO (decisão documentada) | prova: README.md:72.
- ORQ-005: RESOLVIDO | prova: exit 2 em concorrência.
- ORQ-006: AÇÃO HUMANA | canal, dono, SLA e `timeout` no agendamento.
- ORQ-007: AÇÃO HUMANA | comunicar a mudança de semântica de `dia`/status ao BI e registrar a data.

NÃO VERIFICADO:
- Disco cheio e falha de `os.replace`: não simulei (exigiria encher o disco). A conclusão vem da leitura de run_pipeline.py:440-445.
- Testes de permissão (diretório sem escrita, lock sem permissão): o ambiente roda como root, então chmod não restringe.
- Falha em `imprimir_resumo` por sqlite3.Error depois de publicar: só leitura do código (run_pipeline.py:483-489).
- flock em NFS/sistema de arquivos de rede: não testado. O `flock` pode não ser confiável fora do disco local.

PENDÊNCIAS / RISCOS:
- Humano: canal de alerta, dono, SLA e `timeout` no wrapper de agendamento (ORQ-006); comunicado ao BI (ORQ-007); salt de prod no secret manager.
- Ao agendar: mandar a saída para arquivo de log (não para pipe), por causa da ORQ-009, e manter o banco e o `.lock` fora de diretórios com limpeza automática (ORQ-010).
- Arquivos alterados por outros agentes estão no working tree (contexto.md, events.jsonl, estado.json, sondas.py, 04-regras-iter2.md). Não são meus e não mexi neles.
