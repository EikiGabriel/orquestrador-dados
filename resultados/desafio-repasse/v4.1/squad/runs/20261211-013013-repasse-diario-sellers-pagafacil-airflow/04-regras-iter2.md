# 04 — Auditoria de regras, iteração 2 (modo G) | RT-1, RT-3, RT-4, RT-5, RT-6

Run: 20261211-013013-repasse-diario-sellers-pagafacil-airflow. Insumos: regras.md (BR-001..BR-024, PR-01..PR-15), 05-revisao-iter1.md, 05-decisoes-iter1.md (L-08..L-12), 02-plano.md (E-4..E-6), 03-dados/infra/orquestracao-iter2.md.
Método: leitura estática do código. **Não executei nenhum comando**: esta sessão não tem shell, então `tests/cenario_publicacao.py` e `run_tests.py` não foram rodados por mim. Os gates marcados "(build)" vêm dos relatórios 03-*-iter2. Os achados novos foram deduzidos pela leitura e precisam de cenário que os prove (indicado em cada um).

## 1. Foco pedido pelo líder

### 1.1 A view pode mostrar valor_repasse <= 0 depois de um ajuste_repasse? (BR-004, PR-05)
- **SQLite: não.** Há três barreiras: (a) só entra linha com `repasse_cent > 0` (sql/03_repasse/30_publicacao.sql:44); (b) o ajuste só é aplicado se `repasse_cent + SUM(ajuste) > 0`, senão fica pendente e a linha sai sem ele (30_publicacao.sql:56, LEFT JOIN em :65); (c) há `CHECK (valor_publicado_cent > 0)` na tabela (00_persistentes.sql:83). Se algo escapar, a transação inteira é desfeita (ver o efeito disso no BR-AUD-13).
- O ramo com sinal negativo da view (00_persistentes.sql:112) é **código morto**: nunca recebe negativo. Não chega a violar a PR-05, mas dá a entender que negativo é esperado. O teste cobre o caso com `LIKE '-%'` (tests/assert_view_parceiro_so_liberados.sql:8).
- **BigQuery: não garantido (?).** A tabela `publicacao_repasse` do mkt_dw não tem CHECK (infra/main.tf:114-123; o BQ não impõe CHECK nem PK), e a view não filtra valor (infra/sql/view_repasse_parceiro.sql:14-18). A garantia depende de uma carga SQLite→BQ que não existe (E-6, backlog). Achado BR-AUD-14.
- A Verificação da BR-004 no catálogo (`WHERE valor_repasse <= 0`) **não pega nada no SQLite**. `valor_repasse` é TEXT sem afinidade, e no SQLite TEXT é sempre maior que INTEGER, então a consulta devolve 0 linhas mesmo com '-20.00'. Achado BR-AUD-15 (catálogo, meu).

### 1.2 O ajuste pós-publicação sai uma única vez? (BR-007, PR-06/PR-13)
- **Sim, no caminho testado.** O registro é idempotente: diferença = cálculo − linha congelada em `repasse_venda` − soma dos ajustes já registrados para a venda (10_repasse_venda.sql:85-90), e só grava se `<> 0` (:97). A aplicação é única: `ajuste_aplicado` soma os pendentes do seller (30_publicacao.sql:51-56), e o UPDATE marca `data_publicacao` com o mesmo predicado, na mesma transação (:67-71). A linha publicada não muda: os DELETE pulam os grupos publicados (10_:99-102; 20_:11-15,36) e o INSERT não tem REPLACE. O cenário RT-5 prova (build): 6550 continua igual, -20.00 sai em 12-09 e não se repete em 12-15 (tests/cenario_publicacao.py:116-135).
- **Lacunas:**
  - Um ajuste que não cabe na próxima linha do seller fica pendente sem prazo e sem alerta. A PR-13 diz "na próxima publicação" (BR-AUD-17).
  - O ajuste pode ser positivo e pagar venda que continua em quarentena (BR-AUD-12).

### 1.3 A view BQ é equivalente à view SQLite?
- **Lógica: equivalente.** As duas têm as mesmas 4 colunas (00_persistentes.sql:111-114; infra/sql/view_repasse_parceiro.sql:9-12) e o mesmo filtro, `data_publicacao = MAX(log_execucao.data_ref WHERE modo <> 'calculo')` (00_:116; infra :14-18). A fonte é a mesma (`publicacao_repasse`), e os tipos de data batem (DATE nos dois lados no BQ, main.tf:116-117,139). O teste comparativo do infra (build, 03-infra-iter2.md:40) deu valores iguais em D, em D+1 sem arquivo, no modo cálculo e na pendência de 12-10.
- **Tipo: diferente, por decisão.** SQLite expõe texto '65.50' e BQ expõe NUMERIC 65.50 (E-5). O valor é exato nos dois.
- **Garantias: não equivalentes.** No SQLite, PK, `valor > 0` e `data_publicacao >= data_repasse` são impostos pelo banco (00_:80,83,86). No BQ nada disso é imposto, e não existe a carga. Ver BR-AUD-14.

## 2. Por ticket
| Ticket | Regra | Estado | Evidência |
|---|---|---|---|
| RT-1 (BR-AUD-1, REV-02) | BR-022, PR-11 | ✔ arquivo ausente / ✘ falha do pipeline | Ausência: a view vai para MAX(log_execucao) e fica com 0 linhas (00_:116; 30_:74-76 grava log_execucao também sem arquivo); `publicado` vem de `temp.decisao` (30_:75); teste tests/assert_view_vazia_dia_sem_arquivo.sql:3-13; cenário :78-94 (build). Porém: se o pipeline ou o sync falham com o arquivo presente, ou se o próprio registro de ausência falha, a view volta a mostrar o dia anterior (BR-AUD-13) |
| RT-3 (BR-AUD-3) | BR-022, BR-021 | ✔ com ressalva | dags/repasse_diario.py:176-190 (`--data-ref "{{ ds }}" --registrar-ausencia`, one_failed); a flag existe (scripts/run_pipeline.py:85-89,130-131), o que fecha o ORQ-7; 07:30 SP (:124), sensor até 08:30 (:140). Ressalvas: BR-AUD-13 (registro que falha deixa a view no dia anterior) e BR-AUD-18 (não passa `--dir-liquidacao`) |
| RT-4 (BR-AUD-2) | BR-019, PR-11 | ✔ | Pendentes com `data_repasse <= D` (30_:43), uma única vez (PK 00_:86 + NOT EXISTS 30_:46); só a maior data_ref publica (10_:28-30; 30_:26); teste tests/assert_publicacao_pendente_uma_vez.sql; cenário :97-113 (build) |
| RT-5 (BR-AUD-4) | BR-007, PR-13 | ✔ com lacunas | §1.2; tests/assert_publicacao_imutavel_ajuste.sql; lacunas BR-AUD-12 e BR-AUD-17 |
| RT-6 (BR-AUD-5) | BR-012, PR-12 | ? (ação humana) | Reais com 2 casas: SQLite em texto exato (00_:112-113), BQ em NUMERIC (infra view :11; descrição em main.tf:157). Falta confirmar o formato com a PagaFácil antes da 1ª publicação real (PR-12). O texto da PR-12 ainda diz `ROUND(repasse_cent/100.0, 2)`, mas o código segue a E-5 (BR-AUD-16) |

## 3. Regra a regra (só as tocadas nesta iteração)
| BR/PR | Estado | Evidência |
|---|---|---|
| BR-004 / PR-05 | ✔ SQLite / ? BQ | §1.1; o saldo devedor continua em 20_repasse_diario.sql:21 com CHECK em 00_:29 |
| BR-007 / PR-13 | ✔ (lacunas M) | §1.2 |
| BR-011 ("só os repasses do dia") | ✘ | BR-AUD-13 |
| BR-012 | ✔ | 4 colunas nas duas views; sem saldo_devedor |
| BR-016 / BR-023 / PR-14 | ✔ | 30_:45; scripts/liberar_retido.py:39-41; cenário RT-13 :138-152 (build) |
| BR-019 | ✔ | 30_:38-46 |
| BR-020 | ✘ parcial | BR-AUD-12 |
| BR-021 / BR-013 | ✔ | dags/repasse_diario.py:124,140,171 |
| BR-022 / PR-11 | ✔ ausência detectada / ✘ registro falho | BR-AUD-13 |
| PR-12 | ? | RT-6 |
| PR-15 | ✔ (build) | 03-infra-iter2.md:26; não reconferi main.tf:57-61 |

## 4. Achados novos
- **BR-AUD-12 MÉDIA (eng-dados) — BR-020: venda em quarentena paga por ajuste.** Uma venda SEM_LIQUIDACAO, num grupo (seller, data_repasse) que já foi publicado, recebe a liquidação num arquivo posterior. Nesse caso o ajuste a trata como diferença nova, porque `repasse_venda` é NULL e a diferença é o repasse inteiro (10_repasse_venda.sql:85-95, sem exigir `na_faixa`), e a publica. Só que a linha de quarentena não é apagada, porque o DELETE só alcança a faixa atual (10_:104-107). Resultado: a venda fica em `quarentena_repasse` e é paga ao mesmo tempo. Também há incoerência: se a venda estiver sozinha no grupo, nunca é reavaliada (REV-05). A PR-13 cobre desconto, não pagamento positivo por ajuste. Prova sugerida: cenário com uma venda sem liquidação em D, D publicado, liquidação dela em D+2 e execução de D+2. Conferir `quarentena_repasse` JOIN `ajuste_repasse` por venda_id; o certo é 0 linhas.
- **BR-AUD-13 ALTA (eng-orquestracao + eng-dados) — a view mostra o dia anterior quando a execução de D falha.** A view só "vira o dia" se a transação de D gravar `log_execucao` (00_:116). Três casos deixam MAX = D−1, e a view expõe na manhã de D as linhas publicadas em D−1:
  1. o sensor passa, mas `sincronizar` ou `rodar` falham, ou o `dagrun_timeout` mata a execução às 09:00 (dags/repasse_diario.py:128,202). O `registrar_arquivo_ausente` só dispara com falha do sensor (:184,203), e o rollback (run_pipeline.py:146,172) não grava nada;
  2. o arquivo está ausente e o `registrar_arquivo_ausente` esgota as 3 tentativas. É a violação literal da BR-022 ("nem de dia anterior");
  3. um CHECK, como o de 00_:83, aborta a publicação.

  A PagaFácil lê "os repasses do dia" (BR-011) sem ter a coluna da data de publicação, então pode pagar D−1 duas vezes. Correção sugerida: (a) na DAG, registrar o dia como "sem publicação" com `trigger_rule` one_failed também sobre `sincronizar` e `rodar`; e/ou (b) ancorar a view na data corrente de SP (BQ `CURRENT_DATE('America/Sao_Paulo')`), para que nenhum dia sem publicação mostre linhas. Prova: em /tmp, publicar D, rodar D+1 com um erro forçado (layout inválido no arquivo, run_pipeline.py:116-117) e consultar a view. Hoje ela mostra as linhas de D.
- **BR-AUD-14 MÉDIA (eng-infra + eng-dados) — a view BQ não tem as garantias da SQLite.** Faltam `valor > 0`, a unicidade de (seller_id, data_repasse) e `data_publicacao >= data_repasse`: o BQ não impõe CHECK nem PK (main.tf:114-123), e a carga não existe (E-6). Sugestão: acrescentar `AND p.valor_publicado_cent > 0` às duas views (deixa a PR-05 explícita e remove o ramo negativo morto de 00_:112) e especificar a carga como dona dessas invariantes, com teste no BQ.
- **BR-AUD-15 BAIXA (regras-negocio) — a Verificação da BR-004 não detecta nada no SQLite** (ver §1.1). Nova verificação proposta: `SELECT * FROM view_repasse_parceiro WHERE valor_repasse LIKE '-%' OR CAST(valor_repasse AS NUMERIC) <= 0`. No BQ basta `valor_repasse <= 0`. Atualizo o catálogo quando o líder pedir INGERIR.
- **BR-AUD-16 BAIXA (regras-negocio) — o texto da PR-12 está desatualizado em relação à E-5.** Ele diz `ROUND(repasse_cent/100.0, 2)`, mas o código usa texto exato via printf. Atualizar no catálogo.
- **BR-AUD-17 MÉDIA (eng-dados; pergunta ao negócio) — ajuste que não cabe fica pendente sem alerta.** O HAVING em 30_:56 deixa pendente, sem `log_alerta` e sem prazo, o ajuste maior que a próxima linha do seller, e também o do seller que não tem mais linha positiva (descredenciado, por exemplo). A PR-13 diz "na próxima publicação". Pergunta 1 abaixo.
- **BR-AUD-18 BAIXA (eng-orquestracao) — `registrar_arquivo_ausente` não passa `--dir-liquidacao`** (dags/repasse_diario.py:180-181). Hoje funciona por coincidência: `[adquirente] pasta_local` (pipeline/config.ini:10) aponta para a mesma pasta de DIR_LIQUIDACAO. Essa execução registra ajustes (10_:95, `s.ultima`), então ler outra pasta geraria ajuste espúrio. Passar o mesmo parâmetro que `rodar` passa.

## 5. Perguntas (não são decisão minha; vão para o líder)
1. (BR-AUD-17, PR-13) O desconto de chargeback pós-pagamento maior que o próximo repasse do seller fica pendente até caber, divide-se entre várias publicações ou vira saldo devedor informado? Precisa de alerta ao Financeiro?
2. (BR-AUD-12, BR-020) Venda que sai da quarentena depois de o seu dia ter sido publicado deve ser paga como ajuste na próxima publicação?
3. (BR-AUD-13) Na manhã em que a execução falha com o arquivo presente, a view deve ficar vazia (como no dia sem arquivo)? A PR-11 só cobre a ausência do arquivo.

## 6. Não verificado
`tests/cenario_publicacao.py`, `run_tests.py`, terraform e parse da DAG: nenhum foi executado por mim (sem shell). BR-AUD-12 e BR-AUD-13 foram deduzidos pela leitura, cada um com a prova sugerida acima. BR-011/BR-014 (IAM), BR-015 e BR-018: não reconferidos nesta iteração; valem os relatos do build.

<!-- squad:resumo
status: CONCLUIDO_COM_LACUNAS
achados: C=0 A=1 M=3 B=3
categorias: regra-violada, publicacao, pagamento-duplicado, contrato-dados, verificacao-ineficaz
cmds: ok=0 falha=0 nv=4
-->
