# Data Squad

Um time de 11 agentes do Claude Code para projetos de dados. Você descreve a tarefa; eles entendem as regras, planejam, escrevem SQL, infraestrutura e agendamento, testam, revisam e deixam tudo num branch para você aprovar.

Serve para qualquer stack (BigQuery, Snowflake, Databricks, Postgres, dbt, Airflow, Terraform, Power BI…), porque os comandos do seu projeto ficam num arquivo de configuração, e não dentro dos agentes.

![O framework em seis camadas: você, painel ao vivo, time de agentes, controles automáticos, memória do projeto e suas ferramentas](docs/framework.png)

## Use no seu projeto

### 1. O que você precisa ter
- [Claude Code](https://code.claude.com/docs) instalado e com login feito, por assinatura ou chave de API
- Python 3 e Git
- As ferramentas que o seu projeto já usa (dbt, Terraform, CLI do banco…)
- Opcional: [GitHub CLI](https://cli.github.com), para criar o PR com um clique

### 2. Baixe o Data Squad
Numa pasta qualquer, **fora** do seu projeto:

```bash
git clone https://github.com/EikiGabriel/orquestrador-dados.git
```

### 3. Instale no seu projeto
O projeto precisa ser um repositório git com pelo menos um commit. Troque o caminho pelo seu:

```bash
cd orquestrador-dados
python3 versoes/v5.1/install.py /caminho/do/seu-projeto
```

No Windows, se `python3` não existir, use `python` neste comando. O instalador avisa e mostra como resolver, porque o squad precisa do `python3` para funcionar.

Ele cria as pastas `.claude/` e `.squad/` no seu projeto e acrescenta algumas linhas ao `.gitignore`. O seu código não muda.

### 4. Configure uma vez
Abra o Claude Code **dentro do seu projeto**:

```bash
cd /caminho/do/seu-projeto
claude
```

E peça:

```
/squad-init
```

Ele olha o repositório e pergunta só o que falta: ferramentas, quem lê os dados, o que é produção e os links para o painel. Com isso, preenche o `.squad/project.md`. Leia esse arquivo: é ele que diz quais comandos os agentes podem rodar.

| Você usa | O que acontece |
|---|---|
| **dbt** | Os agentes escrevem modelos, testes e `.yml` no estilo do projeto e rodam `dbt build` só em dev. Antes de mudar um modelo, o squad lista o que depende dele, até a página do Power BI. Se o dbt fica num ambiente virtual, ative-o antes de abrir o Claude Code |
| **Airflow** | Os agentes escrevem e validam as DAGs. Disparar e ativar continua com você |
| **Power BI** | O squad avisa quais páginas e medidas quebram com uma mudança. Lê `.pbip`, `.pbit` e `.pbix` (neste, rode antes `python3 -m pip install pbixray`). Para ele escrever medidas, salve como projeto (`.pbip`). O `.pbix` leva os dados junto: não o publique |
| **Databricks** | Os agentes escrevem notebooks, SQL e jobs. Publicar e executar é bloqueado até você liberar |

Depois, guarde a configuração:

```bash
git add .claude .squad .gitignore
git commit -m "configura o data squad"
```

### 5. Ensine as regras do negócio (recomendado)
Passe uma ata, um documento ou o texto direto. Ele pergunta o que estiver ambíguo:

```
/regras docs/ata-da-reuniao.md
```

### 6. Peça a tarefa

```
/squad Criar a tabela de vendas diárias por loja, sem contar pedidos cancelados, e agendar a carga para as 6h
```

O squad cria um branch `squad/...`. Nas tarefas médias e grandes, ele mostra o plano com o custo estimado e **só constrói depois do seu ok**. Depois disso, só para se precisar de uma decisão sua.

### 7. Acompanhe pelo painel
Ele abre sozinho no navegador quando você manda `/regras` ou `/squad`. Mostra o que cada agente está fazendo, os alertas, o gasto e um chat com o líder. As perguntas do squad aparecem lá, com botões; se a página não estiver visível, elas aparecem no terminal.

![Painel ao vivo com os agentes trabalhando](docs/painel.png)

Se fechar a página, `/painel` abre de novo. Se preferir que ele não abra sozinho, ponha `- painel_automatico: nao` no `.squad/project.md`.

### 8. Revise e aprove
No fim, clique em **Revisar entrega** no painel: ele mostra o resumo, os riscos, o que falta você fazer e cada arquivo mudado. Se gostou, **Criar PR no GitHub** envia o branch e abre o PR.

Sem GitHub, ou se preferir o terminal:

```bash
git switch main
git merge squad/<nome-do-branch>
```

Os agentes nunca enviam nada ao GitHub nem publicam em produção: isso é sempre com você.

## Antes de usar
- **Aprovado quer dizer testado:** antes de fechar, um script roda de novo os testes e confere se só mudou o que estava no plano. Se algo falha, a entrega não sai como aprovada, mesmo que os agentes digam que está pronta. O script não avalia se a ideia é boa: isso é com você.
- **Custo:** sai do seu plano do Claude ou da sua chave de API. Tarefas grandes, com vários agentes, gastaram de US$ 13 a 29 e de 35 a 70 minutos nas medições. Tarefas pequenas chamam menos agentes. Ao fim de cada iteração, o squad confere o gasto e para se passou do `orcamento_run_usd` do `project.md` (padrão: US$ 25, sem contar a conversa do líder).
- **Segurança:** os agentes são impedidos de fazer `push`, `terraform apply`, deploy, apagar bancos e mexer em produção. São travas contra acidente, não garantia: dê ao Claude Code **só credenciais de desenvolvimento**.
- **Databricks, Airflow e parecidos:** publicar e executar jobs também é bloqueado por padrão. Para liberar em desenvolvimento, edite `.squad/guardrails.json`.

## Comandos

| Comando | Para que serve |
|---|---|
| `/squad <tarefa>` | Faz a tarefa do começo ao fim |
| `/squad-retomar` | Continua uma tarefa interrompida |
| `/regras <texto ou arquivo>` | Registra regras de negócio |
| `/perfilar <tabela ou arquivo>` | Mede a qualidade de um dado |
| `/impacto <tabela>` | Mostra o que quebra se ela mudar |
| `/documentar` | Gera ou atualiza a documentação |
| `/painel` | Abre o painel ao vivo |
| `/finops` · `/qualidade` | Custos e histórico de qualidade |

**Se algo der errado**

| Sintoma | O que fazer |
|---|---|
| `/squad` não aparece | Abra o Claude Code na raiz do projeto em que você instalou |
| "Árvore git suja" ao começar | Faça commit das suas mudanças e tente de novo |
| O squad parou e não diz nada | Veja o painel: pode haver uma pergunta esperando no topo da página |
| Comando bloqueado pelo squad | É a trava de segurança. Se for falso alarme, ajuste `.squad/guardrails.json` |
| A sessão caiu no meio | Abra o Claude Code de novo e rode `/squad-retomar` |

**Atualizar:** rode `git pull` na pasta do Data Squad e repita o passo 3 com `--force` no final. As suas regras e o `project.md` são mantidos.

## Só quer conhecer?
- **Ver o painel sem gastar nada:** na pasta do Data Squad, rode a simulação. Ela repete, em poucos minutos, um run de verdade no Databricks: as multas das transportadoras.
  ```bash
  python3 versoes/v5.1/plugin/scripts/bin/squad_painel.py --demo
  ```
- **Rodar num projeto pronto no Databricks Free Edition:** veja o [desafio Databricks](versoes/v5.1/README.md#desafio-databricks-com-o-painel-ao-vivo). Esse gasta tokens.

Como os agentes funcionam por dentro, o que dá para ajustar e a instalação como plugin: [`versoes/v5.1/README.md`](versoes/v5.1/README.md).

## Benchmark
Cada versão roda os mesmos cenários, com problemas plantados que os agentes não sabem que existem. Um run por versão, então diferenças pequenas não provam nada.

| Cenário | v1 | v2 | v4 / v4.1 | v5.1 (atual) |
|---|---|---|---|---|
| `demo-pipeline`: nota (0 a 100) | 99,5 | 99,5 | 97,5 | não medida |
| `demo-pipeline`: custo e tempo | US$ 20,86 · 55 min | US$ 37,37 · 67 min | **US$ 13,57 · 34 min** | não medida |
| Desafio do repasse: nota ajustada | **84,4%** | não rodou | 75,6% | não medida |
| Desafio do repasse: custo e tempo | US$ 28,74 · 63 min | não rodou | **US$ 22,06** · 70 min | não medida |

- **Mais agentes não deu mais qualidade:** a v2 empatou com a v1 e custou 79% a mais.
- **O que baixou o custo na v4** foi passar para scripts o que é mecânico e abrir um agente novo por etapa.
- **A v5.1** ataca as falhas que o desafio do repasse mostrou, mas o ganho ainda é estimativa: falta rodar.

Metodologia, métricas e como rodar: [`docs/BENCHMARK.md`](docs/BENCHMARK.md). Análises: [v1 × v2](resultados/ANALISE-v1-vs-v2.md), [v4](resultados/ANALISE-v4.md) e [v1 × v4.1](resultados/RELATORIO-v1-vs-v4.1-recomendacoes-v5.md).

## Licença
[MIT](LICENSE): pode usar, modificar e distribuir, inclusive no trabalho, mantendo o aviso de autoria.
