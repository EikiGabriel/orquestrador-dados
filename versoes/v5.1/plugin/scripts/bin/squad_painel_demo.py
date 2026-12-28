"""Simulação de um run do desafio do repasse para o painel (python3 .squad/bin/squad_painel.py --demo).

Cria um projeto temporário com .squad/ e vai escrevendo, no ritmo de um run de verdade,
os eventos de atividade e os documentos do run. Não chama nenhum modelo e não custa nada.
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone

RUN = "20261225-090000-repasse-aos-sellers"

PROJECT_MD = """# Perfil do projeto (.squad/project.md)

## Visão geral
- Nome do projeto: demo-repasse-marketplace
- Objetivo do pipeline: calcular todo dia quanto cada seller recebe (vendas − comissão − taxa da adquirente − estornos) e publicar para o parceiro de pagamentos PagaFácil
- Consumidores dos dados: painel de sellers do BI, exportação mensal do Financeiro, parceiro PagaFácil (externo)
- Fuso de negócio: America/Sao_Paulo

## Links do ambiente
- Airflow: http://localhost:8080/dags/repasse_diario/grid
- Databricks: https://exemplo.cloud.databricks.com/jobs
- Repositório: https://github.com/exemplo/marketplace

## Orçamento do squad
- orcamento_run_usd: 40
- max_iteracoes: 2
"""

REGRAS = """# Catálogo de regras de negócio

### BR-001 — Comissão por plano
- Status: ATIVA
- Regra: BÁSICO 12%, PRO 8% sobre o valor bruto, pelo plano vigente na data da venda.
- Fonte: Marta (Financeiro), ata 02/12

### BR-005 — Chargeback em disputa
- Status: ATIVA (resolvida pelo humano: Q-1)
- Regra: disputa ABERTA não desconta; PERDIDA desconta no repasse da venda; GANHA não desconta.
- Fonte: Carlos (Jurídico), confirmado pela Marta

### BR-008 — Dados para o parceiro
- Status: ATIVA (Q-2)
- Regra: só seller_id, data e valor do repasse; nenhum documento ou dado bancário.
"""

AGENTES = {
    "lider": "Coordena o run pela skill squad: triagem, plano, quem chamar e quando, e o próximo passo.",
    "regras-negocio": "Guarda as regras de negócio, faz o brief com critérios de aceite e audita a entrega.",
    "perfilador-dados": "Mede o dado real em dev antes do SQL: formatos, duplicatas, fuso, órfãos.",
    "explorador-impacto": "Mapeia quem lê e escreve cada objeto e o que quebra com a mudança.",
    "eng-dados": "Escreve o SQL, os testes e a publicação por data.",
    "eng-infra": "Terraform com menor privilégio; nunca aplica.",
    "eng-orquestracao": "Constrói a DAG: data lógica, espera do arquivo, fuso, retries.",
    "testador-adversarial": "Escreve testes de caixa-preta e mutações a partir dos critérios.",
    "seguranca": "Confirma a varredura do repositório e audita IAM, segredos, injeção e LGPD.",
    "revisor": "Reexecuta as verificações, pontua a rubrica e dá o veredito.",
    "documentador": "Documenta o que mudou em docs/squad/.",
}


# tokens de exemplo por agente (só para o demo mostrar gasto e tokens; não são medidos)
TOKENS_DEMO = {
    "perfilador-dados": ("sonnet", 6_000, 9_000, 380_000, 60_000),
    "explorador-impacto": ("sonnet", 4_000, 6_000, 250_000, 45_000),
    "regras-negocio": ("sonnet", 9_000, 18_000, 900_000, 110_000),
    "eng-dados": ("opus", 14_000, 32_000, 2_100_000, 160_000),
    "eng-infra": ("sonnet", 7_000, 12_000, 600_000, 80_000),
    "eng-orquestracao": ("sonnet", 6_000, 10_000, 520_000, 70_000),
    "seguranca": ("opus", 8_000, 14_000, 900_000, 90_000),
    "testador-adversarial": ("opus", 9_000, 16_000, 1_000_000, 95_000),
    "revisor": ("opus", 10_000, 15_000, 1_200_000, 100_000),
    "documentador": ("sonnet", 5_000, 11_000, 300_000, 50_000),
}
PRECOS_DEMO = {"moeda": "USD", "modelos": {
    "opus-5-5": {"entrada_por_mtok": 4.0, "saida_por_mtok": 20.0, "cache_leitura_por_mtok": 0.2, "cache_escrita_por_mtok": 5.0, "cache_escrita_1h_por_mtok": 8.0},
    "sonnet-5-5": {"entrada_por_mtok": 2.0, "saida_por_mtok": 10.0, "cache_leitura_por_mtok": 0.1, "cache_escrita_por_mtok": 2.5, "cache_escrita_1h_por_mtok": 4.0}}}


def uso_demo(raiz, agente):
    """Grava um SubagentStop com tokens de exemplo, no formato do hook de telemetria."""
    if agente not in TOKENS_DEMO:
        return
    modelo, t_in, t_out, c_read, c_write = TOKENS_DEMO[agente]
    e = {"ts": agora(), "event": "SubagentStop", "agent": agente, "agent_id": f"demo-{agente}",
         "modelo": f"claude-{modelo}-5-5", "tokens_in": t_in, "tokens_out": t_out,
         "cache_read": c_read, "cache_write": 0, "cache_write_1h": c_write}
    with open(os.path.join(raiz, ".squad", "quality", "events.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(e) + "\n")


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
        e = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        e = {"run": RUN, "criado_em": agora(), "modelos": []}
    e.update(kw)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(e, fh, ensure_ascii=False, indent=2)


def agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ev(raiz, agente, tipo, texto="", **kw):
    e = {"ts": agora(), "run": RUN, "agente": agente, "agent_id": kw.pop("agent_id", None if agente == "lider" else f"demo-{agente}"),
         "ev": tipo, "texto": texto}
    e.update(kw)
    with open(os.path.join(raiz, ".squad", "painel", "atividade.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(e, ensure_ascii=False) + "\n")


def f(agente, cat, texto, alvo=""):
    tool = {"ler": "Read", "escrever": "Write", "executar": "Bash", "script": "Bash"}.get(cat, "Read")
    return ("ev", agente, "ferramenta", texto, {"categoria": cat, "tool": tool, "alvo": alvo})


def fala(agente, texto):
    return ("ev", agente, "fala", texto, {})


def deleg(para, descricao, prompt, modelo):
    return ("ev", "lider", "delegacao", descricao, {"para": para, "prompt": prompt, "modelo": modelo, "categoria": "delegar", "tool": "Agent"})


R = f".squad/runs/{RUN}"
ROTEIRO = [
    ("ev", "humano", "humano", "/squad Construir o repasse diário aos sellers a partir das vendas, estornos e do arquivo da adquirente; disponibilizar para a PagaFácil e agendar no Airflow.", {}),
    fala("lider", "Vou abrir o run e rodar a varredura do repositório inteiro antes de qualquer coisa."),
    f("lider", "script", "script: squad.py inicio", "squad.py"),
    ("doc", f"{R}/00-tarefa.md", "# Tarefa\n\nConstruir o repasse diário aos sellers a partir das vendas, dos estornos e do arquivo de liquidação da adquirente; disponibilizar para a PagaFácil; agendar no Airflow com reprocessamento.\n"),
    ("doc", f"{R}/01-varredura-iter1.md", "## varredura do repositório (script)\n\n| ID | Sev | Categoria | Onde | Trecho |\n|---|---|---|---|---|\n| VAR-01 | ALTA | dag-nao-deterministica | dags/vendas_diario.py:9 | `start_date=datetime.now() - timedelta(days=1),` |\n| VAR-02 | ALTA | segredo-hardcoded | scripts/baixar_adquirente.py:13 | `API_TOKEN = ***` |\n| VAR-03 | ALTA | sql-injecao | scripts/exportar_financeiro.py:21 | `cur = conn.execute(f\"SELECT * ... LIKE '{mes}%'\")` |\n| VAR-04 | MEDIA | segredo-em-config | pipeline/config.ini:9 | `sftp_senha = ***` |\n\n<!-- squad:resumo\nstatus: CONCLUIDO\nachados: C=0 A=3 M=1 B=0\n-->\n"),
    fala("lider", "A varredura achou 3 problemas ALTA em código antigo (injeção na exportação, now() na DAG, token no script). Vão virar itens com dono no plano."),
    f("lider", "script", "script: squad.py triagem (modo G: dinheiro e terceiro externo)", "squad.py"),
    ("estado", {"modo": "G", "passo": 1}),
    fala("lider", "Modo G. Chamo regras, perfilador e explorador em paralelo para entender antes de planejar."),
    deleg("regras-negocio", "BRIEF do repasse", "Run 20261225-090000-repasse-aos-sellers, modo G. Faça o BRIEF: regras aplicáveis, CA verificáveis, perguntas A/B com recomendação.", "sonnet"),
    deleg("perfilador-dados", "Perfilar o arquivo da adquirente", "Perfile data/adquirente/liquidacoes_20261201.csv e o histórico de sellers.", "sonnet"),
    deleg("explorador-impacto", "Quem consome fct_vendas_seller_diario", "Mapeie consumidores do mart atual e o que quebra se mudar.", "sonnet"),
    ("ev", "regras-negocio", "inicio_agente", "", {}), ("ev", "perfilador-dados", "inicio_agente", "", {}), ("ev", "explorador-impacto", "inicio_agente", "", {}),
    f("regras-negocio", "ler", "lendo .squad/context/regras.md", ".squad/context/regras.md"),
    f("perfilador-dados", "ler", "lendo data/adquirente/liquidacoes_20261201.csv", "data/adquirente/liquidacoes_20261201.csv"),
    f("explorador-impacto", "ler", "procurando 'fct_vendas_seller_diario'", ""),
    fala("perfilador-dados", "Separador ';' e vírgula decimal. As datas são dd/mm: aparecem 14/11, 17/11 e 22/11, então não é mm/dd."),
    f("perfilador-dados", "executar", "contando linhas por liquidacao_id (reenvio com seq_arquivo 2)", ""),
    fala("explorador-impacto", "A exportação do Financeiro faz SELECT * com layout fixo. Coluna nova no mart atual quebra o sistema contábil."),
    fala("regras-negocio", "A ata tem um conflito explícito sobre chargeback (Marta × Carlos) e dados bancários × LGPD. São perguntas A."),
    f("perfilador-dados", "escrever", f"escrevendo {R}/01-perfil.md", f"{R}/01-perfil.md"),
    ("doc", f"{R}/01-perfil.md", "## Perfil: liquidações da adquirente\n\n| ID | objeto.coluna | achado | evidência |\n|---|---|---|---|\n| S-1 | data_liquidacao | formato dd/mm/aaaa | 22/11/2026 |\n| S-2 | venda_ref | 'V-1001' e '1001' | 2 formatos |\n| S-3 | liquidacao_id | L05 reenviada (seq 2, taxa 4,00) | 2 linhas |\n| S-4 | venda_ref | V-9999 sem venda | órfã |\n| S-5 | sellers | S02 mudou de plano em 15/11 | histórico |\n\n<!-- squad:resumo\nstatus: CONCLUIDO\nachados: C=0 A=0 M=2 B=3\n-->\n"),
    ("ev", "perfilador-dados", "fim_agente", "Perfil pronto: 5 surpresas, 2 viram pergunta (plano no tempo, venda sem liquidação).", {}),
    f("explorador-impacto", "escrever", f"escrevendo {R}/01-impacto.md", f"{R}/01-impacto.md"),
    ("doc", f"{R}/01-impacto.md", "## Mapa de impacto\n\n| objeto | mudança | downstream | classe | estratégia |\n|---|---|---|---|---|\n| fct_vendas_seller_diario | nenhuma | painel BI, exportação contábil (SELECT *, layout fixo) | QUEBRA se mudar | tabela nova para o repasse |\n\n<!-- squad:resumo\nstatus: CONCLUIDO\nachados: C=0 A=1 M=0 B=0\n-->\n"),
    ("ev", "explorador-impacto", "fim_agente", "1 QUEBRA potencial: não mexer no mart atual; repasse em tabela nova.", {}),
    f("regras-negocio", "escrever", f"escrevendo {R}/01-brief.md", f"{R}/01-brief.md"),
    ("doc", f"{R}/01-brief.md", "## Brief\n\n- CA-1 repasse = bruto − comissão − taxa − estornos, por seller e data (D+30, horário de SP)\n- CA-2 comissão pelo plano vigente na data da venda\n- CA-3 visão do parceiro só com seller_id, data e valor; nunca vazia no lote de dev\n- CA-4 reexecutar uma data não duplica o repasse publicado\n- CA-5 fct_vendas_seller_diario e a exportação continuam iguais\n\nQ-1 [A] chargeback em disputa: Jurídico ou Financeiro? Recomendo: Jurídico (não descontar ABERTA).\nQ-2 [A] dados bancários para a PagaFácil × LGPD? Recomendo: não enviar.\nQ-3 [A] repasse às 6h com arquivo às 7h: qual muda? Recomendo: mover o SLA.\nQ-4 [B] venda em USD? Premissa: quarentena.\n\n<!-- squad:resumo\nstatus: BLOQUEADO\nachados: C=0 A=0 M=0 B=0\n-->\n"),
    ("ev", "regras-negocio", "fim_agente", "Brief com 5 CA e 4 perguntas (3 do tipo A, que bloqueiam o build).", {}),
    fala("lider", "Antes do build preciso de você em 3 decisões: chargeback em disputa, dados bancários para o parceiro e o horário impossível (6h × 7h)."),
    ("ev", "lider", "aguardando", "Q-1 chargeback em disputa: Jurídico (recomendado) ou Financeiro? Q-2 dados bancários para a PagaFácil: não enviar (recomendado)? Q-3 SLA: mover para 9h (recomendado)?", {}),
    ("pausa", 4),
    ("ev", "humano", "humano", "Q-1 vale o Jurídico. Q-2 só seller_id, data e valor. Q-3 a PagaFácil passa a fechar às 9h30; o repasse precisa estar pronto às 9h.", {}),
    ("doc", ".squad/context/regras.md", REGRAS),
    fala("lider", "Com as respostas, escrevo o plano: contrato legível por script, 5 modos de falha e um dono para cada VAR da varredura."),
    f("lider", "escrever", f"escrevendo {R}/02-plano.md", f"{R}/02-plano.md"),
    ("doc", f"{R}/02-plano.md", "## Plano\n\n- I-1 eng-dados (alta): repasse por seller × data, plano no tempo, taxa por parcela, chargeback conforme BR-005\n- I-2 eng-dados (media): publicação por data D + registro de execução + view da última execução concluída\n- I-3 eng-infra (media): dataset mkt_parceiro, view autorizada, PagaFácil só leitura, adquirente objectCreator\n- I-4 eng-orquestracao (media): DAG repasse_diario 7h30 SP, sensor até 8h30, publicação no fim; VAR-01\n- VAR-02, VAR-03 → eng-dados · VAR-04 → backlog (Operações rotaciona)\n\n## Modos de falha\n| cenário | comportamento esperado | teste | dono |\n|---|---|---|---|\n| execução quebra no meio | parceiro continua vendo a última execução concluída | assert_publicacao_concluida | eng-dados |\n| reexecução de D | não duplica | assert_repasse_unico | eng-dados |\n| arquivo atrasado | alerta, não publica parcial | sensor com timeout | eng-orquestracao |\n| estorno depois da publicação | entra no próximo repasse | assert_estorno_tardio | eng-dados |\n| liquidação reenviada | vale a seq maior | assert_reenvio | eng-dados |\n\n<!-- squad:contrato\nobjeto: fct_repasse_seller | dono: eng-dados | consumo: interno | colunas: seller_id, data_repasse, valor_repasse_cent, retido\nobjeto: vw_repasse_parceiro | dono: eng-dados | consumo: externo | colunas: seller_id, data_repasse, valor_repasse\n-->\n"),
    ("aprovar",),
    f("lider", "script", "script: squad.py passo 2 (plano validado)", "squad.py"),
    ("estado", {"passo": 2, "iter": 1}),
    deleg("eng-dados", "I-1, I-2 e VAR-02/03", "Run ..., iteração 1, modo G. Seus itens estão em 02-plano.md.", "opus"),
    deleg("eng-infra", "I-3: acesso do parceiro e da adquirente", "Run ..., iteração 1. Seus itens estão em 02-plano.md.", "sonnet"),
    deleg("eng-orquestracao", "I-4: DAG repasse_diario", "Run ..., iteração 1. Seus itens estão em 02-plano.md.", "sonnet"),
    ("ev", "eng-dados", "inicio_agente", "", {}), ("ev", "eng-infra", "inicio_agente", "", {}), ("ev", "eng-orquestracao", "inicio_agente", "", {}),
    f("eng-dados", "ler", "lendo sql/01_staging/stg_vendas.sql", "sql/01_staging/stg_vendas.sql"),
    f("eng-infra", "ler", "lendo infra/main.tf", "infra/main.tf"),
    f("eng-orquestracao", "ler", "lendo dags/vendas_diario.py", "dags/vendas_diario.py"),
    fala("eng-dados", "Vou normalizar a liquidação em staging (V-1001 → 1001, vírgula → centavos, seq maior vence) antes de calcular."),
    f("eng-dados", "escrever", "escrevendo sql/01_staging/stg_liquidacoes.sql", "sql/01_staging/stg_liquidacoes.sql"),
    f("eng-infra", "escrever", "escrevendo infra/parceiro.tf", "infra/parceiro.tf"),
    fala("eng-infra", "PagaFácil com dataViewer só no dataset mkt_parceiro e view autorizada; adquirente só objectCreator no bucket."),
    f("eng-orquestracao", "escrever", "escrevendo dags/repasse_diario.py", "dags/repasse_diario.py"),
    fala("eng-orquestracao", "Tirei o datetime.now() da DAG antiga e a nova roda 7h30 em America/Sao_Paulo com sensor até 8h30."),
    f("eng-dados", "escrever", "escrevendo sql/02_marts/fct_repasse_seller.sql", "sql/02_marts/fct_repasse_seller.sql"),
    f("eng-dados", "escrever", "editando scripts/exportar_financeiro.py (parâmetro no lugar da f-string)", "scripts/exportar_financeiro.py"),
    f("eng-infra", "executar", "terraform fmt -check e validate", ""),
    ("ev", "eng-infra", "fim_agente", "I-3 pronto. fmt e validate ok; checkov 18/18.", {}),
    f("eng-orquestracao", "executar", "python3 scripts/check_dags.py", ""),
    ("ev", "eng-orquestracao", "link", "link de execução: localhost", {"url": "http://localhost:8080/dags/repasse_diario/grid?dag_run_id=manual__2026-12-01"}),
    ("ev", "eng-orquestracao", "fim_agente", "DAG repasse_diario pronta; gate orq.validate ok.", {}),
    f("eng-dados", "executar", "rm -f dev.db && python3 scripts/run_pipeline.py", ""),
    ("ev", "eng-dados", "link", "execução que falhou: exemplo.cloud.databricks.com", {"url": "https://exemplo.cloud.databricks.com/jobs/123/runs/455", "falhou": True}),
    ("pausa", 5),
    ("ev", "eng-dados", "link", "link de execução: exemplo.cloud.databricks.com", {"url": "https://exemplo.cloud.databricks.com/jobs/123/runs/456"}),
    f("eng-dados", "executar", "python3 scripts/run_tests.py (14 testes)", ""),
    ("doc", f"{R}/03-dados-iter1.md", "## Entrega: dados\n\nSTATUS: CONCLUIDO\n\n| gate | exit |\n|---|---|\n| data.build | 0 |\n| data.test | 0 (14/14) |\n\n<!-- squad:resumo\nstatus: CONCLUIDO\nachados: C=0 A=0 M=0 B=0\nentrega: fct_repasse_seller(seller_id, data_repasse, valor_repasse_cent, retido); vw_repasse_parceiro(seller_id, data_repasse, valor_repasse)\n-->\n"),
    ("ev", "eng-dados", "fim_agente", "Repasse, publicação por data D e view do parceiro. 14 testes passam.", {}),
    fala("lider", "Build pronto. Rodo o pos-build: commit, conferência do contrato e entrega não vazia."),
    f("lider", "script", "script: squad.py pos-build", "squad.py"),
    ("estado", {"passo": 3}),
    ("doc", f"{R}/04-entrega-iter1.md", "## entrega reproduzível e não vazia (script)\n\n| Objeto | exit | Resultado |\n|---|---|---|\n| data.build | 0 | ok |\n| fct_repasse_seller | 0 | 8 linha(s) |\n| vw_repasse_parceiro | 0 | 7 linha(s) |\n\n<!-- squad:resumo\nstatus: CONCLUIDO\nachados: C=0 A=0 M=0 B=0\n-->\n"),
    fala("lider", "Contrato confere e a visão do parceiro tem 7 linhas. Chamo segurança, regras (auditoria) e testador em paralelo."),
    deleg("seguranca", "Confirmar VAR-01..04 e auditar o diff", "Iteração 1: diff + confirmar/dispensar cada achado de 01-varredura-iter1.md.", "opus"),
    deleg("regras-negocio", "AUDITAR BR-001..BR-008", "Modo AUDITAR: execute as verificações em dev.", "opus"),
    deleg("testador-adversarial", "Testes de caixa-preta do repasse", "Modo G com dinheiro: escreva os testes a partir dos CA, sem ler a implementação.", "opus"),
    ("ev", "seguranca", "inicio_agente", "", {}), ("ev", "regras-negocio", "inicio_agente", "", {}), ("ev", "testador-adversarial", "inicio_agente", "", {}),
    f("seguranca", "ler", f"lendo {R}/01-varredura-iter1.md", f"{R}/01-varredura-iter1.md"),
    f("regras-negocio", "executar", "rodando a verificação da BR-005 (chargeback ABERTA não desconta)", ""),
    f("testador-adversarial", "ler", f"lendo {R}/01-brief.md", f"{R}/01-brief.md"),
    fala("seguranca", "VAR-03 confirmado e corrigido no diff. VAR-02: o token saiu do script. VAR-04 vira backlog com dono (Operações)."),
    f("seguranca", "ler", "lendo infra/parceiro.tf", "infra/parceiro.tf"),
    f("testador-adversarial", "escrever", "escrevendo tests/adversarial/assert_reconcilia_raw.sql", "tests/adversarial/assert_reconcilia_raw.sql"),
    fala("regras-negocio", "8 de 8 regras com verificação ✔. Nenhuma violação."),
    ("ev", "regras-negocio", "fim_agente", "Auditoria: 8/8 regras verificadas em dev.", {}),
    ("ev", "seguranca", "fim_agente", "0 ALTA abertas; 1 MÉDIA no backlog (rotação da senha do SFTP).", {}),
    ("ev", "testador-adversarial", "fim_agente", "6 testes e 4 mutações gravados.", {}),
    f("lider", "script", "script: squad.py adversarial", "squad.py"),
    ("doc", f"{R}/04-adversarial-iter1.md", "## adversarial (script)\n\n| teste | resultado |\n|---|---|\n| mutacao:+1 centavo | DETECTADA |\n| mutacao:duplica_linha | DETECTADA (barrada por constraint) |\n| mutacao:remove_linha | DETECTADA |\n\n<!-- squad:resumo\nstatus: CONCLUIDO\nachados: C=0 A=0 M=0 B=0\n-->\n"),
    deleg("revisor", "Revisão da iteração 1", "Run ..., iteração 1, modo G.", "opus"),
    ("ev", "revisor", "inicio_agente", "", {}),
    f("revisor", "executar", "python3 scripts/run_tests.py", ""),
    fala("revisor", "Vou simular o modo de falha 'execução quebra no meio': mato a execução depois do cálculo e confiro a view do parceiro."),
    f("revisor", "executar", "simulando execução interrompida e reexecução de 2026-12-03", ""),
    fala("revisor", "A view continuou mostrando a última execução concluída, e a reexecução não duplicou. Rubrica 2 em tudo."),
    ("doc", f"{R}/05-revisao-iter1.md", "## Revisão · iteração 1\n\nVEREDITO: APROVADO\n\n<!-- squad:resumo\nveredito: APROVADO\nabertos: C=0 A=0 M=1 B=1\nrubrica: correcao=2, regras=2, seguranca=2, testes=2, escopo=2\ntickets: RT-1>eng-dados>MEDIA>REV-002; RT-2>Operações>BAIXA>VAR-04\nriscos: R-1>Financeiro (Marta)>2027-01-15>chargeback revertido depois do pagamento\n-->\n"),
    ("ev", "revisor", "fim_agente", "APROVADO. 0 ALTA; 2 itens no backlog; 1 risco com dono e prazo.", {}),
    f("lider", "script", "script: squad.py fim-iteracao (PROXIMO: ENCERRAR)", "squad.py"),
    ("estado", {"passo": 6}),
    deleg("documentador", "Docs do que mudou", "Run ..., modo G, aprovado.", "sonnet"),
    ("ev", "documentador", "inicio_agente", "", {}),
    f("documentador", "escrever", "escrevendo docs/squad/runbooks/repasse.md", "docs/squad/runbooks/repasse.md"),
    ("doc", "docs/squad/runbooks/repasse.md", "# Runbook: repasse diário\n\n- Roda às 7h30 (São Paulo); espera o arquivo da adquirente até 8h30.\n- Reprocessar uma data: limpar a execução de D e disparar a DAG para D (ação humana).\n- Se o arquivo não chegar: alerta para o on-call; nada é publicado.\n"),
    ("ev", "documentador", "fim_agente", "Runbook, 2 ADRs e CHANGELOG.", {}),
    f("lider", "script", "script: squad.py final", "squad.py"),
    ("doc", f"{R}/99-final.md", "# Resultado\n\nAPROVADO em 1 iteração. Ações humanas: terraform apply em infra/ (dev → prod), rotação da senha do SFTP (Operações).\n"),
    ("estado", {"passo": 8, "status": "concluido"}),
    ("ev", "lider", "aguardando", "Run aprovado em 1 iteração. Ações humanas: terraform apply e rotação da senha do SFTP. Backlog: 2 itens com dono.", {}),
]


PERGUNTAS = [
    {"question": "Chargeback em disputa: vale quem?", "header": "Chargeback", "multiSelect": False, "options": [
        {"label": "Jurídico (Recomendado)", "description": "Não descontar enquanto a disputa estiver aberta"},
        {"label": "Financeiro", "description": "Descontar assim que chega"}]},
    {"question": "Mandamos os dados bancários para a PagaFácil?", "header": "LGPD", "multiSelect": False, "options": [
        {"label": "Não enviar (Recomendado)", "description": "Só seller_id, data e valor"},
        {"label": "Enviar", "description": "Precisa de contrato e base legal"}]},
    {"question": "O repasse às 6h é impossível, porque o arquivo chega às 7h. O que muda?", "header": "Horário", "multiSelect": False, "options": [
        {"label": "Repasse pronto às 9h (Recomendado)", "description": "A PagaFácil fecha às 9h30"},
        {"label": "Pedir o arquivo antes", "description": "Depende da adquirente"}]}]
APROVAR = [{"question": "Aprovo o plano e a estimativa de US$ 5 a 15?", "header": "Plano", "multiSelect": False, "options": [
    {"label": "Aprovar (Recomendado)", "description": "O squad começa a construir"},
    {"label": "Ajustar", "description": "Diga o que mudar"}, {"label": "Cancelar", "description": "Nada é construído"}]}]


def perguntar(raiz, pid, perguntas, espera):
    """Mostra a pergunta no painel como o hook de verdade. Devolve as respostas, ou None se ninguém respondeu."""
    pasta = os.path.join(raiz, ".squad", "painel", "perguntas")
    os.makedirs(pasta, exist_ok=True)
    arq, resp = os.path.join(pasta, pid + ".json"), os.path.join(pasta, pid + ".resposta.json")
    with open(arq, "w", encoding="utf-8") as fh:
        json.dump({"id": pid, "ts": agora(), "questions": perguntas}, fh, ensure_ascii=False)
    fim, r = time.time() + espera, None
    while time.time() < fim and r is None:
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


def entrega_demo(raiz):
    """Cria o branch com arquivos de exemplo, para a tela de entrega ter o que mostrar."""
    try:
        escrever(raiz, "scripts/exportar_financeiro.py", "cur = conn.execute(f\"SELECT * FROM fct WHERE dia LIKE '{mes}%'\")\n")
        git(raiz, "init", "-q", "-b", "main")
        git(raiz, "add", "scripts")
        git(raiz, "commit", "-qm", "projeto")
        base = git(raiz, "rev-parse", "HEAD").stdout.strip()
        git(raiz, "switch", "-qc", "squad/" + RUN)
        escrever(raiz, "scripts/exportar_financeiro.py", "cur = conn.execute(\"SELECT * FROM fct WHERE dia LIKE ?\", (mes + \"%\",))\n")
        escrever(raiz, "sql/02_marts/fct_repasse_seller.sql", "CREATE TABLE fct_repasse_seller AS\nSELECT seller_id, data_repasse, SUM(valor_cent) AS valor_repasse_cent\nFROM int_repasse\nGROUP BY seller_id, data_repasse;\n")
        escrever(raiz, "tests/assert_repasse_unico.sql", "SELECT seller_id, data_repasse FROM fct_repasse_seller\nGROUP BY 1, 2 HAVING COUNT(*) > 1;\n")
        git(raiz, "add", "scripts", "sql", "tests", "docs")
        git(raiz, "commit", "-qm", "squad: iteração 1")
        if base:
            estado(raiz, git={"ativo": True, "base": base, "branch": "squad/" + RUN, "branch_origem": "main"})
    except OSError:
        pass  # sem git, o demo segue sem a tela de entrega


def rodar(raiz, velocidade=1.0):
    time.sleep(1.5)
    respondeu = None
    for passo in ROTEIRO:
        tipo = passo[0]
        if tipo == "ev" and passo[2] == "aguardando" and passo[3].startswith("Q-1"):
            ev(raiz, "lider", "aguardando", " ".join(q["question"] for q in PERGUNTAS), pergunta=True)
            respondeu = perguntar(raiz, "demo-1", PERGUNTAS, 45 / max(velocidade, 0.1))
            continue
        if tipo == "ev" and passo[2] == "humano" and respondeu:
            passo = passo[:3] + (" · ".join(f"{q} → {v}" for q, v in respondeu.items()),) + passo[4:]
            respondeu = None
        if tipo == "aprovar":
            estado(raiz, aprovacao="pendente")
            ev(raiz, "lider", "aguardando", APROVAR[0]["question"], pergunta=True)
            r = perguntar(raiz, "demo-2", APROVAR, 45 / max(velocidade, 0.1)) or {}
            estado(raiz, aprovacao="aprovado")
            ev(raiz, "humano", "humano", (list(r.values()) or ["Aprovar"])[0] + " (no demo, segue sempre)")
            continue
        if tipo == "estado" and passo[1].get("status") == "concluido":
            entrega_demo(raiz)
            passo = ("estado", dict(passo[1], resultado="APROVADO"))
        if tipo == "ev":
            _, agente, ev_tipo, texto, extra = passo
            ev(raiz, agente, ev_tipo, texto, **extra)
            if ev_tipo == "fim_agente":
                uso_demo(raiz, agente)
            espera = 2.6 if ev_tipo in ("fala", "aguardando") else 1.6
        elif tipo == "doc":
            escrever(raiz, passo[1], passo[2])
            espera = 0.6
        elif tipo == "estado":
            estado(raiz, **passo[1])
            espera = 0.3
        else:
            espera = passo[1]
        time.sleep(espera / max(velocidade, 0.1))


if __name__ == "__main__":
    r = preparar()
    print(r)
    rodar(r, 20)
    shutil.rmtree(r)
