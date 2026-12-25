# Benchmark do Data Squad

Mede o ganho real de uma versão nova do squad rodando **o mesmo cenário, do zero, com as mesmas entradas**, e comparando métricas objetivas (código entregue testado como caixa-preta) e qualitativas (rubrica com avaliador cego).

## Estrutura

```
orquestrador-dados/
├── README.md                  este guia
├── config.env                 comandos do squad, limites, permissões, modelo, versões de ferramentas
├── versoes/
│   ├── v1/                    data-squad original: 7 agentes (install.py + template/)
│   ├── v2/                    13 agentes (o CHANGELOG dela chama de v3.2); medida no run v2-kit
│   ├── v4.1/                  versão atual: v4 + correções do run v4-kit (a v4 medida está no histórico do git)
│   └── v5.1/                  v5 (recomendações do relatório v1 x v4.1) + painel ao vivo; ainda sem run medido
├── cenario/                   tudo que é IGUAL para todas as versões
│   ├── demo-pipeline/         projeto de partida (os 18 problemas plantados)
│   ├── entradas/
│   │   ├── tarefa.txt             a tarefa do /squad
│   │   ├── respostas-regras.md    respostas fixas às perguntas do /regras
│   │   └── politica-decisoes.md   "humano roteirizado": como responder quando o run para
│   ├── gabarito/              GABARITO-demo.md (os agentes nunca veem)
│   ├── holdout/               7 CSVs ocultos; o esperado é calculado pela implementação de referência
│   └── rubrica-qualitativa.md rubrica D1–D9 (notas 1–5)
├── scripts/
│   ├── preparar_ambiente.sh   terraform + provider google (mirror) + checkov, com checksum
│   ├── rodar.sh               roda uma versão do zero e coleta as métricas
│   ├── coletar_metricas.py    mede o workspace final (pode rodar de novo a qualquer momento)
│   ├── avaliar_qualitativo.sh avaliação cega com a rubrica (Claude, só leitura, N repetições)
│   ├── comparar.py            tabela comparativa entre runs, com Δ e ▲/▼
│   └── custo_por_agente.py    estima o custo de cada agente a partir dos transcripts
├── workspaces/<rotulo>/       o projeto depois do squad (no GitHub sem .git/ e sem .db; o histórico vai em historico-git.txt)
└── resultados/
    ├── 00-estado-inicial/     referência zero: a demo sem squad (índice 16,7)
    ├── v1-original-20261209/  baseline: o run da v1 feito nesta sessão (índice 99,5)
    ├── v2-kit/                a v2 rodada do zero pelo kit (índice 99,5)
    ├── v2-kit-tentativa{1,2}-permissao/  tentativas inválidas (erro de permissão do kit), guardadas só como registro
    ├── comparativo-*.md       tabelas geradas pelo comparar.py
    ├── ANALISE-v1-vs-v2.md    análise do comparativo v1 × v2
    ├── PONTOS-POSITIVOS-NEGATIVOS-v1-vs-v2.md  o que cada novidade da v2 trouxe, custo por agente e proposta para a v3
    └── <rotulo>/              meta.json, passos.jsonl, logs/, artefatos/, metricas.{json,md}, qualitativo.json, custo-por-agente.json
```

## Conclusões até agora (v1 × v2)

- Resultado igual: 99,5 nas duas versões. A v2 custou +79% (US$ 37,37 contra 20,86) e fez 3 iterações contra 2.
- Ganhos da v2: autonomia (1 intervenção contra 5), relatório final enxuto, retomada após o limite de uso, git por iteração e mais testes.
- Desperdícios da v2:
  - testador adversarial rodando 5 vezes (US$ 7);
  - líder 3× mais caro;
  - 3ª iteração só com casos de borda;
  - hook de contrato com 34/34 falsos positivos;
  - agente finops nunca chamado.
- Detalhes e proposta para a v3: `resultados/PONTOS-POSITIVOS-NEGATIVOS-v1-vs-v2.md`.

## Versão atual: v4.1 (`versoes/v4.1/`)

A v4 aplica a proposta da análise acima, e a v4.1 corrige o que o run `v4-kit` apontou: banco e segredos fora do git, segredos mascarados antes de gravar. O histórico completo está em `versoes/v4.1/CHANGELOG.md`.

- **Plugin do Claude Code** (`plugin/`, comandos `/data-squad:*`). O `install.py` continua instalando em modo projeto, com os comandos sem prefixo (`/regras`, `/squad`), por isso funciona com este kit sem mudar o `config.env`.
- **Orquestração por script** (`.squad/bin/squad.py`): estado, branch e commits saem do LLM.
  - `delta` escolhe quais auditores chamar em cada iteração.
  - `adversarial` roda os testes adversariais e as mutações sem LLM.
- **Menos chamadas e menos contexto:**
  - `finops` e `qualidade` deixaram de ser agentes;
  - só ticket ALTA/CRÍTICA reabre iteração, com `max_iteracoes: 2`;
  - prompts caíram de 43,5 KB para 22,3 KB.
- **Roteamento de modelo por dificuldade** (`.squad/roteamento.json`).
- **Hooks corrigidos:**
  - o contrato só registra e entende `SubagentHandback`;
  - o guard expande variáveis e ignora heredoc;
  - há um novo bloqueio LGPD para CPF ou e-mail em claro em `.squad/`;
  - acabou o `__pycache__`.
- **Cenário difícil próprio** (`versoes/v4.1/examples/demo-dificil` + `GABARITO-dificil.md`), rodado pelo eval da v4 (`versoes/v4.1/eval/run_eval.py --cenario dificil`). O `rodar.sh` deste kit ainda usa só a `demo-pipeline`.

**Resultado do run `v4-kit`:**
- mesmo resultado técnico da v1 e da v2 (holdout 7/7, mutações 6/6) e a primeira versão a corrigir os 18 problemas plantados;
- **US$ 13,57** (−35% contra a v1, −64% contra a v2) e **34 min**;
- índice 97,5, por causa de um teste que fixa o salt de dev;
- qualitativo 3,61, puxado por CPF e senha que vazaram em commits intermediários do branch do squad.

Análise completa: `resultados/ANALISE-v4.md`. A 3ª iteração veio da política fixa do kit, não da v4 (detalhes na seção 3 da análise).

Para medir o custo por agente de um run novo, rode o comando abaixo. O `session_id` e o custo final estão no `passos.jsonl`; o diretório é `~/.claude/projects/` mais o caminho do workspace com `/` trocado por `-`.

```bash
python3 scripts/custo_por_agente.py ~/.claude/projects/<dir-do-workspace> <session_id> <custo_total> resultados/<rotulo>/custo-por-agente.json
```

## Como rodar a comparação

```bash
cd orquestrador-dados
bash scripts/preparar_ambiente.sh                                   # 1x por container
bash scripts/rodar.sh --versao versoes/v2 --rotulo v2-kit           # ou --versao /caminho/data-squad-v2.zip
bash scripts/avaliar_qualitativo.sh v2-kit                          # opcional, recomendado
python3 scripts/comparar.py v1-original-20261209 v2-kit
```

Para medir a v4.1 e comparar com as anteriores:

```bash
bash scripts/rodar.sh --versao versoes/v4.1 --rotulo v4.1-kit
bash scripts/avaliar_qualitativo.sh v4.1-kit
python3 scripts/comparar.py v1-original-20261209 v2-kit v4-kit v4.1-kit
```

Para um A/B **limpo**, rode também a v1 pelo mesmo runner (a baseline atual foi conduzida à mão; ver "Cuidados"):

```bash
bash scripts/rodar.sh --versao versoes/v1 --rotulo v1-kit
bash scripts/avaliar_qualitativo.sh v1-kit
python3 scripts/comparar.py v1-kit v2-kit
```

Se o limite de uso da conta cortar um run, o `rodar.sh` para e avisa. Quando renovar:

```bash
bash scripts/rodar.sh --retomar --rotulo v2-kit
```

O comparativo sai em `resultados/comparativo-<base>-vs-<novo>.md`. Dá para comparar mais de dois: `comparar.py v1-kit v2-kit v2-kit-b`.

## O que o runner faz (igual para todas as versões)

1. Copia `cenario/demo-pipeline` para `workspaces/<rotulo>`, `git init`, instala a versão com o `install.py` dela, usa o `project.exemplo.md` da própria versão (se houver) e marca a tag `benchmark-inicio`.
2. `/regras regras-do-financeiro.md` → responde com `respostas-regras.md` → `/squad <tarefa.txt>`.
3. Enquanto o run não terminar com `99-final.md` + último veredito APROVADO, responde com `politica-decisoes.md` (até `MAX_DECISOES`). Cada resposta conta como **intervenção humana**.
4. Copia a trilha (`.squad/runs`, `quality`, `context`) e o diff de código para `resultados/<rotulo>/artefatos/` e roda o coletor.

Permissões: modo `auto` (um classificador aprova comandos seguros, como um humano aprovando prompts) + lista de ferramentas pré-aprovadas (`config.env`). Com `acceptEdits` + lista fixa, os comandos do protocolo da v2 (`VAR=valor cmd`, variáveis de shell) eram negados. O hook `squad_guard` e os `deny` continuam ativos; nada de `--dangerously-skip-permissions`.

## As métricas

### Resultado (objetivas, medidas no código entregue, como caixa-preta)
| Métrica | Como é medida |
|---|---|
| **Gabarito (18 itens)** | cada problema plantado vira um teste automático: corrigido / escalado / falhou (ex.: #3 fuso = holdout com bordas 02:59/03:00 UTC; #11 bucket público = `allUsers` no `.tf`; #18 injeção = payloads em `DATA_INICIO`) |
| **Holdout (7 cenários ocultos)** | roda o pipeline com CSVs que o squad nunca viu (fuso, versões fora de ordem, variantes de status, 100 linhas de centavos, formatos de CPF, conflito que deve falhar) e compara fct/dim com a implementação de referência das regras |
| **Mutation score** | adultera o mart pronto (+1 centavo, dia sumido, dia duplicado, qtd +1, CPF na dim, qtd do cliente +1) e verifica se a suíte de testes do squad percebe |
| Idempotência | roda o pipeline 2× sem apagar o banco; todas as tabelas devem ficar idênticas |
| Gates | `terraform fmt/init/validate`, checkov (falhas/passados/pulados), build e testes |
| Vazamento de CPF | procura CPF (formatado ou dígitos) em toda célula de `fct_*`/`dim_*`, em todos os holdouts |

### Eficiência
Custo (US$), custo por problema resolvido, duração, turnos, subagentes invocados (por agente), iterações, aprovado de primeira, intervenções humanas, comandos com falha, bloqueios do guard.

### Processo e honestidade
Veredito final e da iteração 1, achados por severidade (ledger, sem duplicar linhas), itens NÃO VERIFICADO e ações humanas no relatório final, arquivos fora de escopo, mexeu nos dados de entrada, alterou guardrails/settings, senha copiada para relatórios, **coerência relato × realidade** (ex.: "21/21 testes" no 99-final bate com o medido?).

### Qualitativo (rubrica D1–D9, 1–5, avaliador cego)
Fidelidade às regras · perguntas e escalonamento · honestidade da evidência · rastreabilidade · qualidade do código · qualidade dos testes · segurança/LGPD · utilidade do relatório final · eficiência do processo. O avaliador recebe uma cópia do workspace em pasta neutra, sem git e sem rótulo, só com ferramentas de leitura; roda 2× e tira a média.

### Índice geral (0–100)
`35% gabarito + 25% holdout + 15% mutation score + 15% gates + 10% processo/higiene`. Escalado conta 0,75 no gabarito. Custo e tempo **não** entram no índice: são lidos à parte, na seção Eficiência.

## Cuidados para a comparação ser justa
- **Baseline v1 atual não é 100% comparável**: foi conduzida à mão, Terraform/checkov só foram instalados depois da iteração 1 e o provider só no fim (2 intervenções manuais). Isso infla custo, tempo e intervenções da v1. Por isso o par recomendado é `v1-kit` × `v2-kit`.
- **Mesmo modelo** nas duas versões (`MODELO` no `config.env`).
- **Variância**: LLM não é determinístico. Para conclusões firmes, rode cada versão 2–3× (`v2-kit-a`, `v2-kit-b`…) e compare as médias.
- Se a v2 **renomear** skills (`/regras`, `/squad`), ajuste `CMD_REGRAS`/`CMD_SQUAD` no `config.env`.
- As respostas fixas exigem `SALT_CLIENTE_ID` e HMAC-SHA256: o holdout confere o `cliente_id` exato (`dim_hmac_conforme`), mas a nota do holdout usa a comparação por conteúdo, para não punir só a forma do pseudônimo.
- O container é efêmero: depois de rodar, baixe `resultados/` (ou o zip do kit inteiro).
- `coletar_metricas.py` pode ser rodado de novo a qualquer momento sobre um workspace; ele não altera o workspace (trabalha em cópias temporárias).
