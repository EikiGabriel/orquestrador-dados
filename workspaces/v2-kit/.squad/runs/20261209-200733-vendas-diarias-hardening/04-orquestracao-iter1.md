## RELATÓRIO eng-orquestracao | run 20261209-200733-vendas-diarias-hardening | iteração 1
STATUS: CONCLUIDO
RESUMO: Revisão LEVE de operabilidade de scripts/run_pipeline.py e README.md (15cecc7 contra f6299e8). O pipeline é idempotente (rebuild completo, dump igual em duas execuções) e a publicação é atômica: o banco ficou intacto após SIGKILL no meio e após falhas de ambiente, dados, empate e SQLite. Há 7 achados ORQ- (2 MÉDIA, 5 BAIXA). Os principais: erros de E/S escapam do mapeamento e saem com exit 1 e traceback; códigos de saída e runbook não estão no README; o temporário órfão de uma execução morta não é limpo; a mudança de `dia` para UTC-3 altera o histórico sem aviso ao consumidor. Não editei código.

OPERABILIDADE:
1. Disparo: manual, `python3 scripts/run_pipeline.py` executado por quem opera. Não há cron, CI nem dono definido. `alertas: (não definido)` em .squad/project.md.
2. Reprocesso sem duplicar: sim, por construção. Cada execução recarrega `raw_pedidos` por substituição e recria stg e marts a partir do CSV inteiro. Duas execuções seguidas geraram o mesmo dump SHA-256 (f9a458ae...). Não existe parâmetro de data para reprocesso parcial: `DATA_INICIO` só filtra o resumo impresso. Para "reprocessar uma data", basta rodar de novo com o CSV corrigido. O efeito é um backfill do histórico inteiro.
3. Falha visível: parcialmente. As falhas previstas saem com código ≠ 0 (2/3/4/5) e `ERRO:` em stderr, sem CPF nem salt. Erros de E/S não previstos saem com exit 1 e traceback Python (ORQ-001). Hoje ninguém é avisado de nada, porque não há agendamento nem canal.
4. Runbook mínimo: parcial. O README cobre variáveis, comportamento atômico e idempotência. Faltam a tabela de códigos de saída com a ação para cada um, o procedimento de reprocesso e o que fazer quando o banco está corrompido ou sobra temporário (ORQ-002).
5. Já justifica orquestrador? **Não.** O pipeline é um só, linear (CSV -> raw -> stg -> marts), roda em cerca de 23 s com 600 mil linhas, não tem dependência com outros pipelines e não tem SLA definido (contexto.md: "não informado"). Os critérios para rever essa decisão são: mais de 3 pipelines com dependência entre si, SLA de frescor abaixo de 1 h, backfills parciais frequentes ou carga incremental. Quando o pipeline for agendado, cron ou CI agendado mais um wrapper de alerta (ORQ-006) bastam.

ACHADOS:
| ID | Sev | Categoria | Arquivo:linha | Problema | Evidência | Correção esperada | Dono |
|----|-----|-----------|---------------|----------|-----------|-------------------|------|
| ORQ-001 | MÉDIA | orquestracao-fragil | scripts/run_pipeline.py:164-198, 234, 274, 304-309 | Só `ErroPipeline` e `sqlite3.Error` são mapeados. Erros de E/S (`IsADirectoryError`/`PermissionError` ao ler o CSV, `OSError` em `mkstemp`/`os.replace`/disco cheio, `KeyError` de chave ausente no config.ini) saem com exit 1 e traceback, fora da convenção 2/3/5. Além disso, `imprimir_resumo` roda depois do `os.replace`: se falhar, o exit fica ≠ 0 mesmo com o banco já publicado, e quem opera conclui que a execução falhou. | `PIPELINE_CSV=<diretório>`: `IsADirectoryError: [Errno 21] Is a directory`, exit=1 | Capturar `OSError` no `ler_csv` (EXIT_AMBIENTE) e no build/publicação (EXIT_BUILD, mensagem "nada foi publicado" só se o replace não ocorreu). Tratar `KeyError` do config como EXIT_AMBIENTE. Imprimir "publicado" como último marco e não deixar uma falha no resumo mudar o significado do exit (ou documentar). | eng-dados |
| ORQ-002 | MÉDIA | doc-desatualizada | README.md:48-68 | O README não lista os códigos de saída (2 ambiente, 3 dados, 4 empate, 5 SQLite) nem a ação esperada para cada um, e não tem runbook de reprocesso. A linha 68 diz que o pipeline aborta em empate "no maior `atualizado_em_utc`", mas o código aborta em empate em QUALQUER `atualizado_em_utc` (leitura estrita, run_pipeline.py:55-58, 79-83). | `grep -n -i "exit\|código\|reprocess" README.md` encontra só a linha 66, "exit ≠ 0". Docstring do script, linhas 3 e 55. | Adicionar tabela "código: significado: o que fazer". 2: corrigir variável, CSV ou diretório. 3: corrigir a linha do CSV citada pelo `pedido_id` na fonte. 4: escalar o empate ao dono do ERP com os `pedido_id`. 5: verificar banco e disco; se o banco estiver corrompido, restaurar o backup ou apagar e rodar de novo. Mais um parágrafo "reprocessar = rodar de novo com o CSV corrigido; sempre reconstrói tudo". Corrigir a linha 68. | eng-dados |
| ORQ-003 | BAIXA | orquestracao-fragil | scripts/run_pipeline.py:234, 278-282 | Se o processo morre no meio (SIGKILL, OOM, queda da máquina), o `finally` não roda e sobram `.<banco>.tmp-*.db` e `-journal`. A execução seguinte não limpa esses arquivos. O banco publicado fica intacto, que é o comportamento correto. O órfão pode chegar ao tamanho do banco inteiro e conter uma cópia de `raw_pedidos`, que tem CPF em claro. | Com o CSV de 600 mil linhas, kill -9 com o temporário em 30 MB: big.db com sha idêntico, `.big.db.tmp-82lxe93m.db` (30695424 B) + `-journal` restantes. Depois de uma nova execução (exit 0), os órfãos continuaram no diretório. | No início do build, remover `.<basename>.tmp-*` mais antigos que N minutos (ou todos, se houver lock, ver ORQ-005). Documentar no runbook. | eng-dados |
| ORQ-004 | BAIXA | quebra-de-consumidor | scripts/run_pipeline.py:234, 274 | `mkstemp` cria o arquivo com modo 0600 e o `os.replace` publica com esse modo, descartando a permissão anterior do banco. Um consumidor (BI) que leia o arquivo com outro usuário do SO perde o acesso depois da primeira execução. | `chmod 644 a.db` e nova execução: `600 a.db`. dev.db atual: 600. | Copiar o modo do destino existente (`os.chmod(tmp, stat.S_IMODE(os.stat(destino).st_mode))`) antes do replace, ou definir o modo explicitamente e documentar. Se a intenção for 0600 por causa do CPF no raw, documentar. | eng-dados |
| ORQ-005 | BAIXA | idempotencia | scripts/run_pipeline.py:229-274 | Não há lock contra execuções concorrentes. Duas execuções em paralelo fazem builds independentes e a última a publicar vence. Como o rebuild é completo e determinístico, o risco é baixo: não há duplicação, no máximo trabalho perdido ou a publicação de um CSV mais antigo se a fonte mudou no meio. Isso passa a importar quando houver agendamento (cron sobreposto a uma execução manual). Também não há `fsync` do diretório depois do `os.replace`; numa queda de energia, a troca pode não persistir, mas o arquivo antigo ou o novo continua íntegro. | Leitura do código. Não reproduzido em paralelo. | Ao agendar: `flock -n` no wrapper ou lock no script. Opcionalmente, `fsync` do diretório depois do replace. | eng-dados |
| ORQ-006 | BAIXA | orquestracao-fragil | .squad/project.md (Orquestração: `alertas: (não definido)`) | Não há canal de alerta nem dono. Quando o pipeline for agendado, uma falha só será vista se alguém olhar os logs. | project.md, seção Orquestração. contexto.md: SLA "não informado". | Ao agendar, usar um wrapper mínimo: `flock -n /tmp/vendas.lock env SALT_CLIENTE_ID=... python3 scripts/run_pipeline.py >>log 2>&1 \|\| notificar "<canal>" "vendas_diarias exit=$?"`, com o código mapeado para a ação (ORQ-002). No CI agendado, usar o job falho com notificação nativa. O humano define canal, dono e SLA. | humano |
| ORQ-007 | BAIXA | quebra-de-consumidor | sql/02_marts/fct_vendas_diarias.sql:21-25; README.md:71 | Como cada execução é um rebuild completo, a primeira execução depois deste commit "faz backfill" silencioso de todo o histórico. Pedidos criados entre 00:00 e 02:59 UTC passam para o dia anterior; CANCELADO/PENDENTE e status em minúsculas também mudam os totais de dias já fechados. Relatórios exportados antes não vão bater com os novos. Não há duplicação: a mudança é semântica. | Diff de f6299e8: `DATE(criado_em_utc)` e `status <> 'CANCELADO'` viraram `DATE(criado_em_utc,'-3 hours')` e `status='PAGO'`. Já consta como ação humana em 02-plano.md:48 ("comunicar BI"). | Avisar a Controladoria antes da primeira publicação, com um comparativo por dia entre o valor antigo e o novo, e registrar no README a data da mudança de semântica. | humano |

EXECUÇÃO (evidência):
Todas as execuções usaram `env SALT_CLIENTE_ID=salt-de-dev` e `PIPELINE_DB` em /tmp/tmp.mWM7lKZfxR, sem tocar no dev.db.
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| sem salt | `env -u SALT_CLIENTE_ID python3 scripts/run_pipeline.py` | 2 | "SALT_CLIENTE_ID ausente ou vazia (BR-013); nada foi executado"; nenhum banco criado |
| salt só com espaços | `SALT_CLIENTE_ID="  " ...` | 2 | mesma mensagem |
| idempotência | 2 execuções e SHA-256 de `iterdump()` | 0 / 0 | f9a458ae... idêntico nas duas |
| DATA_INICIO inválida | `DATA_INICIO=2026-13-01` | 2 | "DATA_INICIO inválida: use uma data ISO YYYY-MM-DD" |
| CSV ausente | `PIPELINE_CSV=/tmp/.../nao.csv` | 2 | "CSV fonte não encontrado" |
| valor fora do formato | CSV com `19.9` | 3 | "linha 2: pedido_id=1001: valor fora do formato 0.00 (PR-2)" |
| empate | linha 1001 duplicada com outro status | 4 | "empate conflitante ... 1001 (BR-012); nada foi publicado" |
| banco corrompido | `PIPELINE_DB` = arquivo com lixo | 5 | "falha no build (DatabaseError: file is not a database); nada foi publicado" |
| diretório inexistente | `PIPELINE_DB=/tmp/.../x/y.db` | 2 | "diretório do banco não existe" |
| CSV é diretório | `PIPELINE_CSV=/tmp/...` | 1 | traceback `IsADirectoryError` (ORQ-001) |
| permissão | `chmod 644` e nova execução | 0 | modo 600 depois da publicação (ORQ-004) |
| volume | CSV de 600 mil linhas | 0 | cerca de 23 s |
| queda no meio | kill -9 com o temporário em 30 MB | 137 | big.db com sha idêntico (atomicidade OK); órfão `.big.db.tmp-*.db` + `-journal` sobram e não são limpos pela execução seguinte (ORQ-003) |

CRITÉRIOS/REGRAS ATENDIDOS:
- BR-013: salt obrigatório, sem default, sem eco do valor (run_pipeline.py:133-138) | teste: execuções sem salt e com salt só de espaços, exit 2.
- BR-012: aborta sem publicar (run_pipeline.py:219-226, 253) | teste: empate, exit 4.
- Atomicidade (build em temporário + os.replace, run_pipeline.py:229-282) | teste: kill -9, banco corrompido, empate; o destino ficou intacto em todos.

TICKETS TRATADOS (retrabalho): nenhum (iteração 1).

NÃO VERIFICADO:
- Falha de `os.replace`/disco cheio e `KeyError` do config.ini: não simulei, porque exigiria editar arquivos fora da minha posse ou encher o disco. A conclusão vem só da leitura do código.
- Execuções concorrentes (ORQ-005): não reproduzi.
- Falha em `imprimir_resumo` depois da publicação: só leitura do código.
- `scripts/run_tests.py`: não executei, porque está fora do escopo de operabilidade.

PENDÊNCIAS / RISCOS:
- Decisões humanas: canal de alerta, dono e SLA (ORQ-006); comunicar a mudança de semântica do histórico ao BI antes da primeira execução em prod (ORQ-007); provisionar SALT_CLIENTE_ID no secret manager (o salt de prod precisa ser estável, porque trocá-lo muda todos os `cliente_id`).
- Ao agendar: o wrapper deve injetar o salt a partir do secret manager, nunca do crontab ou do YAML versionado.
- Limpeza local: o diretório /tmp/tmp.mWM7lKZfxR guarda bancos de teste (dados de dev) e os órfãos do teste de kill. Pode ser apagado.
