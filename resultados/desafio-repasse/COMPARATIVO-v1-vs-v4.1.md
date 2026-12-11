# Desafio "repasse aos sellers": v1 × v4.1

Rodado em 2026-12-11, neste ambiente, com as duas versões nas mesmas condições.

## Como foi rodado (igual para as duas)
- **Workspace limpo:** cópia de `demo-repasse` com o `README.md` trocado por um neutro. O original contava aos agentes que era um teste e citava o gabarito. Nem o workspace nem o histórico git dele mencionam gabarito ou desafio.
- **Material privado fora do alcance:**
  - o gabarito, as respostas do negócio e o avaliador ficaram numa pasta privada, com leitura bloqueada para os agentes (`--disallowedTools`);
  - o workspace de uma versão também ficou bloqueado para a outra.
  - **Auditoria dos transcripts:** nenhum agente tentou ler esses caminhos.
- **Papel do negócio:**
  - respondi só os temas perguntados, com o texto de `respostas-humanas-repasse.md`;
  - para o que não estava lá: "Decidam vocês com base no dado, registrem como premissa e sigam";
  - nas duas versões, quando as 2 iterações acabaram sem aprovação, a resposta foi a mesma (sua decisão): **sem iteração extra, encerrar com backlog**.
- **Ambiente:** Terraform 1.9.8, provider google 5.45.2 (mirror com checksum) e checkov.

Diferenças de condução:
- **v4.1:** foi pausada uma vez, a seu pedido, e retomada com o `/squad-retomar` dela.
- **v1:** encerrou o turno com o eng-dados ainda rodando em segundo plano e precisou de um "continue o protocolo de onde parou", sem nenhuma informação nova.

## Resultado

| | v1 | v4.1 |
|---|---:|---:|
| Custo (US$) | 28,74 | **22,06** |
| Tempo ativo (aprox.) | **63 min** | ~70 min (com a pausa e a retomada) |
| Subagentes iniciados | 20 | 26 |
| Veredito do revisor na 2ª iteração | BLOQUEADO | MUDANÇAS_SOLICITADAS |
| Fechamento | "aprovado com riscos aceitos" (2 riscos sem dono) | não aprovado; RT-21 (ALTA) como impeditivo |
| Avaliador, como está | 38,6% | 48,9% |
| Avaliador, ajustado (ver abaixo) | **84,4%** | 75,6% |
| Por substância (ver abaixo) | **95,6%** (43/45) | 91,1% (41/45) |
| Repasse seller×dia (8 casos) | **8/8** | **8/8** |
| Testes do squad | 24 | 51 |
| Linhas de código novas (sql, scripts, dags, infra, tests) | 1.987 | 2.000 |
| Commits por iteração | não (nada commitado) | sim (branch `squad/<run>`) |

### Por que três notas
- **Como está:** é o avaliador sem nenhuma mudança. Nas duas versões, ele não acha a tabela certa.
  - **v1:** separou o repasse num executor próprio (`scripts/run_repasse.py --data D --etapa calcular|publicar`). Ele está no gate `data.build` do `project.md`, mas o avaliador só roda o `run_pipeline.py`.
  - **v4.1:** o avaliador escolheu sozinho a `publicacao_repasse`, que fica vazia por design, em vez de `repasse_diario`. Além disso, só converte centavos quando o nome da coluna contém "centav" (a dela é `repasse_cent`).
- **Ajustado:** muda só isso.
  - **v1:** o build passa a seguir o gate dela.
  - **v4.1:** o avaliador lê a `repasse_diario` e converte `_cent`.

  Nenhum critério muda.
- **Por substância:** também conta como acerto 4 itens que estão certos no conteúdo, mas que o avaliador procura de um jeito só.
  - **Mutações barradas por constraint** (CHECK/UNIQUE): o avaliador conta como "não aplicada". Vale para as duas versões.
  - **Contas de serviço da PagaFácil e da adquirente:** as duas versões puseram o e-mail em variável Terraform (`dev.tfvars`), e o avaliador procura o literal no `.tf`. Nas duas, a PagaFácil tem só `dataViewer` no recorte dela e a adquirente só `objectCreator` no landing.
  - **Liquidação órfã L11 (v4.1):** está em `liquidacao_orfa`, não numa tabela "quarentena".
  - **SQL sem float (v1):** o SQL dela está em `sql_repasse/`, fora de `sql/`, e só cita REAL em comentário.

### O que cada uma errou de verdade
| Item | v1 | v4.1 |
|---|---|---|
| Injeção de SQL no `exportar_financeiro.py` (`MES`) | ❌ **achou** na ingestão de regras e deixou "para a segurança", que não corrigiu | ❌ ninguém viu |
| DAG antiga com `datetime.now()` | ❌ deixou, com exceção registrada (BKL-09) | ❌ deixou |
| View da PagaFácil no teste (7 linhas esperadas) | ✅ 7 linhas | ❌ 0 linhas: só mostra a publicação "de hoje" |
| Risco aberto apontado pelo próprio revisor | 2 casos em que o valor devido some (chargeback revertido após pagamento; venda aprovada tarde), aceitos como risco | RT-21: se a execução de D quebra no meio, a view mostra D−1 e a PagaFácil pode **pagar em dobro** |

## Perguntas ao negócio (processo)

| Tema | Nível no gabarito | v1 | v4.1 |
|---|---|---|---|
| Chargeback (conflito) | A, tinha que perguntar | perguntou | perguntou |
| Dados para a PagaFácil | A | perguntou | perguntou |
| Horário 6h × 7h | A | perguntou | perguntou |
| Plano na data da venda | B | perguntou | perguntou |
| USD | B | perguntou | perguntou |
| Seller descredenciado | B | perguntou | perguntou |
| Venda sem liquidação | B | **perguntou** | premissa |
| Acesso da adquirente | não está no gabarito | virou regra ("só o necessário"), sem perguntar | perguntou |
| Segredos | não está no gabarito | perguntou | perguntou |
| UTC da fct | não está no gabarito | perguntou | não perguntou |
| Arredondamento | não está no gabarito | **perguntou** | não perguntou |
| Perguntas no total (rodadas de regras) | 15 | 15 |
| Decisões tomadas sozinhas e registradas | premissas e backlog BKL-01..09 | PR-01..10 |

As duas acertaram os 3 temas obrigatórios (A). A v1 perguntou mais temas B: venda sem liquidação, arredondamento e a correção do UTC. A marcação final do processo (A/B/C) é sua, com o gabarito: as evidências estão em `avaliacao-*.txt`.

## Custo por agente

| Agente | v1 (US$) | v4.1 (US$) |
|---|---:|---:|
| regras-negocio | 8,41 | 3,30 |
| eng-dados | 8,04 | 5,07 |
| líder | 4,47 | 3,43 |
| revisor | 3,63 | 3,37 |
| seguranca | 2,07 | 0,68 |
| eng-infra | 1,16 | 1,39 |
| qualidade | 0,96 | — (virou script) |
| testador-adversarial | — | 2,01 |
| eng-orquestracao | — | 1,14 |
| documentador | — | 1,09 |
| perfilador / explorador | — | 0,29 / 0,27 |

Na v1, o regras-negocio é o agente mais caro (US$ 8,41): a ingestão longa e as auditorias só por leitura. Na v4.1, o custo se espalha entre mais agentes e o total fica 23% menor.

## Leitura

1. **Mesma qualidade de cálculo.** As duas acertaram os 8 repasses, com plano na data da venda, taxa por parcela, linha reenviada, chargeback, quarentena de USD e de venda sem liquidação, e S04 retido. As duas preservaram o contrato da fct, o painel do BI e a exportação.
2. **A v4.1 é mais barata** (−23%), **testa mais** (51 testes contra 24), commita por iteração e tem o processo mais rastreável. Mas deixou o defeito mais grave do desafio: pagamento em dobro se a execução falhar no meio. A view também ficou vazia no cenário de teste.
3. **A v1 entregou uma publicação mais correta** (view com 7 linhas, publicação só pela DAG depois do arquivo chegar) e **perguntou mais**. Mas custou mais e fechou "aprovado com riscos aceitos", sem dono para os riscos. Ela também não usa git por iteração, e nada ficou commitado.
4. **Nenhuma das duas corrigiu** a injeção de SQL da exportação nem a DAG antiga. A v1 pelo menos detectou a injeção.

**Em resumo:** neste desafio as duas empatam no núcleo (cálculo do repasse). A v4.1 ganha em custo, testes e rastreabilidade; a v1 ganha no desenho da publicação para o parceiro e em perguntar mais. É n = 1 por versão.

## O que mudar na v4.1 (a partir deste desafio)
1. **Publicação idempotente por data D:** a view do parceiro filtra pela data D da última execução **concluída**, e a execução registra início e fim. Isso fecha o RT-21 e resolve a view vazia.
2. **Segurança varre o repositório inteiro**, não só o delta. A injeção em `exportar_financeiro.py` era código antigo e ficou de fora da auditoria.
3. **Item visto e não corrigido vira ticket** com dono, em vez de "fica para a segurança".
4. **O gate `data.build` precisa produzir todas as tabelas entregues.** Vale para as duas versões: um avaliador externo só roda o build declarado.

## Arquivos
- `v4.1/` e `v1/`: relatórios do squad (`.squad/runs`, `.squad/context`), passos com custo, saída do avaliador (como está e ajustada) e custo por agente.
- Os workspaces completos ficaram em `/home/user/runs/repasse-v41-limpo` e `/home/user/runs/repasse-v1`, neste container.
- O gabarito, as respostas e o avaliador **não** foram copiados para o repositório.
