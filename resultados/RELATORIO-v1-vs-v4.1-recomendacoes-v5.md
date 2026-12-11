# v1 × v4.1: relatório comparativo e recomendações para a v5

Base: todos os runs medidos até agora.

| Cenário | v1 | v2 | v4 / v4.1 |
|---|---|---|---|
| **demo-pipeline** (18 problemas plantados) | 99,5 · US$ 20,86 | 99,5 · US$ 37,37 | v4: 97,5 · **US$ 13,57** |
| **desafio repasse** (ata com conflitos, parceiro externo, DAG) | **84,4%** · US$ 28,74 | — | v4.1: 75,6% · **US$ 22,06** |

Notas do repasse: avaliador ajustado só para achar a tabela certa (ver `desafio-repasse/COMPARATIVO-v1-vs-v4.1.md`). Por substância: v1 95,6%, v4.1 91,1%. n = 1 por versão em cada cenário.

---

## 1. Como eu leio a comparação

**A v1 não teve nota maior por ser mais simples. Ela venceu por dois motivos pontuais, e a v4.1 venceu no custo por um motivo estrutural.**

### Onde está a diferença de nota no repasse (−8,8 pontos da v4.1)

| Item do avaliador | Peso | v1 | v4.1 | Causa real |
|---|---|---|---|---|
| D7, view da PagaFácil com os 7 repasses | 2 | ✅ | ❌ | **Interpretação da regra.** A v4.1 catalogou "PagaFácil só lê os repasses do dia" e publica só o que vence no dia da execução; com o lote vencendo de 03/12 a 20/12, a view fica vazia. A v1 publica todos os repasses calculados da data D. |
| D6, liquidação órfã em quarentena | 2 | ✅ | ❌ | Formal: a v4.1 guardou a órfã em `liquidacao_orfa`, não numa tabela "quarentena". O conteúdo está certo. |
| T3/T4, mutações | 2 | ½ | ❌ | Formal nas duas: as constraints barram a mutação, e o avaliador conta isso como "não aplicada". |

Fora isso, as duas acertam o núcleo: **8/8 repasses**, plano na data da venda, taxa por parcela, linha reenviada, chargeback, USD e venda sem liquidação em quarentena, S04 retido, contratos de BI e Financeiro preservados. As duas também deixaram passar a injeção de SQL na exportação e a DAG antiga.

**Conclusão:** a nota maior da v1 vem de **uma decisão de interpretação** (D7) e de detalhes de forma. Não vem de a v1 construir melhor.

### Onde está a diferença de custo (−23% da v4.1)

| | v1 | v4.1 |
|---|---:|---:|
| regras-negocio | **8,41** (1 agente retomado o run inteiro) | 3,30 (7 chamadas curtas) |
| eng-dados | **8,04** (1 agente retomado nas 2 iterações) | 5,07 (2 chamadas novas) |
| Líder | 4,47 | 3,43 |
| Revisor | 3,63 | 3,37 |
| Agentes que a v1 não tem | — | 5,80 (adversarial 2,01 · orquestração 1,14 · documentador 1,09 · perfilador e explorador 0,56 · …) |

**A v1 gasta mais porque reaproveita o mesmo agente ao longo do run.** O contexto acumula: cada nova mensagem relê tudo. Só o regras-negocio e o eng-dados somam US$ 16,45, 57% do run.

A v4.1 abre um agente novo por etapa, com contexto curto e cache. Ela paga US$ 5,80 em agentes extras e **ainda** sai US$ 6,68 mais barata.

### O que nenhum número mostra
- **O revisor da v4.1 foi mais fundo.** Ele achou e provou por execução o RT-21 (pagamento em dobro se a execução quebra no meio).
- A view da v1 usa o **mesmo padrão** (`WHERE data_ref = MAX(data_ref)`), então o mesmo risco provavelmente existe nela. O revisor da v1 não apontou.
- "Nota maior" na v1 também quer dizer "menos problema encontrado", e não necessariamente "menos problema".
- **A v1 perguntou mais** temas de nível B: venda sem liquidação, arredondamento, UTC. Isso protege a nota em cenários com regra ambígua.
- **A v4.1 é mais operável:** commit por iteração, retomada depois de pausa ou limite, ledger por agente, segredos mascarados, `.gitignore` correto. A v1 terminou o run **sem nenhum commit**.

---

## 2. Pontos fortes e fracos

### v1 (7 agentes, protocolo curto)

**Fortes**
- **Perguntas:** a ingestão de regras é mais curiosa. Fez 13 perguntas na 1ª rodada, cobrindo 10 dos 11 temas. Achou a injeção de SQL já na leitura das regras.
- **Contrato eng-dados × eng-infra:** o eng-infra apontou cedo que a view lia a tabela "ao vivo" e propôs uma tabela de publicação gravada só pela DAG. Esse desenho é o que acerta o D7.
- **Publicação:** particionada por data D, com histórico do que foi publicado (`hist_publicacao_*`).
- **Lição registrada:** o próprio líder anotou "comparar os relatórios do eng-infra e do eng-dados antes das auditorias".
- **Protocolo simples:** líder e agentes têm menos regras para seguir.

**Fracos**
- **Custo por contexto acumulado:** reaproveitar o mesmo agente entre etapas e iterações.
- **Auditor de regras só lê:** "não consegue executar comandos", então não prova nada.
- **Git:** sem commit por iteração e sem rastreabilidade.
- **Turno do líder:** encerrou com um subagente ainda rodando, e precisou de um "continue".
- **Riscos aceitos sem dono:** o fechamento "aprovado com riscos aceitos" não tem dono nem prazo.
- **Viu e não consertou:** achou a injeção de SQL e deixou "para a segurança", que não corrigiu.
- **Build declarado não produz tudo:** o `run_pipeline.py` sozinho não gera as tabelas de repasse. Um avaliador externo vê 38,6%.

### v4.1 (11 agentes + `squad.py`)

**Fortes**
- **Custo** (−23% no repasse, −35% no demo-pipeline contra a v1), com agente novo por etapa e roteamento de modelo (Sonnet para perfil, impacto e docs).
- **Orquestração por script:** estado, branch, commits, ledger e orçamento. O `/squad-retomar` funcionou depois da pausa.
- **Reauditoria por delta:** na iteração 2, só os agentes com algo a revisar.
- **Revisor que executa e prova:** achou o RT-21, o defeito mais grave do desafio.
- **Mais testes** (51 contra 24) e mutações por script.
- **Teto de 2 iterações + backlog:** evitou a 3ª iteração que inflava a v2.
- **Higiene:** segredos mascarados antes de gravar, `.gitignore` com `*.db` e `.env`, hook de contrato sem falso alarme.

**Fracos**
- **Leitura literal de regra sem checar no dado:** "só os repasses do dia" virou uma view vazia no lote de exemplo. Nenhum agente testou se a entrega tinha linhas no cenário real.
- **Agentes com pouco retorno neste desafio:**
  - testador adversarial (US$ 2,01): nenhum achado ALTA;
  - orquestração (US$ 1,14): achados só MÉDIA;
  - documentador (US$ 1,09).
- **Modos de falha descobertos tarde:** o RT-21 só apareceu na iteração 2. Era evitável no plano.
- **Auditorias limitadas ao delta:** a injeção de SQL no código antigo passou sem ninguém ver.
- **Menos perguntas B** do que a v1: venda sem liquidação virou premissa; arredondamento e UTC não foram perguntados.

---

## 3. Quem trouxe valor (por achado ALTA)

| Agente | Repasse v1 | Repasse v4.1 | demo-pipeline (v2/v4) | Veredito |
|---|---|---|---|---|
| regras-negocio (auditor) | 2 ALTA | **4 ALTA**, incluindo a origem do RT-21 | REV-001 (v2) | **Essencial** |
| revisor (executando) | confirmou 2 | **6 ALTA confirmadas** | decisivo nas duas | **Essencial** |
| seguranca | **2 ALTA** | 1 ALTA | sim | **Essencial**, mas varrendo o repositório, não só o delta |
| eng-infra | apontou o defeito da view | 1 ALTA | — | Essencial |
| testador-adversarial (LLM) | — | 0 ALTA | v2: 3 MÉDIA | **Baixo retorno**: virar script + checklist |
| eng-orquestracao | — | só MÉDIA | v2: casos de borda | Só quando a tarefa tem DAG, e 1 vez |
| perfilador / explorador | — | baratos, com fatos úteis | baratos | Manter (Sonnet) |
| documentador | — | US$ 1,09 | US$ 0,33 a 0,82 | Manter barato (Sonnet, 1 vez) ou juntar ao final do líder |
| qualidade | US$ 0,96 | script | — | Script (como na v4.1) |

---

## 4. Recomendações para a v5

**Base: v4.1** (custo e operação). Trazer da v1 o que deu nota e acrescentar 4 controles baratos contra as falhas que as duas versões tiveram.

### Manter (da v4.1)
1. **`squad.py`:** estado, branch, commit por iteração, ledger, orçamento, `/squad-retomar`.
2. **Agente novo por etapa**, nunca o mesmo agente retomado entre etapas ou iterações. É a maior alavanca de custo: a v1 perdeu cerca de US$ 9 a 10 só com isso.
3. **Reauditoria por delta** e **máximo de 2 iterações**, com MÉDIA/BAIXA indo para o backlog.
4. **Roteamento de modelo:**
   - **Opus:** eng-dados, revisor, regras (auditor) e segurança;
   - **Sonnet:** perfilador, explorador, orquestração, documentador e ingestão inicial de regras.
5. **Higiene:** segredos mascarados, `.gitignore`, contrato que só registra, guard que expande variáveis.
6. **Revisor que prova por execução.**

### Trazer da v1
7. **Ingestão de regras "curiosa":** pedir explicitamente que cada regra com mais de uma leitura possível vire pergunta com opção recomendada, e que as perguntas cubram dinheiro, prazo, terceiros, moeda, arredondamento e escopo. A v1 cobriu 10 de 11 temas na 1ª rodada; a v4.1, 8.
8. **Checagem cruzada eng-dados × eng-infra antes das auditorias:** o líder compara os contratos (tabela, colunas, quem publica). A v1 registrou isso como lição.
9. **Publicação particionada por data D, com histórico do que foi publicado:** padrão da v1, que acertou o D7.

### Acrescentar (controles baratos que teriam evitado as falhas das duas)
10. **Tabela de modos de falha no plano**, antes do build: execução que quebra no meio, reexecução, arquivo atrasado, evento depois da publicação. Para cada um, o comportamento esperado e o teste. Custa cerca de US$ 0,30 a 0,50 e teria evitado o RT-21 (v4.1) e os RA-1/RA-2 (v1), ou seja, a iteração 2 nos dois casos.
11. **Teste "a entrega não pode ser vazia no lote de exemplo":** toda tabela ou view de consumo precisa ter linhas no cenário de dev, ou um motivo registrado. Teria pegado o D7 da v4.1.
12. **Segurança varre o repositório inteiro 1 vez por run**, com padrões conhecidos: f-string em SQL, `datetime.now()` em DAG, segredo em arquivo. Nas iterações seguintes, só o delta. As duas versões deixaram passar a injeção da exportação.
13. **"Viu, vira ticket":** achado fora do escopo ganha ticket com dono, em vez de "fica para a segurança".
14. **O gate `data.build` reproduz a entrega completa:** um comando gera todas as tabelas entregues. As duas versões falharam nisso para um avaliador externo.
15. **Riscos aceitos só com dono e prazo**, senão não fecha como "aprovado".

### Tirar ou reduzir
16. **testador-adversarial como agente LLM:** o eng-dados escreve os testes adversariais a partir de um checklist (reconciliação independente, mutações-padrão), e o `squad.py adversarial` executa. Chamar o agente só no modo G com dinheiro, 1 vez. Economia: cerca de US$ 1,5 a 2.
17. **eng-orquestracao:** só quando a tarefa cria ou altera DAG, 1 vez, em Sonnet. Economia: cerca de US$ 0,5 a 1.
18. **documentador:** Sonnet, 1 vez, só com o que mudou. Ou vira uma seção do `99-final.md` escrita pelo líder. Economia: cerca de US$ 0,5.
19. **Protocolo do líder:** cortar o que o `squad.py` já faz. Meta: líder abaixo de US$ 3.

### Estimativa para a v5 no desafio repasse
| | US$ |
|---|---:|
| v4.1 medida | 22,06 |
| − adversarial, orquestração e documentador enxutos (16 a 18) | −2,5 a −3,5 |
| + modos de falha, entrega não vazia e varredura de segurança (10 a 12) | +0,8 a +1,2 |
| − iteração 2 evitada pelos controles 10 e 11 (meta) | −6 a −8 |
| **v5 estimada** | **cerca de US$ 11 a 15** |

**Nota esperada:** os acertos da v4.1, mais o D7 (view com linhas), mais a injeção de SQL corrigida pela varredura (S3). Isso dá cerca de **85 a 90% no avaliador ajustado** e mais de 95% por substância, com chance real de **aprovar em 1 ou 2 iterações**.

Estimativas, não medições. Validar rodando a v5 nos 2 cenários, 2 vezes cada.

---

## 5. Antes de concluir de vez (benchmark)
- **Corrigir o avaliador do repasse:**
  - rodar o `data.build` declarado no `project.md`;
  - achar a tabela pelo nome declarado ou por todos os candidatos;
  - converter `_cent`/`_centavos`;
  - aceitar e-mail de conta de serviço vindo de `*.tfvars`;
  - contar mutação barrada por constraint como detectada.

  Hoje ele erra para as duas versões, em lugares diferentes.
- **Decidir a regra do D7 no gabarito:** "a PagaFácil vê todos os repasses calculados" ou "só os do dia"? A ata permite as duas leituras. Se for intencional, vale manter: mede se o squad pergunta.
- **Rodar n = 2 por versão e por cenário** antes de cortar agentes. Custo e nota variam de um run para outro.
