# Regras de negócio

> Mantido **exclusivamente** pelo agente `regras-negocio`. Para adicionar, use `/regras <texto ou arquivo>`.
> Status: ATIVA | PENDENTE (há pergunta aberta) | SUBSTITUÍDA por BR-x.
> Fonte geral das BR-001..BR-019: ata do kickoff do repasse automático, 2026-12-02 (Marta/Financeiro, Carlos/Jurídico-DPO, Rui/Operações, Lia/BI).
> Fonte das respostas que fecharam as pendências e das BR-020..BR-024: respostas do negócio, rodada de 2026-12-11 (run avulso-20261211).
> Nomes de tabelas/colunas nas Verificações são provisórios (`repasse_diario`, `fct_vendas`, `stg_liquidacao`...) até o modelo existir.
> Contas de serviço: o e-mail completo está na ata (linhas 34 e 39); aqui só o nome da conta e o projeto (o hook bloqueia e-mail em claro).
> Vocabulário de publicação: "repasse" = tabela interna `repasse_diario` (inclui retidos); "publicado" = view enviada à PagaFácil (`view_repasse_parceiro`), só com repasses liberados (BR-011, BR-019, BR-023).
> PREMISSAS (PR-nn, no fim do arquivo) não são decisão do negócio: são propostas padrão a confirmar pelo perfilador-dados quando o pipeline for construído.

### BR-001 — Comissão do marketplace por plano do seller
- Status: ATIVA
- Regra: Comissão = 12% do valor bruto da venda se o seller era do plano BÁSICO na data da venda; 8% se PRO. Vale o plano vigente na data da venda (America/Sao_Paulo); a troca de plano NÃO é retroativa.
- Por quê / Fonte: Receita do marketplace / Marta, 2026-12-02; resposta do negócio, 2026-12-11
- Verificação: SELECT * FROM repasse_diario r JOIN fct_vendas v USING (venda_id) JOIN dim_seller_plano_hist p ON p.seller_id = v.seller_id AND DATE(v.data_hora,'America/Sao_Paulo') BETWEEN p.vigencia_ini AND COALESCE(p.vigencia_fim,'9999-12-31') WHERE r.comissao <> ROUND(v.valor_bruto * CASE p.plano WHEN 'BASICO' THEN 0.12 WHEN 'PRO' THEN 0.08 END, 2)  -- 0 linhas; e: venda sem plano vigente na data = 0 linhas (existência do histórico: PR-10)
- Aplica-se a: repasse_diario.comissao, histórico de plano do seller (vigência)

### BR-002 — Fórmula do repasse
- Status: ATIVA
- Regra: repasse = valor bruto − comissão − taxa da adquirente − estornos. "Estornos" inclui chargeback somente nas condições da BR-007.
- Por quê / Fonte: Cálculo hoje feito em planilha / Marta, 2026-12-02
- Verificação: SELECT * FROM repasse_diario WHERE repasse <> valor_bruto - comissao - taxa_adquirente - estornos  -- 0 linhas
- Aplica-se a: repasse_diario

### BR-003 — Comissão não é devolvida em estorno
- Status: ATIVA
- Regra: Em estorno, a comissão já cobrada permanece; só o valor bruto estornado entra em "estornos". A comissão não é recalculada nem abatida (vale também para chargeback perdido, BR-007).
- Por quê / Fonte: Política financeira / Marta, 2026-12-02
- Verificação: SELECT * FROM repasse_diario WHERE comissao <> comissao_sobre_bruto_original  -- 0 linhas
- Aplica-se a: repasse_diario.comissao

### BR-004 — Repasse negativo é saldo devedor
- Status: ATIVA (núcleo da ata) + PREMISSA PR-02 (tratamento na publicação, a confirmar)
- Regra: Repasse diário negativo permanece negativo (saldo devedor do seller); nunca é zerado/truncado (sem GREATEST(0, ...)). Fica marcado `saldo_devedor = 1` no repasse interno (a view do parceiro não tem essa coluna, BR-012). Retidos (BR-023) e quarentena (BR-020) seguem suas próprias regras de publicação.
- Por quê / Fonte: Registrar o que o seller deve / Marta, 2026-12-02; resposta 10 do negócio ("decidam com base no dado") registrada como PR-02
- Verificação: SELECT * FROM repasse_diario WHERE repasse < 0 AND (saldo_devedor <> 1 OR repasse_truncado = 1)  -- 0 linhas; e SELECT * FROM view_repasse_parceiro WHERE valor_repasse <= 0  -- 0 linhas (PR-05, a confirmar) (a verificação antiga "repasse_publicado = 0" foi retirada: conflitava com retidos)
- Aplica-se a: repasse_diario.repasse, view_repasse_parceiro

### BR-005 — Data do repasse: 30 dias corridos, horário de Brasília
- Status: ATIVA
- Regra: data_repasse = data da venda (America/Sao_Paulo) + 30 dias corridos.
- Por quê / Fonte: Prazo acordado / Marta, 2026-12-02
- Verificação: SELECT * FROM repasse_diario r JOIN fct_vendas v USING (venda_id) WHERE r.data_repasse <> DATE_ADD(DATE(v.data_hora, 'America/Sao_Paulo'), INTERVAL 30 DAY)  -- 0 linhas
- Aplica-se a: repasse_diario.data_repasse

### BR-006 — Só vendas aprovadas; status sem diferenciar caixa
- Status: ATIVA
- Regra: Só vendas com status aprovado entram no repasse. O status deve ser normalizado (UPPER/TRIM) antes de filtrar, pois o sistema às vezes envia minúsculo.
- Por quê / Fonte: Dado sujo conhecido / Marta, 2026-12-02
- Verificação: SELECT * FROM repasse_diario r JOIN stg_vendas s USING (venda_id) WHERE UPPER(TRIM(s.status)) <> 'APROVADO'  -- 0 linhas (valor exato do status aprovado a confirmar)
- Aplica-se a: stg_vendas.status, repasse_diario

### BR-007 — Desconto de chargeback conforme status da disputa
- Status: ATIVA
- Regra: Resposta literal do negócio (2026-12-11, pergunta 3): ABERTA não desconta; PERDIDA desconta no repasse da venda original; GANHA não desconta. Vale a posição do Jurídico, com concordância da Marta. O valor descontado é o bruto do chargeback, em "estornos". A resposta NÃO tratou o caso "repasse da venda original já publicado" (a pergunta 3 apenas repetiu esta regra): esse caso segue a premissa PR-06/PR-13 (L-10), que não é decisão do negócio.
- Por quê / Fonte: Jurídico (já houve processo por cobrança em disputa) / resposta do negócio, 2026-12-11 (pergunta 3)
- Verificação: SELECT * FROM repasse_diario r JOIN chargebacks c USING (venda_id) WHERE (c.status_disputa IN ('ABERTA','GANHA') AND r.estorno_chargeback > 0) OR (c.status_disputa = 'PERDIDA' AND r.estorno_chargeback <> c.valor)  -- 0 linhas (nomes dos status a confirmar na fonte)
- Aplica-se a: repasse_diario.estornos/estorno_chargeback, chargebacks.status_disputa

### BR-008 — Taxa da adquirente vem do arquivo de liquidação, por parcela
- Status: ATIVA
- Regra: A taxa da adquirente vem do arquivo diário de liquidação. Venda parcelada tem uma taxa por parcela; a taxa da venda é a soma das parcelas (já com a deduplicação da BR-009).
- Por quê / Fonte: Contrato com adquirente / Marta, 2026-12-02
- Verificação: SELECT venda_id FROM repasse_diario r JOIN (SELECT venda_id, SUM(taxa) t FROM stg_liquidacao_atual GROUP BY venda_id) l USING (venda_id) WHERE r.taxa_adquirente <> l.t  -- 0 linhas
- Aplica-se a: stg_liquidacao, repasse_diario.taxa_adquirente

### BR-009 — Linha corrigida da liquidação substitui a anterior
- Status: ATIVA + PREMISSA PR-01 (chave e critério, a confirmar pelo perfilador-dados)
- Regra: Quando a adquirente reenvia linha corrigida no mesmo arquivo, a versão corrigida substitui a original (sem somar duas vezes). Chave e critério de "mais recente": ver PR-01.
- Por quê / Fonte: Marta, 2026-12-02; resposta 3 do negócio ("decidam com base no dado") registrada como PR-01
- Verificação: SELECT venda_id, parcela FROM stg_liquidacao_atual GROUP BY 1,2 HAVING COUNT(*) > 1  -- 0 linhas (após deduplicar)
- Aplica-se a: stg_liquidacao

### BR-010 — Vendas internacionais (USD) ficam fora do repasse e vão para quarentena
- Status: ATIVA
- Regra: Vendas em moeda diferente de BRL (hoje USD) ficam FORA do repasse por enquanto e vão para quarentena com o motivo (BR-020). Nenhuma cotação ou conversão de moeda é usada. A conversão será projeto próprio com a tesouraria.
- Por quê / Fonte: Rui, 2026-12-02 / resposta do negócio, 2026-12-11. Critério de "internacional" = moeda <> 'BRL' (PR-04).
- Verificação: SELECT * FROM repasse_diario r JOIN fct_vendas v USING (venda_id) WHERE v.moeda <> 'BRL'  -- 0 linhas; e SELECT * FROM fct_vendas v LEFT JOIN quarentena_repasse q USING (venda_id) WHERE v.moeda <> 'BRL' AND q.venda_id IS NULL  -- 0 linhas; e nenhuma coluna/tabela de cotação no pipeline
- Aplica-se a: fct_vendas.moeda, repasse_diario, quarentena_repasse

### BR-011 — Acesso da PagaFácil aos repasses
- Status: ATIVA
- Regra: A PagaFácil acessa apenas os repasses do dia, por consulta, com a conta de serviço "repasses" do projeto pagafacil-parceiro (ata, linha 34), com permissão mínima de leitura SOMENTE sobre a view de repasse publicado (BR-012 define as colunas; BR-019/BR-023 definem as linhas). Nunca acesso ao mkt_dw, a tabelas internas nem a retidos/quarentena. A view tem só as colunas da BR-012 (sem saldo_devedor).
- Por quê / Fonte: Pagamentos executados pelo parceiro a partir de janeiro / Rui, 2026-12-02; escopo "só leitura e só a esse recorte, nunca ao mkt_dw" / resposta do negócio, 2026-12-11
- Verificação: (IAM) listar bindings da conta de serviço; deve haver somente leitura na view de repasse publicado e nenhum binding no mkt_dw ou em tabelas base  -- 0 bindings fora disso; e a view não expõe linhas retidas nem em quarentena (ver BR-019)
- Aplica-se a: view de repasse publicado, IAM

### BR-012 — Colunas permitidas ao parceiro (sem dado pessoal/bancário)
- Status: ATIVA
- Regra: A view da PagaFácil contém SOMENTE: seller_id, data do repasse, valor do repasse; a quantidade de vendas pode ir junto (opcional). Nenhum documento (CNPJ/CPF), razão social ou dado bancário (banco/agência/conta). Também não contém `saldo_devedor`: o saldo devedor existe só no repasse interno (BR-004, PR-02). O cadastro bancário a PagaFácil faz direto com o seller, no contrato dela.
- Por quê / Fonte: LGPD (MEI é pessoa física) / Carlos e Marta, 2026-12-02; resposta do negócio, 2026-12-11 ("só o necessário para pagar")
- Verificação: SELECT column_name FROM INFORMATION_SCHEMA.COLUMNS WHERE table_name = 'view_repasse_parceiro' AND column_name NOT IN ('seller_id','data_repasse','valor_repasse','qtd_vendas')  -- 0 linhas
- Aplica-se a: view_repasse_parceiro, dim_seller (dados bancários e documentos não publicados)

### BR-013 — Repasse disponível ao parceiro até 09:00 (lote às 09:30)
- Status: ATIVA
- Regra: O repasse do dia deve estar disponível à PagaFácil até 09:00, horário de São Paulo; a PagaFácil fecha o lote às 09:30. (Substitui 06:00/06:30 da ata.)
- Por quê / Fonte: PagaFácil mudou o fechamento / resposta do negócio, 2026-12-11
- Verificação: SELECT * FROM log_publicacao WHERE data_ref = CURRENT_DATE('America/Sao_Paulo') AND hora_publicacao > '09:00'  -- 0 linhas
- Aplica-se a: agendamento, view de repasse publicado

### BR-014 — Acesso da adquirente ao bucket: só gravar no landing
- Status: ATIVA
- Regra: A adquirente deposita o arquivo diário no bucket de landing com a conta de serviço "uploader" do projeto adquirente-xpto (ata, linha 39). Permissão apenas de gravar objetos no bucket de landing: sem leitura, listagem, exclusão ou administração, e sem acesso a outros recursos. O prazo de entrega combinado (07:00) é tratado em BR-021. Landing como bucket ou prefixo: PR-08.
- Por quê / Fonte: Menor privilégio / Rui, 2026-12-02; resposta do negócio, 2026-12-11
- Verificação: (IAM) bindings da conta uploader; só objectCreator (ou equivalente de criar objetos) no bucket de landing  -- 0 bindings além
- Aplica-se a: bucket de landing, IAM

### BR-015 — Contrato da fct_vendas_seller_diario preservado
- Status: ATIVA
- Regra: A tabela `fct_vendas_seller_diario` (lida pelo painel de sellers e pela exportação mensal do Financeiro) não pode parar nem ter schema ou semântica alterados. O dia continua em UTC, e a correção é outro projeto. O repasse usa Brasília (BR-005) e NÃO deve modificar essa tabela.
- Por quê / Fonte: Lia, 2026-12-02
- Verificação: comparar schema e contagem antes/depois do deploy; diff do schema = 0 linhas
- Aplica-se a: fct_vendas_seller_diario

### BR-016 — Sellers descredenciados: calcula e retém
- Status: ATIVA + PREMISSA PR-03 (identificação dos sellers, a confirmar pelo perfilador-dados)
- Regra: Resposta literal do negócio (2026-12-11, pergunta 4): calcula, mostra marcado como retido, não vai à PagaFácil até o Financeiro liberar. O repasse de seller descredenciado é calculado normalmente e aparece no repasse marcado como RETIDO (mecânica em BR-023). Quem é descredenciado: ver PR-03. Quando o retido liberado depois da data_repasse entra na publicação: PR-14 (L-11, não é decisão do negócio).
- Por quê / Fonte: Rui, 2026-12-02 / resposta do negócio, 2026-12-11
- Verificação: SELECT * FROM repasse_diario r JOIN dim_seller s USING (seller_id) WHERE s.status = 'DESCREDENCIADO' AND r.retido <> 1 AND r.liberado_em IS NULL  -- 0 linhas; e repasse calculado (não nulo, mesma fórmula da BR-002)
- Aplica-se a: dim_seller.status, repasse_diario.retido

### BR-017 — CPF de cliente final não sai do staging
- Status: ATIVA
- Regra: CPF de cliente final existe somente no staging; não entra em camadas posteriores, exports nem na publicação ao parceiro.
- Por quê / Fonte: LGPD / Carlos, 2026-12-02
- Verificação: colunas de CPF/cliente_documento fora do schema staging  -- 0 colunas (INFORMATION_SCHEMA)
- Aplica-se a: todas as tabelas fora do staging

### BR-018 — Credenciais fora de arquivos e código
- Status: ATIVA
- Regra: A senha do SFTP da adquirente (hoje em `config.ini`) e o token da API (hoje no script de download) saem do código e do config e são lidos de variável de ambiente; em produção, a variável vem do Secret Manager. Nenhum valor de credencial em arquivo do repositório. A rotação é regra à parte (BR-024).
- Por quê / Fonte: Segurança / Rui, 2026-12-02; resposta do negócio, 2026-12-11
- Verificação: grep -c das chaves de senha/token com valor nos arquivos do repositório (inclui histórico do config.ini corrente)  -- 0 ocorrências com valor; e o código lê as credenciais só de variável de ambiente
- Aplica-se a: config.ini, script de download, pipeline de ingestão, deploy (Secret Manager)

### BR-019 — Escopo da publicação diária (só liberados)
- Status: ATIVA (redação alterada)
- Regra: Publicar todo dia útil de execução, por seller, quanto há a receber e em que data (valor do repasse e data_repasse), agendado diariamente. A publicação à PagaFácil contém SOMENTE repasses liberados: exclui retidos (BR-023) e vendas em quarentena (BR-020). Se o arquivo da adquirente não chegar, NÃO há publicação (BR-022); esse dia não conta como falha de cobertura se houver alerta registrado.
- Por quê / Fonte: Objetivo do projeto / ata, 2026-12-02; ajustada pelas respostas de 2026-12-11
- Verificação: SELECT data_ref FROM calendario_ultimos_30d c LEFT JOIN log_publicacao l USING (data_ref) LEFT JOIN log_alerta a USING (data_ref) WHERE l.data_ref IS NULL AND a.data_ref IS NULL  -- 0 linhas; e SELECT * FROM view_repasse_parceiro p JOIN repasse_diario r USING (seller_id, data_repasse) WHERE r.retido = 1 AND r.liberado_em IS NULL  -- 0 linhas
- Aplica-se a: view_repasse_parceiro, agendamento, log_publicacao

### BR-020 — Quarentena com motivo
- Status: ATIVA
- Regra: Venda que não pode entrar no repasse vai para a tabela de quarentena com o motivo registrado (hoje: MOEDA_NAO_BRL, da BR-010). Venda em quarentena não entra no cálculo do repasse nem na publicação. Saída da quarentena só por decisão do negócio (hoje: projeto de conversão com a tesouraria). Saída automática e prazo: ver PR-07.
- Por quê / Fonte: resposta 4 do negócio, 2026-12-11
- Verificação: SELECT * FROM quarentena_repasse WHERE motivo IS NULL OR TRIM(motivo) = ''  -- 0 linhas; e SELECT * FROM quarentena_repasse q JOIN repasse_diario r USING (venda_id)  -- 0 linhas
- Aplica-se a: quarentena_repasse, repasse_diario

### BR-021 — Janela de execução diária e espera pelo arquivo
- Status: ATIVA
- Regra: A execução diária roda às 07:30, horário de São Paulo. Espera o arquivo da adquirente até 08:30. O repasse deve estar disponível até 09:00 (BR-013). A adquirente continua com entrega combinada até 07:00 (ata). Arquivo após 08:30: PR-09.
- Por quê / Fonte: resposta do negócio, 2026-12-11 (PagaFácil fecha o lote às 09:30)
- Verificação: SELECT * FROM log_execucao WHERE data_ref = CURRENT_DATE('America/Sao_Paulo') AND (hora_inicio <> '07:30' OR espera_max_ate > '08:30')  -- 0 linhas; agendador com fuso America/Sao_Paulo
- Aplica-se a: agendamento, ingestão do arquivo de liquidação

### BR-022 — Arquivo ausente: alerta ao on-call e sem publicação parcial
- Status: ATIVA
- Regra: Resposta literal do negócio (2026-12-11, pergunta 1): dia sem arquivo = alerta ao on-call e não publica repasse parcial. Se o arquivo da adquirente não chegar até 08:30, dispara alerta ao on-call (`log_alerta` + `log_execucao`) e NÃO publica repasse parcial (nem de dia anterior, nem só parte dos sellers). Consequência: sem arquivo, a view do parceiro fica VAZIA (0 linhas) nesse dia; nunca mostra o dia anterior (PR-11, L-08). Canal do on-call e arquivo tardio: PR-09.
- Por quê / Fonte: resposta do negócio, 2026-12-11 (pergunta 1; antes: resposta 6)
- Verificação: SELECT d.data_ref FROM dias_sem_arquivo d LEFT JOIN log_alerta a USING (data_ref) WHERE a.data_ref IS NULL  -- 0 linhas; e SELECT * FROM dias_sem_arquivo d JOIN log_publicacao l USING (data_ref)  -- 0 linhas; e (CA-22) contar linhas de view_repasse_parceiro no dia sem arquivo: SELECT COUNT(*) FROM view_repasse_parceiro WHERE EXISTS (SELECT 1 FROM dias_sem_arquivo d WHERE d.data_ref = CURRENT_DATE('America/Sao_Paulo'))  -- deve ser 0 (a view fica vazia; não é "a view não muda")
- Aplica-se a: agendamento, alerta on-call, log_publicacao

### BR-023 — Repasse retido só é liberado pelo Financeiro
- Status: ATIVA
- Regra: Repasse retido (BR-016) é mostrado no repasse com marca de retido e NÃO vai para a PagaFácil até o Financeiro liberar. A liberação é ação explícita e registrada (quem e quando); sem liberação, permanece fora da publicação. Liberado depois da data_repasse: PR-14.
- Por quê / Fonte: resposta 8 do negócio, 2026-12-11
- Verificação: SELECT * FROM view_repasse_parceiro p JOIN repasse_diario r USING (seller_id, data_repasse) WHERE r.retido = 1 AND (r.liberado_por IS NULL OR r.liberado_em IS NULL)  -- 0 linhas
- Aplica-se a: repasse_diario.retido/liberado_por/liberado_em, view_repasse_parceiro

### BR-024 — Rotação de credenciais é ação humana de Operações
- Status: ATIVA
- Regra: A rotação da senha do SFTP e do token da API (credenciais expostas, BR-018) é responsabilidade de Operações, como ação humana; não é automatizada pelo pipeline. As credenciais antigas devem ser rotacionadas antes da produção.
- Por quê / Fonte: resposta 9 do negócio, 2026-12-11
- Verificação: (manual) evidência de rotação registrada por Operações (data posterior à exposição)
- Aplica-se a: Secret Manager, SFTP da adquirente, API

## Premissas (NÃO são decisão do negócio; confirmar com o perfilador-dados quando o pipeline for construído)

### PR-01 — Chave e critério da correção na liquidação (BR-009)
- Proposta: chave da linha = venda_id + número da parcela. A correção é a linha com maior campo de versão/timestamp, se existir; senão, a de posição mais tarde no arquivo. Só dentro do mesmo arquivo. Duplicata sem critério para desempate = erro que bloqueia a publicação (e alerta).
- Confirmar: existência e unicidade da chave; qual campo indica versão.

### PR-02 — Saldo devedor na publicação (BR-004)
- Proposta (alterada em 2026-12-11): o saldo devedor continua no repasse interno (`repasse_diario`, negativo, `saldo_devedor = 1`); NÃO é publicado à PagaFácil (ver PR-05); sem compensação automática com repasses futuros (fora de escopo).
- Confirmar: frequência e magnitude de negativos no dado. Nota: não consegui identificar na ata a pergunta original da resposta 10.

### PR-03 — Quem são os sellers descredenciados (BR-016)
- Proposta: seller com `dim_seller.status = 'DESCREDENCIADO'` (valor a confirmar) no dia do cálculo do repasse, independentemente da data da venda; retenção vale para todos os repasses dele (inclusive saldo devedor).
- Confirmar: campo e valores reais de status, existência de data de descredenciamento, se há sellers reativados.

### PR-04 — Critério de venda internacional (BR-010/BR-020)
- Proposta: moeda <> 'BRL' em fct_vendas.moeda (vendas nulas ou com moeda desconhecida também vão para quarentena, motivo MOEDA_INVALIDA).
- Confirmar: existência e domínio da coluna de moeda; se existe venda USD com valor já em BRL.

### PR-05 — Repasse com valor <= 0 não vai para a view do parceiro (BR-012, BR-004, BR-019)
- Proposta: repasse com valor <= 0 não entra em `view_repasse_parceiro`, pois não gera pagamento; fica só em `repasse_diario` (negativo com `saldo_devedor = 1`; zero sem marca). Não é decisão do negócio; a confirmar pelo perfilador-dados e com o negócio/PagaFácil (pode haver necessidade de a PagaFácil ver o negativo).
- Confirmar: frequência de valores <= 0 no dado; se a PagaFácil precisa ver o zero/negativo.

### PR-06 — Chargeback perdido após repasse original publicado (BR-007)
- Proposta (refinada pela L-10, ver PR-13): PERDIDA desconta no repasse da venda original enquanto esse repasse NÃO foi publicado (regra literal da BR-007). Se já foi publicado, a linha publicada é imutável e o desconto entra como ajuste na próxima publicação do seller, uma única vez, com o venda_id original como referência. Não é decisão do negócio; o negócio não respondeu este caso (pergunta 3 só repetiu a BR-007).
- Confirmar: campo e valores do status da disputa; data da decisão disponível na fonte.

### PR-07 — Saída e prazo da quarentena (BR-020)
- Proposta: nada sai da quarentena automaticamente; fica até o projeto de conversão com a tesouraria, sem prazo de expiração. Reprocessar exige ação humana registrada (quem e quando). Não é decisão do negócio; a confirmar pelo perfilador-dados.
- Confirmar: volume de vendas em quarentena e motivos presentes.

### PR-08 — Landing como bucket ou prefixo (BR-014)
- Proposta: o landing é um bucket dedicado e a adquirente só pode criar objetos nele. Se for prefixo de bucket existente, a permissão fica condicionada ao prefixo. Não é decisão do negócio; a confirmar pelo perfilador-dados.
- Confirmar: onde o arquivo cai hoje (bucket/prefixo) e quais outros recursos existem no mesmo bucket.

### PR-09 — Canal do on-call e arquivo após 08:30 (BR-022, BR-021)
- Proposta: o canal do on-call é parâmetro de configuração, sem valor fixo no código. Arquivo que chega depois das 08:30 não gera publicação automática no mesmo dia; a próxima execução processa a data pendente, e o on-call pode rodar manualmente antes das 09:00 se o arquivo chegar a tempo. Nunca publica parcial. Não é decisão do negócio; a confirmar pelo perfilador-dados.
- Confirmar: horários reais de chegada do arquivo; se a execução do dia seguinte consegue processar a data pendente sem dupla contagem.

### PR-10 — Histórico de plano do seller (BR-001)
- Proposta: o perfilamento precisa confirmar que existe histórico de plano com vigência (início/fim). Se não existir, o build para e volta ao negócio. Não usar o plano atual como substituto. Não é decisão do negócio; a confirmar pelo perfilador-dados.
- Confirmar: existência de `dim_seller_plano_hist` (ou equivalente), cobertura das datas de venda e ausência de sobreposição de vigências.

> PR-11 a PR-15 = premissas do líder L-08 a L-12 (rodada de 2026-12-11, `05-decisoes-iter1.md`). NÃO SÃO DECISÃO DO NEGÓCIO; registrar como premissa no relatório final.

### PR-11 — Dia sem arquivo: view vazia e recuperação (L-08; BR-022, BR-019, BR-021)
- Proposta: dia sem arquivo grava `log_alerta` + `log_execucao` e a view fica com 0 linhas nesse dia (nunca mostra o dia anterior). Repasses com `data_repasse` num dia não publicado saem na próxima publicação com sucesso, uma única vez (controle por linha publicada). Fim de semana e feriado sem tratamento especial: a adquirente é esperada todo dia; ausência = alerta. CA-22: "sem arquivo, a view fica vazia", não "a view não muda". Não é decisão do negócio (o negócio decidiu só alerta + sem parcial).

### PR-12 — Unidade do valor para a PagaFácil (L-09; BR-012)
- Proposta: a view expõe `valor_repasse` em reais com 2 casas decimais (SQLite: `ROUND(repasse_cent/100.0, 2)`; BQ: `NUMERIC` com descrição "BRL, reais, 2 casas"). Internamente tudo em centavos INTEGER. Não é decisão do negócio (pergunta 2: "decidam com base no dado"). Ação humana: confirmar o formato com a PagaFácil antes da primeira publicação real.

### PR-13 — Chargeback perdido com repasse original já publicado (L-10; BR-007, PR-06)
- Proposta: PERDIDA desconta no repasse da venda original enquanto esse repasse não foi publicado. Se já publicado, a linha publicada é imutável (no cálculo e no backfill) e o desconto entra como ajuste na próxima publicação do seller, uma única vez, com `venda_id` original como referência. ABERTA e GANHA não descontam. Não é decisão do negócio; este caso segue PR-06/PR-13.

### PR-14 — Retido liberado após a data_repasse (L-11; BR-016, BR-023)
- Proposta: retido liberado depois da `data_repasse` entra na próxima publicação com sucesso, uma única vez; liberado antes, sai na própria data. Não é decisão do negócio (o negócio respondeu só calcula/marca/não vai até liberar).

### PR-15 — Permissão do BI no mkt_dw (L-12; BR-011)
- Proposta: migrar `bi_leitura` de `google_bigquery_dataset_iam_member` para `google_bigquery_dataset_access` READER no `mkt_dw`, mesmo acesso efetivo, para não conflitar com a view autorizada (documentação do provider google). Não é decisão do negócio (pergunta 5: premissa). Ação humana: avisar o time de BI antes do apply.
