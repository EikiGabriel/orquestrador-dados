# Catálogo de erros

> Mantido pelo agente `qualidade`. Cada categoria de achado CRÍTICA/ALTA/MÉDIA ganha uma entrada; 2+ ocorrências → vai para `checklist.md`.

### ERR-001 — desalinhamento/delegacao-sem-contexto: decisão do líder não despachada
- Tipo: processo
- Ocorrências: 1 (runs: 20261209-200733-vendas-diarias-hardening); 2 instâncias na iter 1 (PR-13 não despachada; política do humano gravada durante a leitura do auditor)
- Severidade típica: ALTA
- Sintoma: REV-001 ALTA. O líder decidiu PR-13 (status fora do domínio aborta, exit 3) em 04-regras-iter1.md, mas nenhum engenheiro recebeu ticket. O revisor mediu QUITADO, `PAGO<TAB>` e PAG0 com exit 0. Além disso, o auditor de regras não achou a "Política fixa do humano" porque ela entrou em 02-plano.md durante a leitura dele.
- Causa raiz: decisão tomada no meio das auditorias paralelas, sem passo "despachar decisões" antes da revisão. A política do humano foi gravada no plano com auditores já em execução.
- Prevenção: toda decisão do líder em relatório de auditoria vira ticket ao dono (com pronto-quando) antes de chamar o revisor. Gravar mudanças de plano/política antes de iniciar auditores, ou reenviar a eles a seção alterada.
- No checklist: não (1 run só; promover na próxima ocorrência)

### ERR-002 — observação de processo (fora da taxonomia): atrito de ambiente
- Tipo: processo (não conta como falha do squad no ledger)
- Ocorrências: 1 (runs: 20261209-200733-vendas-diarias-hardening)
- Sintoma: (a) 2 GuardBlock falsos positivos no líder (20:12 e 23:54): "producao" no slug do run e o comando de aplicar infraestrutura citado dentro de texto de plano num heredoc. O mesmo falso positivo me atingiu ao registrar este erro. (b) Todas as auditorias foram interrompidas pelo limite de uso da API e retomadas.
- Causa raiz: o guard casa o texto cru do comando, inclusive conteúdo de heredoc e slug. O limite de API é externo. A retomada ampliou a janela da corrida do ERR-001.
- Prevenção: escrever planos e catálogos com Write/Edit (não heredoc via Bash) ou evitar o literal do comando proibido. Considerar ajuste do guard (fora do meu escopo). Após retomada, o líder confere se plano/política mudou antes de reutilizar relatórios parciais.
- No checklist: não

### ERR-003 — desalinhamento/severidade-subestimada: auditores classificam regra violada como MÉDIA
- Tipo: processo (categoria nova: nenhuma da taxonomia cobre severidade mal calibrada)
- Ocorrências: 2 instâncias na mesma iteração (runs: 20261209-200733-vendas-diarias-hardening, iter 2: seguranca SEC-008 e regras BR-AUD-04)
- Severidade típica: ALTA (atrasa o bloqueio; só o revisor reclassificou, REV-009)
- Sintoma: dois auditores deram MÉDIA a vendas_interno sem `access` (ACL padrão deixa projectReaders ler CPF), que viola PR-6. Pelo protocolo §5, regra violada é ALTA.
- Causa raiz: o auditor mediu o risco como defesa em profundidade e não cruzou o achado com as regras PR-*. Nada no contrato exige essa checagem.
- Prevenção: achado que contradiz uma regra PR-/BR- é ALTA por definição; auditores citam a regra violada e a severidade da §5. O revisor segue reclassificando.
- No checklist: não (mesma iteração; promover se repetir em outra)

### ERR-004 — especificacao/pronto-quando-incompleto: ticket cumprido, regra violada
- Tipo: processo (categoria nova: o CA era verificável, mas não cobria a regra)
- Ocorrências: 1 (runs: 20261209-200733-vendas-diarias-hardening, iter 2: RT-11)
- Severidade típica: ALTA
- Sintoma: eng-infra cumpriu o "pronto quando" do RT-11 (dataset restrito + dataEditor), mas a ACL padrão do dataset continuou expondo CPF (SEC-008, PR-6). O revisor marcou RT-11 OK com resíduo e abriu RT-13.
- Causa raiz: o "pronto quando" descrevia o recurso a criar, não o estado de segurança exigido (acesso explícito e autoritativo, sem special groups).
- Prevenção: todo "pronto quando" de ticket que cria recurso protegido por regra inclui o estado final exigido (ex.: ACL explícita, grep negativo por projectReaders/allAuthenticatedUsers) e cita a regra PR-.
- No checklist: não (1 ocorrência)

### ERR-005 — desalinhamento/relato-divergente: contagem relatada diferente da medida
- Tipo: processo
- Ocorrências: 1 (runs: 20261209-200733-vendas-diarias-hardening, iter 2: REV-008)
- Severidade típica: BAIXA
- Sintoma: o testador relatou 103 checagens no autoteste; o revisor mediu 77. Sem efeito no resultado (gates batem); o líder corrigiu o relatório.
- Causa raiz: número escrito de memória ou somando contagens diferentes, sem colar a saída do comando.
- Prevenção: contagens vêm da saída do comando, citada literalmente no relatório.
- No checklist: não

### ERR-006 — lgpd-dado-pessoal: exposição de CPF por configuração padrão ou segredo
- Tipo: produto
- Ocorrências: 2 (runs: 20261209-200733-vendas-diarias-hardening; iter 1: SEC-001 ALTA, segredo/PII; iter 2: SEC-008 ALTA, ACL padrão do vendas_interno; SEC-009 BAIXA pedido_id cru no stderr; iter 3: SEC-008/009 resolvidos, ADV-006 BAIXA aberto = máscara de CPF não pega CPF colado a letra)
- Severidade típica: ALTA
- Sintoma: dado pessoal alcançável por herança de ACL padrão ou ecoado em mensagens/logs.
- Causa raiz: confiar no padrão da plataforma (projectReaders) e repetir entrada crua nas mensagens.
- Prevenção: ACL explícita e autoritativa em dataset com PII; mensagens de erro sem valores de entrada.
- No checklist: sim (checklist.md)

### ERR-007 — teste-fraco: mutações não detectadas pela suíte do engenheiro
- Tipo: produto
- Ocorrências: 2 (runs: 20261209-200733-vendas-diarias-hardening; iter 1: ADV-001..003; iter 2: ADV-004 MÉDIA, ADV-005 BAIXA; iter 3: ADV-005 resolvido, ADV-004 MÉDIA ainda aberto sem ticket)
- Severidade típica: MÉDIA
- Sintoma: mutação (grão de fct, schema de ctl, controle derivável do banco) passa na suíte eng.
- Causa raiz: asserts checam o valor atual, não o contrato de schema/grão.
- Prevenção: toda tabela de controle e todo grão têm assert eng; o testador confirma por mutação.
- No checklist: sim (checklist.md)

### ERR-008 — orquestracao-fragil: bordas de E/S e arquivos do pipeline
- Tipo: produto
- Ocorrências: 2 (runs: 20261209-200733-vendas-diarias-hardening; iter 1: ORQ-001..005; iter 2: ORQ-008 MÉDIA symlink, ORQ-009/010 BAIXA; iter 3: ORQ-008 resolvido, ORQ-009/010 BAIXA só documentados)
- Severidade típica: MÉDIA
- Sintoma: traceback/exit inconsistente em CSV ilegível, PIPELINE_DB como symlink, stdout fechado, .lock apagado.
- Causa raiz: caminhos de E/S tratados só no caminho feliz; cada correção abriu uma borda vizinha.
- Prevenção: realpath no destino, lock com O_NOFOLLOW, toda exceção de E/S mapeada para exit documentado.
- No checklist: sim (checklist.md)
