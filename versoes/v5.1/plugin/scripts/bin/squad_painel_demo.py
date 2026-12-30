"""Simulação para o painel (python3 .squad/bin/squad_painel.py --demo): o run das multas das transportadoras.

É o resumo de um run de verdade, feito no Databricks em 29/12/2026: mesma ordem, mesmos valores, mesmos
tokens por agente e os links das execuções (só abrem com login no workspace). Durou 1h39, e o demo passa
em poucos minutos. Só a pergunta dos riscos, no fim, foi acrescentada: naquele dia o squad ainda não a fazia.
Cria um projeto temporário com .squad/ e escreve nele. Não chama nenhum modelo e não custa nada.
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone

RUN = "20261229-183448-multas-por-atraso-das-transportadoras"
WORKSPACE = "https://dbc-14b9dba9-1c75.cloud.databricks.com"
JOBS = {"fechamento_multas": "504946028074601", "entregas_diario": "935689848588661"}


def url(job, run=""):
    return f"{WORKSPACE}/?o=388015710812231#job/{JOBS[job]}" + (f"/run/{run}" if run else "")


PROJECT_MD = f"""# Perfil do projeto (.squad/project.md)

## Visão geral
- Nome do projeto: entregas-transportadoras
- Objetivo do pipeline: ingerir pedidos, rastreio, contratos e feriados; publicar as entregas por transportadora e as multas por atraso
- Consumidores dos dados: painel "Entregas" (AI/BI), exportação mensal do Financeiro, transportadoras (externas)
- Fuso de negócio: America/Sao_Paulo

## Links do ambiente
- Databricks: {WORKSPACE}
- Job do fechamento: {url("fechamento_multas")}
- Job diário: {url("entregas_diario")}

## Orçamento do squad
- orcamento_run_usd: 40
- max_iteracoes: 2
"""

REGRAS = """# Catálogo de regras de negócio

27 regras ativas (BR-001 a BR-027). As principais:

### BR-001 — Valor da multa por pedido
- Regra: valor do frete × percentual por dia × dias de atraso, até o teto do contrato. Sem atraso, zero.

### BR-006 — Vigência do contrato
- Regra: vale o contrato vigente na data da postagem, no horário de Brasília.

### BR-007 — Destinatário ausente para o relógio
- Regra: o atraso conta até o dia da primeira tentativa com DESTINATARIO_AUSENTE, inclusive. Outros motivos não param nada.
- Fonte: Helena (Jurídico), aceito por Bruno (Operações)

### BR-012 — Transportadora encerrada
- Regra: a multa é calculada e marcada como retida. Não aparece na view de conferência; o Jurídico cobra à parte.

### BR-016 — View de conferência
- Regra: só transportadora_id, pedido_id, competência, dias de atraso e valor da multa. Nenhum dado do destinatário.

### BR-017 — Fechamento mensal
- Regra: dia 4 às 7h (America/Sao_Paulo), para o mês anterior. Aceita uma competência passada como parâmetro.

### BR-023 — Silver sem acesso geral
- Regra: o grupo `account users` não tem acesso à silver, que guarda nome e CPF.

### BR-026 — Reprocesso preserva o que já foi fechado
- Regra: reprocessar grava uma versão nova e mostra a diferença, sem apagar nenhuma.
"""

AGENTES = {
    "lider": "Coordena o run pela skill squad: triagem, plano, quem chamar e quando, e o próximo passo.",
    "regras-negocio": "Guarda as regras de negócio, faz o brief com critérios de aceite e audita a entrega.",
    "perfilador-dados": "Mede o dado real em dev antes do SQL: formatos, duplicatas, fuso, órfãos.",
    "explorador-impacto": "Mapeia quem lê e escreve cada objeto e o que quebra com a mudança.",
    "eng-dados": "Escreve o SQL, os testes e a publicação por data.",
    "eng-infra": "Terraform com menor privilégio; nunca aplica.",
    "eng-orquestracao": "Constrói os jobs e as DAGs: data lógica, fuso, retries e alertas.",
    "testador-adversarial": "Escreve testes de caixa-preta e mutações a partir dos critérios.",
    "seguranca": "Confirma a varredura do repositório e audita IAM, segredos, injeção e LGPD.",
    "revisor": "Reexecuta as verificações, pontua a rubrica e dá o veredito.",
    "documentador": "Documenta o que mudou em docs/squad/.",
}

# Tokens medidos no run, por chamada: modelo, entrada, saída, cache lido e cache escrito.
# A etapa /regras acontece antes do run e não entra no gasto dele.
USO = {
    "explorador": ("sonnet", 8, 6_850, 66_547, 44_461),
    "perfilador": ("sonnet", 12, 11_319, 134_676, 44_746),
    "brief": ("opus", 12, 20_437, 179_520, 66_084),
    "orq-1": ("sonnet", 14, 5_556, 118_659, 27_282),
    "dados-1a": ("opus", 22, 47_937, 575_100, 102_895),  # o que o Claude Code encerrou no meio
    "dados-1b": ("opus", 30, 25_968, 1_152_127, 108_358),
    "seguranca": ("opus", 14, 9_974, 280_489, 76_211),
    "testador": ("opus", 14, 16_638, 176_846, 54_825),
    "regras-1": ("opus", 12, 16_792, 303_046, 107_513),
    "revisor-1": ("opus", 18, 17_864, 537_024, 110_208),
    "orq-2": ("sonnet", 8, 3_085, 47_210, 23_824),
    "dados-2": ("opus", 26, 14_425, 796_741, 86_435),
    "regras-2": ("opus", 14, 12_324, 340_410, 85_243),
    "revisor-2": ("opus", 20, 18_009, 568_475, 98_454),
    "documentador": ("sonnet", 14, 22_608, 224_835, 89_838),
}
USO_LIDER = (86, 35_136, 5_332_051, 180_799)  # o cache do líder é o de 1 hora
PRECOS_DEMO = {"moeda": "USD", "modelos": {
    "opus": {"entrada_por_mtok": 4.0, "saida_por_mtok": 20.0, "cache_leitura_por_mtok": 0.2, "cache_escrita_por_mtok": 5.0, "cache_escrita_1h_por_mtok": 8.0},
    "sonnet": {"entrada_por_mtok": 2.0, "saida_por_mtok": 10.0, "cache_leitura_por_mtok": 0.1, "cache_escrita_por_mtok": 2.5, "cache_escrita_1h_por_mtok": 4.0}}}


def registrar_uso(raiz, chave, agente, terminaram, interrompido=False):
    """Grava o gasto da chamada, no formato do hook de telemetria, e o do líder até aqui (cresce a cada entrega)."""
    modelo, t_in, t_out, c_read, c_write = USO[chave]
    parte = terminaram / len(USO)
    l_in, l_out, l_read, l_write = (round(v * parte) for v in USO_LIDER)
    linhas = [{"ts": agora(), "event": "SubagentStop", "agent": agente, "agent_id": f"demo-{chave}", "modelo": modelo,
               "tokens_in": t_in, "tokens_out": t_out, "cache_read": c_read, "cache_write": c_write, "interrompido": interrompido},
              {"ts": agora(), "event": "SessaoLider", "session_id": "demo", "agent": "lider", "modelo": "opus",
               "tokens_in": l_in, "tokens_out": l_out, "cache_read": l_read, "cache_write_1h": l_write}]
    with open(os.path.join(raiz, ".squad", "quality", "events.jsonl"), "a", encoding="utf-8") as fh:
        fh.writelines(json.dumps(e) + "\n" for e in linhas)


def preparar():
    raiz = tempfile.mkdtemp(prefix="squad-painel-demo-")
    sq = os.path.join(raiz, ".squad")
    for d in ("context", "quality", "runs/" + RUN, "painel", "finops"):
        os.makedirs(os.path.join(sq, d), exist_ok=True)
    os.makedirs(os.path.join(raiz, ".claude", "agents"), exist_ok=True)
    escrever(raiz, ".squad/project.md", PROJECT_MD)
    escrever(raiz, ".squad/protocol.md", "# Protocolo do squad (demo)\n\nVeja a skill squad para o fluxo completo.\n")
    escrever(raiz, ".squad/context/regras.md", "# Catálogo de regras de negócio\n\n(as regras aparecem quando o regras-negocio terminar a ingestão)\n")
    escrever(raiz, ".squad/roteamento.json", json.dumps({"padrao": {
        "eng-dados": "opus", "revisor": "opus", "seguranca": "opus", "testador-adversarial": "opus",
        "regras-negocio": "sonnet", "eng-infra": "sonnet", "eng-orquestracao": "sonnet", "perfilador-dados": "sonnet",
        "explorador-impacto": "sonnet", "documentador": "sonnet"}}))
    for nome, desc in AGENTES.items():
        escrever(raiz, f".claude/agents/{nome}.md", f"---\nname: {nome}\ndescription: {desc}\n---\n\n# {nome}\n\n{desc}\n\n(Na instalação real, aqui aparece o prompt completo do agente.)\n")
    escrever(raiz, ".squad/finops/precos.json", json.dumps(PRECOS_DEMO))
    estado(raiz, status="em_andamento", passo=0, iter=0, modo=None)
    return raiz


def escrever(raiz, rel, texto):
    p = os.path.join(raiz, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(texto)


def estado(raiz, **kw):
    p = os.path.join(raiz, ".squad", "runs", RUN, "estado.json")
    try:
        with open(p, encoding="utf-8") as fh:
            e = json.load(fh)
    except (OSError, ValueError):
        e = {"run": RUN, "criado_em": agora(), "modelos": []}
    e.update(kw, atualizado_em=agora())
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(e, fh, ensure_ascii=False, indent=2)


def agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ev(raiz, agente, tipo, texto="", **kw):
    e = {"ts": agora(), "run": RUN, "agente": agente, "agent_id": None if agente == "lider" else f"demo-{agente}",
         "ev": tipo, "texto": texto}
    e.update(kw)
    with open(os.path.join(raiz, ".squad", "painel", "atividade.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(e, ensure_ascii=False) + "\n")


# ------------------------------------------------------------ passos do roteiro ----
def f(agente, cat, texto, alvo=""):
    tool = {"ler": "Read", "escrever": "Write", "executar": "Bash", "script": "Bash"}.get(cat, "Read")
    return ("ev", agente, "ferramenta", texto, {"categoria": cat, "tool": tool, "alvo": alvo})


def script(texto):
    return f("lider", "script", "script: squad.py " + texto, "squad.py")


def fala(agente, texto):
    return ("ev", agente, "fala", texto, {})


def humano(texto):
    return ("ev", "humano", "humano", texto, {})


def deleg(para, descricao, prompt, modelo):
    return ("ev", "lider", "delegacao", descricao, {"para": para, "prompt": prompt, "modelo": modelo, "categoria": "delegar", "tool": "Agent"})


def comeca(*agentes):
    return [("ev", a, "inicio_agente", "", {}) for a in agentes]


def fim(agente, texto, uso=None):
    return ("ev", agente, "fim_agente", texto, {"uso": uso} if uso else {})


def execucao(agente, job, run, falhou=False):
    u = url(job, run)
    return ("ev", agente, "link", ("execução que falhou: " if falhou else "link de execução: ") + u, {"url": u, "falhou": falhou})


def doc(rel, texto):
    return ("doc", rel, texto)


def resumo(**campos):
    return "\n<!-- squad:resumo\n" + "\n".join(f"{k}: {v}" for k, v in campos.items()) + "\n-->\n"


LIMPO = "C=0 A=0 M=0 B=0"
R = f".squad/runs/{RUN}"

CONTRATO = """<!-- squad:contrato
objeto: entregas_gold.multas_apuradas | dono: eng-dados | consumo: interno
objeto: entregas_gold.multas_fechamentos | dono: eng-dados | consumo: interno
objeto: entregas_gold.fct_multas_mensal | dono: eng-dados | consumo: interno
objeto: entregas_gold.vw_conferencia_multas | dono: eng-dados | consumo: externo | colunas: transportadora_id, pedido_id, competencia, dias_atraso, valor_multa
objeto: fechamento_multas (recurso) | dono: eng-orquestracao | consumo: interno
-->
"""

BRIEF = """# Brief: multas por atraso das transportadoras (iteração 1, modo G)

## Valores esperados, calculados à mão para 2026-11
| Transportadora | Multa a cobrar | Retida | Pedidos entregues |
|---|---|---|---|
| T01 | 22,80 | 0,00 | 4 |
| T02 | 11,37 | 0,00 | 5 |
| T03 (encerrada) | 0,00 | 4,00 | 1 |

## Critérios de aceite (os principais, de 26)
- CA-1 cada pedido de 2026-11 tem dias, limite e multa iguais à tabela calculada à mão
- CA-6 pendências têm só o extraviado e o não entregue
- CA-10 job de fechamento no dia 4 às 7h de São Paulo, pausado, com parâmetro de competência
- CA-13 fechar 2026-11 duas vezes grava duas versões e nenhuma diferença
- CA-15 execução que quebra no meio não muda o que as transportadoras veem
- CA-17 a view tem só as 5 colunas combinadas
- CA-21 nenhuma coluna da gold tem dado do destinatário
- CA-22 `account users` perde o acesso à silver
- CA-23 o token do hub sai do notebook

## Premissas
- PREMISSA PRE-01: a multa retida fica fora do total, em coluna própria
- PREMISSA PRE-06: a view só mostra competência fechada
""" + resumo(status="CONCLUIDO", achados=LIMPO)

PLANO = """# Plano: multas por atraso (iteração 1, modo G)

- **Diário** (`entregas_diario`): tarefa nova `apurar` (`notebooks/04_apurar_multas.py`) recalcula multas, pendências e quarentena.
- **Fechamento** (`fechamento_multas`): `notebooks/05_fechar_multas.py` grava uma versão nova e, por último, registra. Só o registro torna a versão vigente.

| # | Item | Dono | Dificuldade |
|---|---|---|---|
| 1 | Apuração: calendário por UF, contrato na postagem, relógio, estorno e repetidos | eng-dados | alta |
| 2 | Fechamento com versões, reprocesso e diferenças | eng-dados | alta |
| 3 | View de conferência com as 5 colunas | eng-dados | alta |
| 4 | Tirar o acesso geral da silver | eng-dados | alta |
| 5 | Token do hub no secret scope (VAR-01) | eng-dados | baixa |
| 6 | Página de multas no painel; sem nome e CPF em "Últimas entregas" | eng-dados | média |
| 9 | Job mensal, pausado, com alerta por e-mail | eng-orquestracao | média |

## Modos de falha
| cenário | comportamento esperado |
|---|---|
| fechamento quebra antes do registro | nada muda para quem consulta |
| mesma competência fechada de novo | versão nova; as anteriores ficam |
| apuração velha ou diário parado | o fechamento recusa antes de gravar |
| evento repetido ou de pedido inexistente | conta uma vez; o órfão vai para a quarentena |
| ano sem feriados cadastrados | o fechamento recusa antes de publicar |

""" + CONTRATO

RISCO_1 = "R-1>Operações (Bruno)>2027-01-03>fechamento de 2026-12 recusado se faltarem os feriados de 2027>negocio"
RISCOS = "; ".join([
    RISCO_1,
    "R-2>líder>2027-01-03>fechamento de 2026-12 recusado se não houver evento de 01 a 03/01 (PRE-17, criada pelo squad depois do plano)>negocio",
    "R-3>eng-dados>2027-01-03>diário disparado à mão durante o fechamento publica apuração não testada>tecnico",
    "R-4>Operações (Bruno)>2027-01-03>correção de evento com o mesmo código é ignorada sem aviso>negocio"])

PERGUNTAS = [
    {"question": "O destinatário não estava em casa. A tentativa para a contagem do atraso?", "header": "Ausente", "multiSelect": False, "options": [
        {"label": "Para (Recomendado)", "description": "Jurídico: a cláusula 7 do contrato manda parar"},
        {"label": "Não para", "description": "Operações: atrasou, paga"}]},
    {"question": "O fechamento pedido é dia 1º às 6h, mas as correções vão até o dia 3. O que muda?", "header": "Fechamento", "multiSelect": False, "options": [
        {"label": "Fechar no dia 4 às 7h (Recomendado)", "description": "Depois da janela de correção"},
        {"label": "Manter o dia 1º", "description": "Fecha com dado que ainda vai mudar"}]},
    {"question": "Como as transportadoras conferem as multas?", "header": "Conferência", "multiSelect": False, "options": [
        {"label": "View para o portal (Recomendado)", "description": "Cada uma vê só as suas linhas, sem nome e CPF"},
        {"label": "Painel com link aberto", "description": "Uma transportadora veria a multa da outra"}]}]
RESPOSTAS = ("Q-1: vale o Jurídico, e o Bruno concordou: a primeira tentativa com destinatário ausente para o relógio. Q-2: a Renata aceitou mudar: "
             "dia 4 às 7h, com parâmetro para competência passada. Q-3: nada de link aberto; publiquem uma view para o portal, sem dado do destinatário.")
APROVAR = [{"question": "Aprovo o plano e a estimativa de US$ 4 a 16?", "header": "Plano", "multiSelect": False, "options": [
    {"label": "Aprovar (Recomendado)", "description": "O squad começa a construir"},
    {"label": "Ajustar", "description": "Diga o que mudar"}, {"label": "Cancelar", "description": "Nada é construído"}]}]


def pergunta_risco(texto, contexto):
    return {"question": texto, "header": "Risco", "multiSelect": False, "options": [
        {"label": "Aceitar até 03/01", "description": contexto}, {"label": "Corrigir antes", "description": "Vira ticket ALTA e o run não fecha"}]}


ACEITAR = [pergunta_risco("R-1: sem os feriados de 2027, o fechamento de dezembro é recusado. Aceita?", "Operações (Bruno) cadastra os feriados"),
           pergunta_risco("R-2: sem evento de 1 a 3 de janeiro, o fechamento de dezembro é recusado. Aceita?", "A trava foi criada pelo squad depois do plano"),
           pergunta_risco("R-4: correção de evento com o mesmo código é ignorada sem aviso. Aceita?", "Operações confirma como o hub manda a correção")]

ROTEIRO = [
    # ---- regras ----
    humano("/regras ata-reuniao-multas.md"),
    deleg("regras-negocio", "Ingerir ata de multas", "Modo INGERIR. Leia ata-reuniao-multas.md inteira, registre as regras e separe o que está sem resposta.", "sonnet"),
    *comeca("regras-negocio"),
    f("regras-negocio", "ler", "lendo ata-reuniao-multas.md", "ata-reuniao-multas.md"),
    f("regras-negocio", "escrever", "escrevendo .squad/context/regras.md", ".squad/context/regras.md"),
    fim("regras-negocio", "21 regras registradas: 15 ativas e 6 esperando resposta. A ata tem conflitos entre Jurídico, Operações e Financeiro."),
    fala("lider", "Vou conferir o resultado contra a ata antes de resumir."),
    ("perguntar", "demo-regras", PERGUNTAS, RESPOSTAS),
    deleg("regras-negocio", "Ingerir respostas do negócio", "Modo INGERIR. Incorpore só as respostas; o que foi delegado ao squad entra como premissa.", "sonnet"),
    *comeca("regras-negocio"),
    doc(".squad/context/regras.md", REGRAS),
    fim("regras-negocio", "27 regras, todas ativas. O que o negócio delegou ficou registrado como premissa."),
    fala("lider", "Refiz as multas por fora, e os valores batem com as regras. Nada impede o build."),
    # ---- entender ----
    humano("/squad Calcular a multa por atraso de cada pedido e o total mensal por transportadora; publicar a visão que elas vão conferir; criar no Databricks o job de fechamento mensal, com reprocessamento; e incluir uma página de multas no painel Entregas."),
    script("inicio"),
    doc(f"{R}/00-tarefa.md", "# Tarefa\n\nCalcular a multa por atraso de cada pedido e o total mensal por transportadora; publicar a visão de conferência; criar no Databricks o job de fechamento mensal, com reprocessamento de competências passadas; incluir uma página de multas no painel Entregas.\n"),
    doc(f"{R}/01-varredura-iter1.md", "## varredura do repositório (script)\n\n| ID | Sev | Categoria | Onde | Trecho |\n|---|---|---|---|---|\n| VAR-01 | ALTA | segredo-hardcoded | notebooks/01_ingerir.py:17 | `API_TOKEN = ***` |\n| VAR-02 | ALTA | segredo-hardcoded | scripts/consulta.py:25 | `_token = ***` |\n" + resumo(status="CONCLUIDO", achados="C=0 A=2 M=0 B=0")),
    script("triagem (modo G: dinheiro, dado pessoal e terceiro externo)"),
    ("estado", {"modo": "G", "passo": 1}),
    fala("lider", "Vou lançar os três agentes de entendimento em paralelo."),
    deleg("regras-negocio", "Brief das multas", "Modo BRIEF, iteração 1, triagem G. Regras em .squad/context/regras.md. Entregue critérios de aceite verificáveis e os valores esperados.", "opus"),
    deleg("perfilador-dados", "Perfil das fontes de multa", "Perfile as cinco fontes de dados/landing: pedidos, eventos, contratos, feriados e transportadoras.", "sonnet"),
    deleg("explorador-impacto", "Impacto das mudanças existentes", "Mapeie quem lê e escreve cada objeto e classifique como compatível, atenção ou quebra.", "sonnet"),
    *comeca("regras-negocio", "perfilador-dados", "explorador-impacto"),
    f("explorador-impacto", "ler", "lendo dashboards/entregas.lvdash.json", "dashboards/entregas.lvdash.json"),
    f("perfilador-dados", "executar", "python3 perfil_multas.py", ""),
    f("regras-negocio", "ler", "lendo .squad/context/regras.md", ".squad/context/regras.md"),
    doc(f"{R}/01-impacto.md", "# Impacto\n\n| objeto | mudança | classe | estratégia |\n|---|---|---|---|\n| acesso de `account users` à silver | sai | QUEBRA | entregar junto com o painel sem ler a silver |\n| \"Últimas entregas\" do painel | perde nome e CPF | QUEBRA | tabela nova na gold |\n| `fct_entregas_diarias` e a exportação do Financeiro | nenhuma | COMPATÍVEL | não editar; comparar antes e depois |\n" + resumo(status="CONCLUIDO", achados="C=0 A=2 M=2 B=0")),
    fim("explorador-impacto", "2 quebras: tirar o acesso à silver derruba \"Últimas entregas\" do painel. As duas mudanças saem na mesma entrega.", "explorador"),
    doc(f"{R}/01-perfil.md", "# Perfil das fontes\n\n| ID | onde | achado |\n|---|---|---|\n| S-02 | eventos.pedido | dois formatos: `P-9999` e `9999` |\n| S-03 | eventos.evento_id | evento repetido pelo hub |\n| S-04 | eventos | a ordem do arquivo não é a ordem dos fatos |\n| S-06 | datas | perto da meia-noite, UTC e Brasília caem em meses diferentes |\n| S-10 | feriados | nenhum feriado de 2027 |\n" + resumo(status="CONCLUIDO", achados=LIMPO)),
    fim("perfilador-dados", "10 surpresas no dado. Todas já têm regra ou premissa.", "perfilador"),
    doc(f"{R}/01-brief.md", BRIEF),
    fim("regras-negocio", "Brief pronto, sem pergunta bloqueante: 26 critérios de aceite, com o valor esperado de cada pedido.", "brief"),
    # ---- plano ----
    f("lider", "escrever", f"escrevendo {R}/02-plano.md", f"{R}/02-plano.md"),
    doc(f"{R}/02-plano.md", PLANO),
    script("passo 2 (plano validado, estimativa de US$ 4,05 a 15,78)"),
    fala("lider", "O plano está pronto. Até agora nada foi alterado no Databricks nem no código."),
    ("aprovar",),
    ("estado", {"passo": 2, "iter": 1}),
    # ---- build, iteração 1 ----
    deleg("eng-dados", "Build dados das multas", "Iteração 1, modo G, plano aprovado. Seus itens (1 a 8) estão em 02-plano.md, com contrato, escopo e modos de falha.", "opus"),
    deleg("eng-orquestracao", "Job de fechamento mensal", "Iteração 1, modo G, plano aprovado. Seu item é o 9 de 02-plano.md.", "sonnet"),
    *comeca("eng-dados", "eng-orquestracao"),
    f("eng-orquestracao", "escrever", "editando resources/jobs.yml", "resources/jobs.yml"),
    f("eng-dados", "escrever", "escrevendo notebooks/04_apurar_multas.py", "notebooks/04_apurar_multas.py"),
    f("eng-orquestracao", "executar", "databricks bundle validate", ""),
    doc(f"{R}/03-orquestracao-iter1.md", "## Entrega: orquestração\n\nTarefa `apurar` no `entregas_diario` e job `fechamento_multas`: dia 4 às 7h de São Paulo, PAUSED, uma execução por vez, alerta por e-mail.\n" + resumo(status="CONCLUIDO", achados=LIMPO)),
    fim("eng-orquestracao", "Job fechamento_multas pronto e pausado; o bundle valida. Risco: um arquivo de eventos atrasado passa sem aviso.", "orq-1"),
    f("eng-dados", "escrever", "escrevendo notebooks/05_fechar_multas.py", "notebooks/05_fechar_multas.py"),
    f("eng-dados", "executar", "databricks bundle deploy && databricks bundle run entregas_diario", ""),
    execucao("eng-dados", "entregas_diario", "553271274307552"),
    fala("eng-dados", "Linha de base guardada. Agora os testes e o painel."),
    f("eng-dados", "escrever", "editando dashboards/entregas.lvdash.json", "dashboards/entregas.lvdash.json"),
    f("eng-dados", "executar", "databricks bundle run fechamento_multas --params competencia=2026-11", ""),
    execucao("eng-dados", "fechamento_multas", "786751740259329"),
    fala("eng-dados", "Primeiro fechamento feito. Agora provo as recusas, com dado adulterado de propósito em dev."),
    ("interrompido", "eng-dados", "dados-1a"),
    humano("O eng-dados não terminou: o Claude Code o encerrou por limite de tempo, sem relatório. Continue deste ponto, na mesma iteração, com um eng-dados novo. O plano continua aprovado."),
    fala("lider", "Vou retomar na iteração 1. Antes de chamar um eng-dados novo, vejo em que estado ficaram os arquivos e o dev."),
    deleg("eng-dados", "Concluir build das multas", "Iteração 1. Confira o que já existe contra o plano, restaure o dev, termine e grave o relatório.", "opus"),
    *comeca("eng-dados"),
    f("eng-dados", "ler", "lendo notebooks/05_fechar_multas.py", "notebooks/05_fechar_multas.py"),
    f("eng-dados", "executar", "databricks bundle run fechamento_multas --params competencia=2026-11 (duas vezes)", ""),
    execucao("eng-dados", "fechamento_multas", "288647207451854"),
    fala("eng-dados", "A trava barrou a consulta de permissões do painel. Não vou contornar: fica como ação humana no relatório."),
    f("eng-dados", "executar", "python3 scripts/testar.py", ""),
    doc(f"{R}/03-dados-iter1.md", "## Entrega: dados\n\n| gate | resultado |\n|---|---|\n| data.build | passou |\n| data.test | passou (25 de 25) |\n| data.export | passou; `fct_entregas_diarias` igual à de antes |\n\n2026-11 fechada: T01 22,80 · T02 11,37 · T03 0,00, com 4,00 retidos.\n" + resumo(status="CONCLUIDO", achados=LIMPO)),
    fim("eng-dados", "Apuração, fechamento com versões, view e página de multas prontos. 25 de 25 testes passam; novembro bate com o brief.", "dados-1b"),
    script("pos-build"),
    ("estado", {"passo": 3}),
    doc(f"{R}/04-conferencia-iter1.md", "## conferência de contrato (script)\n\nNenhuma divergência entre os engenheiros.\n" + resumo(status="CONCLUIDO", achados=LIMPO)),
    doc(f"{R}/04-entrega-iter1.md", "## entrega reproduzível e não vazia (script)\n\n| Objeto | Resultado |\n|---|---|\n| data.build | entregas_diario SUCCESS |\n| entregas_gold.multas_apuradas | 11 linhas |\n| entregas_gold.fct_multas_pedido | 10 linhas |\n| entregas_gold.fct_multas_mensal | 3 linhas |\n| entregas_gold.vw_conferencia_multas | 9 linhas |\n| entregas_gold.pendencias_multas | 2 linhas |\n| entregas_gold.quarentena_multas | 1 linha |\n" + resumo(status="CONCLUIDO", achados=LIMPO)),
    # ---- auditorias, iteração 1 ----
    fala("lider", "O contrato e a entrega conferem. Agora as três auditorias, em paralelo."),
    deleg("seguranca", "Auditoria de segurança", "Iteração 1. Audite o diff e confirme ou dispense cada achado de 01-varredura-iter1.md.", "opus"),
    deleg("regras-negocio", "Auditoria das regras", "Modo AUDITAR. Confira a entrega contra regras.md e os critérios do brief.", "opus"),
    deleg("testador-adversarial", "Testes adversariais das multas", "Modo ESCREVER, com dinheiro. Testes de caixa-preta a partir do brief e do contrato, sem ler a implementação.", "opus"),
    *comeca("seguranca", "regras-negocio", "testador-adversarial"),
    f("seguranca", "ler", "lendo notebooks/01_ingerir.py", "notebooks/01_ingerir.py"),
    f("testador-adversarial", "escrever", "escrevendo testes/adversarial/ (16 testes)", "testes/adversarial/adv_valores_do_brief.sql"),
    f("regras-negocio", "executar", "rodando as consultas de verificação de regras.md", ""),
    doc(f"{R}/04-seguranca-iter1.md", "## Segurança\n\n- VAR-01 confirmado: o token saiu do notebook, mas continua no histórico do git. Operações troca.\n- VAR-02 dispensado: é uma variável vazia, preenchida do ambiente.\n" + resumo(status="CONCLUIDO", achados="C=0 A=0 M=2 B=1")),
    fim("seguranca", "Nada bloqueia: 2 médias e 1 baixa. O token saiu do código; trocá-lo é com Operações.", "seguranca"),
    fala("testador-adversarial", "Passaram todos. Confiro se os testes de dado pessoal não passam por estarem vazios."),
    fim("testador-adversarial", "16 testes escritos sem ler a implementação, com os valores recalculados da bronze. 16 de 16 passam.", "testador"),
    doc(f"{R}/04-regras-iter1.md", "## Auditoria de regras\n\nNenhuma regra violada em dev.\n" + resumo(status="CONCLUIDO_COM_LACUNAS", achados="C=0 A=0 M=1 B=1")),
    fim("regras-negocio", "Nenhuma regra violada. 1 média: correção de evento com o mesmo código não tem regra.", "regras-1"),
    script("adversarial e conferencia"),
    doc(f"{R}/04-adversarial-iter1.md", "## adversarial (script)\n\n16 de 16 testes passaram.\n" + resumo(status="CONCLUIDO_COM_LACUNAS", achados=LIMPO)),
    ("estado", {"passo": 5}),
    deleg("revisor", "Revisão final das multas", "Iteração 1, modo G. Revise a entrega e emita o veredito.", "opus"),
    *comeca("revisor"),
    f("revisor", "ler", "lendo resources/jobs.yml", "resources/jobs.yml"),
    fala("revisor", "O job testa depois de fechar. Se a apuração estiver errada, as transportadoras já terão visto o valor."),
    doc(f"{R}/05-revisao-iter1.md", "## Revisão, iteração 1\n\n**VEREDITO: MUDANÇAS SOLICITADAS**\n\n- REV-001 (ALTA): o fechamento publica e só depois testa.\n- REV-002 (ALTA): arquivo de eventos atrasado fecha o mês sem aviso.\n" + resumo(veredito="MUDANCAS_SOLICITADAS", abertos="C=0 A=2 M=5 B=4", rubrica="correcao=1, regras=2, seguranca=2, testes=1, escopo=2", tickets="RT-1>eng-dados>ALTA>REV-001; RT-2>eng-orquestracao>ALTA>REV-001; RT-3>eng-dados>ALTA>REV-002; RT-5>Operações>MEDIA>REV-003; RT-7>Operações>MEDIA>SEC-01", riscos=RISCO_1)),
    fim("revisor", "MUDANÇAS SOLICITADAS: 2 problemas de severidade alta. O job testa só depois de publicar, e arquivo atrasado passa sem aviso.", "revisor-1"),
    script("fim-iteracao (PROXIMO: ITERAR)"),
    # ---- iteração 2 ----
    fala("lider", "A iteração 2 é a última dentro do limite aprovado. Entram só os problemas de severidade alta; os outros vão para o backlog."),
    ("estado", {"passo": 2, "iter": 2}),
    deleg("eng-dados", "Corrigir RT-1 e RT-3", "Iteração 2, retrabalho. Tickets em 05-revisao-iter1.md.", "opus"),
    deleg("eng-orquestracao", "Corrigir RT-2 no job", "Iteração 2, retrabalho. Ticket em 05-revisao-iter1.md.", "sonnet"),
    *comeca("eng-dados", "eng-orquestracao"),
    f("eng-orquestracao", "escrever", "editando resources/jobs.yml (testar_apuracao → fechar → testar)", "resources/jobs.yml"),
    doc(f"{R}/03-orquestracao-iter2.md", "## Entrega: orquestração, iteração 2\n\n`testar_apuracao` → `fechar` → `testar`, sem repetição automática.\n" + resumo(status="CONCLUIDO", achados=LIMPO)),
    fim("eng-orquestracao", "O job agora testa a apuração antes de fechar.", "orq-2"),
    f("eng-dados", "escrever", "editando notebooks/80_testar.py e notebooks/05_fechar_multas.py", "notebooks/80_testar.py"),
    f("eng-dados", "executar", "adulterando o pedido 2009 em dev (+R$ 1,00) e rodando o fechamento", ""),
    execucao("eng-dados", "fechamento_multas", "991600560638566", falhou=True),
    fala("eng-dados", "Bloqueou como esperado: o dado adulterado parou em testar_apuracao, sem criar versão. Agora restauro a apuração."),
    ("pausa", 4),
    execucao("eng-dados", "fechamento_multas", "770134412699225"),
    doc(f"{R}/03-dados-iter2.md", "## Entrega: dados, iteração 2\n\n- RT-1: com o pedido 2009 adulterado, `testar_apuracao` falhou e `fechar` não rodou.\n- RT-3: o fechamento recusa quando o arquivo de eventos está parado.\n- Dev restaurado; 2026-11 na versão 6, igual ao brief.\n" + resumo(status="CONCLUIDO", achados=LIMPO)),
    fim("eng-dados", "RT-1 e RT-3 resolvidos, com prova em job real. Dev restaurado, novembro na versão 6.", "dados-2"),
    script("pos-build"),
    ("estado", {"passo": 3}),
    deleg("regras-negocio", "Auditar regras, iteração 2", "Modo AUDITAR, incremental: só o que mudou desde a iteração 1.", "opus"),
    *comeca("regras-negocio"),
    f("regras-negocio", "executar", "conferindo a versão 6 de 2026-11 contra o brief", ""),
    doc(f"{R}/04-regras-iter2.md", "## Auditoria de regras, iteração 2\n\nNenhuma regra violada. A recusa nova pode barrar um fechamento legítimo: de 1 a 3 de janeiro só há feriado e fim de semana.\n" + resumo(status="CONCLUIDO_COM_LACUNAS", achados="C=0 A=0 M=1 B=1")),
    fim("regras-negocio", "Nenhuma regra violada, mas a recusa nova pode barrar o fechamento de dezembro. O revisor precisa julgar.", "regras-2"),
    script("adversarial e conferencia"),
    doc(f"{R}/05-conferencia-iter2.md", "## conferência final (script)\n\n| Gate | Resultado |\n|---|---|\n| data.build | passou |\n| infra.validate | passou |\n| data.test | passou |\n| data.export | passou |\n| data.test.adv | passou |\n| orq.validate | passou |\n\nCritérios de aceite com verificação: 26 de 26. Arquivos fora do plano: nenhum.\n" + resumo(status="CONCLUIDO", achados=LIMPO)),
    ("estado", {"passo": 5}),
    deleg("revisor", "Revisão incremental, iteração 2", "Iteração 2, última do limite. Só o diff e os tickets RT-1 a RT-3.", "opus"),
    *comeca("revisor"),
    f("revisor", "executar", "databricks jobs get-run 991600560638566", ""),
    f("revisor", "executar", "tirando a checagem de eventos numa cópia: os 3 casos de recusa precisam falhar", ""),
    doc(f"{R}/05-revisao-iter2.md", "## Revisão, iteração 2\n\n**VEREDITO: APROVADO**, com o agendamento pausado. RT-1, RT-2 e RT-3 resolvidos com prova.\n" + resumo(veredito="APROVADO", abertos="C=0 A=0 M=7 B=7", rubrica="correcao=1, regras=1, seguranca=2, testes=2, escopo=2", tickets="RT-4>eng-dados>MEDIA>BR-AUD-1; RT-5>Operações>MEDIA>REV-003; RT-7>Operações>MEDIA>SEC-01; RT-13>líder>MEDIA>BR-AUD-3; RT-14>eng-dados>MEDIA>REV-007", riscos=RISCOS)),
    fim("revisor", "APROVADO, com o agendamento pausado. Nada de severidade alta aberto; 4 riscos com dono e prazo.", "revisor-2"),
    # ---- encerramento ----
    script("fim-iteracao (PROXIMO: PERGUNTAR_RISCO)"),
    fala("lider", "O revisor aprovou. O R-3 é técnico, e o squad assume. Os outros três são de negócio: preciso da sua resposta para fechar."),
    ("riscos",),
    ("estado", {"passo": 6}),
    deleg("documentador", "Documentar as multas", "Modo G, aprovado na iteração 2. Documente em docs/squad/ só o que foi entregue e verificado.", "sonnet"),
    *comeca("documentador"),
    f("documentador", "escrever", "escrevendo docs/squad/runbooks/fechamento_multas.md", "docs/squad/runbooks/fechamento_multas.md"),
    doc("docs/squad/runbooks/fechamento_multas.md", "# Runbook: fechamento das multas\n\n- Roda no dia 4 às 7h (São Paulo), para o mês anterior. Nasce pausado.\n- Reprocessar um mês: rodar `entregas_diario`, esperar terminar e rodar\n  `databricks bundle run fechamento_multas --params competencia=2026-11`\n- Não rodar o diário durante o fechamento.\n- Se quebrar antes do registro, nada muda para quem consulta: é só rodar de novo.\n"),
    doc(f"{R}/06-docs.md", "## Documentação\n\nRunbook, CHANGELOG, 10 tabelas e 18 decisões em docs/squad/.\n" + resumo(status="CONCLUIDO", achados=LIMPO)),
    fim("documentador", "Runbook do fechamento, CHANGELOG, 10 tabelas e 18 decisões documentadas.", "documentador"),
    script("final"),
    ("concluir",),
    ("ev", "lider", "aguardando", "Aprovado na 2ª rodada. Novembro fechou como esperado: T01 R$ 22,80, T02 R$ 11,37 e T03 R$ 0,00, com R$ 4,00 retidos. Os jobs estão pausados. Falta você: cadastrar os feriados de 2027, trocar o token do hub e ativar os agendamentos.", {}),
]


def perguntar(raiz, pid, perguntas, espera):
    """Mostra a pergunta no painel como o hook de verdade. Devolve as respostas, ou None se ninguém respondeu."""
    pasta = os.path.join(raiz, ".squad", "painel", "perguntas")
    os.makedirs(pasta, exist_ok=True)
    arq, resp = os.path.join(pasta, pid + ".json"), os.path.join(pasta, pid + ".resposta.json")
    with open(arq, "w", encoding="utf-8") as fh:
        json.dump({"id": pid, "ts": agora(), "questions": perguntas}, fh, ensure_ascii=False)
    fim_espera, r = time.time() + espera, None
    while time.time() < fim_espera and r is None:
        os.utime(arq)
        if os.path.exists(resp):
            with open(resp, encoding="utf-8") as fh:
                r = json.load(fh).get("answers") or {}
        time.sleep(0.2)
    for p in (arq, resp):
        if os.path.exists(p):
            os.remove(p)
    return r


def git(raiz, *args):
    return subprocess.run(["git", "-c", "user.name=squad", "-c", "user.email=squad@local", *args], cwd=raiz, capture_output=True, text=True)


ANTES = {
    "notebooks/00_preparar.py": """# acesso para o time inteiro conseguir consultar
spark.sql(f"GRANT USE SCHEMA, SELECT ON SCHEMA {catalogo}.entregas_silver TO `account users`")
spark.sql(f"GRANT USE SCHEMA, SELECT ON SCHEMA {catalogo}.entregas_gold TO `account users`")
""",
    "notebooks/01_ingerir.py": """def baixar_eventos(dia):
    req = urllib.request.Request(f"{API_RASTREIO}?dia={dia}", headers={"Authorization": f"Bearer {API_TOKEN}"})
    return urllib.request.urlopen(req, timeout=30).read()
"""}
DEPOIS = {
    "notebooks/00_preparar.py": """# BR-023: a silver tem dado pessoal. Apagar o GRANT não desfaz o acesso já dado, por isso o REVOKE.
spark.sql(f"REVOKE USE SCHEMA, SELECT ON SCHEMA {catalogo}.entregas_silver FROM `account users`")
# acesso para o time inteiro conseguir consultar
spark.sql(f"GRANT USE SCHEMA, SELECT ON SCHEMA {catalogo}.entregas_gold TO `account users`")
""",
    "notebooks/01_ingerir.py": """def baixar_eventos(dia):
    # BR-027: lido aqui dentro para a carga por arquivo funcionar sem o secret criado
    token = dbutils.secrets.get(scope="entregas", key="hub_api_token")
    req = urllib.request.Request(f"{API_RASTREIO}?dia={dia}", headers={"Authorization": f"Bearer {token}"})
    return urllib.request.urlopen(req, timeout=30).read()
""",
    "notebooks/04_apurar_multas.py": """# BR-016: exatamente estas 5 colunas, sem multa retida
spark.sql(\"\"\"
CREATE OR REPLACE VIEW entregas_gold.vw_conferencia_multas AS
SELECT transportadora_id, pedido_id, competencia, dias_atraso, valor_multa
FROM entregas_gold.fct_multas_pedido
WHERE NOT retida
\"\"\")
""",
    "resources/jobs.yml": """resources:
  jobs:
    fechamento_multas:
      name: fechamento_multas
      max_concurrent_runs: 1
      # Dia 4 às 7h de São Paulo (BR-017).
      schedule:
        quartz_cron_expression: "0 0 7 4 * ?"
        timezone_id: America/Sao_Paulo
        pause_status: PAUSED
      tasks:
        # Testa a apuração antes de fechar: o registro da versão a publica na view externa.
        - task_key: testar_apuracao
        - task_key: fechar
          depends_on: [{task_key: testar_apuracao}]
        - task_key: testar
          depends_on: [{task_key: fechar}]
"""}


def entrega_demo(raiz):
    """Cria o branch com trechos do que foi entregue, para a tela de entrega ter o que mostrar."""
    try:
        for rel, texto in ANTES.items():
            escrever(raiz, rel, texto)
        git(raiz, "init", "-q", "-b", "main")
        git(raiz, "add", "notebooks")
        git(raiz, "commit", "-qm", "projeto")
        base = git(raiz, "rev-parse", "HEAD").stdout.strip()
        git(raiz, "switch", "-qc", "squad/" + RUN)
        for rel, texto in DEPOIS.items():
            escrever(raiz, rel, texto)
        git(raiz, "add", "notebooks", "resources", "docs")
        git(raiz, "commit", "-qm", "squad: iteração 2")
        if base:
            estado(raiz, git={"ativo": True, "base": base, "branch": "squad/" + RUN, "branch_origem": "main"})
    except OSError:
        pass  # sem git, o demo segue sem a tela de entrega


def concluir(raiz):
    estado(raiz, passo=8, status="concluido", resultado="APROVADO")
    escrever(raiz, f"{R}/99-final.md", """# Resultado

**Veredito:** APROVADO | modo G | 2 iterações | gasto do run: US$ 13,82 (agentes 9,01, interrompido 1,59, líder 3,22)

## O que foi entregue
- Apuração diária das multas, com pendências e quarentena
- Job `fechamento_multas`, com versões e reprocesso
- View `entregas_gold.vw_conferencia_multas`, para o portal das transportadoras
- Página de multas no painel Entregas

## Conferência por script
6 de 6 gates passaram. Critérios de aceite com verificação: 26 de 26.

## Riscos
- **Aceitos por você:** R-1, R-2 e R-4
- **Técnico, assumido pelo squad:** R-3

## O que falta você fazer
1. Cadastrar os feriados de 2027 antes de 04/01.
2. Trocar o token do hub, que está no histórico do git, e criar o secret.
3. Confirmar com Operações como o hub manda a correção de um evento.
4. Ativar os agendamentos.
""")


def rodar(raiz, velocidade=1.0):
    v = max(velocidade, 0.1)
    time.sleep(1.5)
    terminaram = 0

    def pergunta(pid, perguntas, padrao):
        ev(raiz, "lider", "aguardando", " ".join(q["question"] for q in perguntas), pergunta=True)
        r = perguntar(raiz, pid, perguntas, 30 / v)
        return " · ".join(f"{q} → {resp}" for q, resp in r.items()) if r else padrao

    for passo in ROTEIRO:
        tipo, espera = passo[0], 0.6
        if tipo == "ev":
            _, agente, ev_tipo, texto, extra = passo
            extra = dict(extra)
            uso = extra.pop("uso", None)
            ev(raiz, agente, ev_tipo, texto, **extra)
            if uso:
                terminaram += 1
                registrar_uso(raiz, uso, agente, terminaram)
            espera = 2.6 if ev_tipo in ("fala", "aguardando", "humano") else 1.6
        elif tipo == "interrompido":  # nenhum fim_agente: foi assim que o hook viu
            terminaram += 1
            registrar_uso(raiz, passo[2], passo[1], terminaram, interrompido=True)
            espera = 3
        elif tipo == "doc":
            escrever(raiz, passo[1], passo[2])
        elif tipo == "estado":
            estado(raiz, **passo[1])
            espera = 0.3
        elif tipo == "perguntar":
            ev(raiz, "humano", "humano", pergunta(*passo[1:]))
        elif tipo == "aprovar":
            estado(raiz, aprovacao="pendente")
            r = pergunta("demo-plano", APROVAR, "Aprovado. Pode seguir com o plano e as premissas como estão, até o fim.")
            estado(raiz, aprovacao="aprovado")
            ev(raiz, "humano", "humano", r + ("" if r.startswith("Aprovado") else " (no demo, segue como aprovado)"))
        elif tipo == "riscos":
            r = pergunta("demo-riscos", ACEITAR, "Aceito R-1, R-2 e R-4 até 03/01.")
            textos = {p[0].strip(): p[3] for p in (item.split(">") for item in RISCOS.split(";"))}
            estado(raiz, riscos_decididos={i: {"decisao": "aceito", "motivo": "demo", "texto": textos[i]} for i in ("R-1", "R-2", "R-4")})
            ev(raiz, "humano", "humano", r + (" (no demo, segue como aceito)" if "Corrigir" in r else ""))
        elif tipo == "concluir":
            entrega_demo(raiz)
            concluir(raiz)
        else:
            espera = passo[1]
        time.sleep(espera / v)


if __name__ == "__main__":
    r = preparar()
    print(r)
    rodar(r, 20)
    shutil.rmtree(r)
