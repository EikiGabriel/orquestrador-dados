## RELATÓRIO eng-dados | run 20261209-200733-vendas-diarias-hardening | iteração 3
STATUS: CONCLUIDO
RESUMO: RT-14, RT-15 e RT-16 resolvidos. O destino agora passa por realpath e o lock abre com O_NOFOLLOW (exit 2 se for symlink). O pedido_id nas mensagens sai mascarado (CPF), com controles escapados e no máximo 40 caracteres. O print final de ERRO aplica a máscara de CPF. Valor com mais de 22 caracteres antes do ponto dá exit 3 sem int(). Há um assert eng novo para o schema de ctl_carga_raw. Todos os gates passam e as sondas dão 297/0 FALHA. O contrato não mudou.

ARQUIVOS:
- scripts/run_pipeline.py (alterado)
  - destino_real() aplica os.path.realpath ao PIPELINE_DB e ao padrão do config (l.232, usado em main l.529).
  - O lock abre com O_NOFOLLOW; ELOOP vira exit 2 (l.343-348).
  - rotulo_id() mascara CPF, escapa \n \r \t \\ e os não imprimíveis (\xNN/\uNNNN) e trunca em 40 com "...(truncado)" (l.171). Ele é usado em ler_csv e em lista(), l.384, que cobre todas as barreiras.
  - RE_CPF é a mesma regex de run_tests.py (l.68). mascarar() é aplicada ao print final de ERRO (l.535).
  - Valor com mais de 22 caracteres na parte inteira é rejeitado antes do int() (l.298).
  - A docstring foi atualizada.
- tests/assert_ctl_carga_raw_schema.sql (criado): pragma_table_info('ctl_carga_raw') precisa ser exatamente (linhas_csv, INTEGER, notnull=1) nos dois sentidos. Retorna só rótulo e nome de coluna (RT-16).
- README.md (alterado), l.59, 66-68, 72, 74 e 87:
  - PIPELINE_DB pode ser link: o alvo é atualizado e o lock fica ao lado do alvo.
  - Lock como symlink dá exit 2.
  - Banco e .lock devem ficar fora de diretório com limpeza automática.
  - Rodar com a saída para arquivo, não para pipe. O código 120 entra na tabela.
  - Escape e máscara do pedido_id nas mensagens.
  - Limite de 22 caracteres no valor.
- .gitignore: sem mudança (já cobre *.lock e .*.db.tmp-*).

EXECUÇÃO (evidência):
Tudo com `SALT_CLIENTE_ID=salt-de-dev`, só em dev. Os testes de ticket rodaram num diretório criado com mktemp (/tmp/tmp.laYSasQCcZ), que foi removido no fim: `ls` respondeu "No such file or directory".
| gate | comando | exit | resultado-chave |
|------|---------|------|-----------------|
| data.build | rm -f dev.db && python3 scripts/run_pipeline.py | 0 | "publicado: dev.db"; resumo 2026-11-01 6999 / 2026-11-02 16550 |
| data.idempotencia | python3 scripts/run_pipeline.py && python3 scripts/run_tests.py | 0 / 0 | 35/35; sha256 do iterdump b78a004c45954dd1 antes e depois de mais uma execução; raw=11, ctl=11 nos dois momentos |
| data.test | python3 scripts/run_tests.py | 0 | 35/35 (34 da iteração anterior + assert_ctl_carga_raw_schema) |
| data.test.adv | python3 scripts/run_tests.py tests/adversarial | 0 | 14/14 |
| sondas | python3 tests/adversarial/sondas.py | 0 | RESUMO: 297 verificações, 0 FALHA, 0 AVISO |
| RT-14 link | `ln -s a.db link.db`; `PIPELINE_DB=link.db` | 0 | inode de a.db 713771 -> 714007; link.db continua link -> a.db; único .lock = a.db.lock |
| RT-14 lock symlink | `c.db.lock` -> alvo inexistente; `PIPELINE_DB=c.db` | 2 | "ERRO: o lock é um symlink, recusado (SEC-010)"; o diretório só tem c.db.lock (alvo e c.db não foram criados) |
| RT-15 CPF | pedido_id `123.456.789-09`, valor `abc` | 3 | "pedido_id=***CPF***"; grep dos dígitos no stderr = 0 |
| RT-15 newline | pedido_id `"1002\nERRO: falso"`, valor `abc` | 3 | uma linha só: `pedido_id=1002\nERRO: falso: valor fora...`; grep '^ERRO: falso' = 0 |
| RT-15 5000 dígitos | valor `'9'*5000+'.00'`, pedido_id 1003 | 3 | "pedido_id=1003: valor grande demais ... (BR-004)"; Traceback = 0; r.db não foi criado |
| RT-15 ESC + tamanho | pedido_id `1004\x1b[31m` + 80 x | 3 | `1004\x1b[31mxxxx...(truncado)` (40 caracteres + sufixo) |
| RT-16 | cópia do dev.db com ctl sem NOT NULL; `run_tests.py tests/assert_ctl_carga_raw_schema.sql` | 1 | FALHA no assert eng (não só no adv_ctl_carga_raw); suíte completa 33/35 |
| RT-16 (b) | ctl com linhas_csv TEXT + coluna extra | 1 | 3 linhas: tipo errado e coluna inesperada 'extra' |
| mutação (desfaz realpath/NOFOLLOW/máscara/rid/limite) | cópia de scripts/ com sed | 0/0/-/1 | link.db virou arquivo regular; lock symlink criou o alvo e deu exit 0; CPF apareceu no stderr (1); 5000 dígitos deu exit 1 com Traceback. Ou seja, as provas acima discriminam |

CRITÉRIOS/REGRAS ATENDIDOS:
- CA-1..CA-23: sem regressão (data.test 35/35, adv 14/14, sondas 0 FALHA).
- CA-3 / contrato ctl_carga_raw: tests/assert_ctl_carga_raw_schema.sql | teste: ele mesmo (reprova sem o NOT NULL).
- Contrato iter3 "destino do banco": run_pipeline.py:232, 343-348 | teste: provas RT-14 acima.
- Contrato iter3 "mensagens de erro" / LGPD: run_pipeline.py:68, 171, 298, 384, 535 | teste: provas RT-15 acima.
- BR-004: valor gigante continua dando exit 3 | teste: RT-15 5000 dígitos e sondas.

TICKETS TRATADOS (retrabalho):
- RT-14: RESOLVIDO | itens feitos:
  - (a) realpath no destino;
  - (b) O_NOFOLLOW com exit 2 por ELOOP;
  - (c) README l.59, 66-68 e 87 (tabela com o 120).

  O código para ORQ-009 e ORQ-010 não foi feito, porque o ticket pedia só documentação. | prova: link exit 0, inode mudou, link preservado, só a.db.lock; lock symlink exit 2 sem criar o alvo; o mutante falha nos dois.
- RT-15: RESOLVIDO | itens feitos:
  - (a) rotulo_id em todas as interpolações de pedido_id (ler_csv e lista() das barreiras). A máscara vem antes do corte, para não sobrar CPF pela metade;
  - (b) mascarar() no print final;
  - (c) rejeição por tamanho (mais de 22 caracteres) antes do int().

  | prova: CPF -> ***CPF*** com exit 3; newline escapado em uma linha só; 5000 dígitos exit 3 sem traceback e com pedido_id=1003.
- RT-16: RESOLVIDO | assert eng novo via pragma_table_info, retornando só rótulo e nome de coluna | prova: a cópia sem NOT NULL reprova assert_ctl_carga_raw_schema.sql (exit 1).

NÃO VERIFICADO:
- data.lint (sqlfluff) e sec.secrets (gitleaks): as ferramentas não estão instaladas. O CLI sqlite3 também não está instalado; a idempotência foi provada com iterdump em Python.

PENDÊNCIAS / RISCOS:
- ORQ-010 (lock apagado no meio da execução) e ORQ-009 (stdout fechado) foram só documentados. A checagem de inode depois do flock e o tratamento de BrokenPipeError ficam como recomendação.
- Ficou um efeito de borda do RT-15(c): um valor com zeros à esquerda e mais de 22 caracteres antes do ponto (ex.: `0000000000000000000000001.00`) agora é rejeitado como "grande demais". Está de acordo com o texto do ticket e com o fail-fast, e nenhuma sonda cobre esse caso.
- Um CPF colado a uma letra (ex.: `x12345678909`) não é mascarado, pela mesma regex de run_tests.py, mantida de propósito para não mascarar o hex do cliente_id. Esse pedido_id ainda sai escapado e truncado.
- Os caminhos que entram em mensagens (CSV/DB via env) passam pela máscara de CPF, mas os caracteres de controle neles não são escapados. Isso fica fora do escopo do ticket, que trata de pedido_id.
