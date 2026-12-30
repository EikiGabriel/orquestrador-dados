#!/usr/bin/env python3
"""Painel ao vivo do Data Squad: veja os agentes trabalhando e os documentos do projeto.

Abre sozinho quando você manda /regras, /squad, /squad-retomar ou /painel no Claude Code
(desligue com "- painel_automatico: nao" no project.md). Para abrir à mão, na raiz do projeto:
  python3 .squad/bin/squad_painel.py              abre http://127.0.0.1:8765
  python3 .squad/bin/squad_painel.py --porta 9000
  python3 .squad/bin/squad_painel.py --demo       simula um run do desafio do repasse (sem squad, sem custo)

O painel lê arquivos do projeto (.squad/ e docs/squad/) e só escuta em 127.0.0.1.
O chat grava mensagens em .squad/painel/mensagens.jsonl (o hook squad_mensagens.py entrega).
Se o líder estiver parado, o painel retoma a sessão dele (claude -p --resume) para ler a
mensagem; desligue com --sem-retomar ou na caixinha do chat. Envio só com o token da página.
Os eventos vêm do hook squad_atividade (.squad/painel/atividade.jsonl); os documentos, de
.squad/runs/<run>/, .squad/context/, .squad/project.md e dos prompts dos agentes.
Segredos e CPF/e-mail são mascarados de novo antes de ir para o navegador.
"""
import argparse
import glob
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
try:
    import squad_segredos
except ImportError:  # rodando de dentro do plugin: o módulo fica em scripts/hooks
    sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "hooks"))
    try:
        import squad_segredos
    except ImportError:  # pragma: no cover
        squad_segredos = None

import squad_entrega  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(AQUI))
CPF_RE = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
NOMES_RUN = [
    (r"^00-tarefa", "Tarefa (pedido original)"), (r"^01-varredura", "Varredura do repositório (script)"),
    (r"^01-brief", "Brief: critérios de aceite"), (r"^01-perfil", "Perfil dos dados"),
    (r"^01-impacto", "Mapa de impacto"), (r"^02-plano", "Plano, contrato e modos de falha"),
    (r"^03-dados", "Entrega: dados e SQL"), (r"^03-infra", "Entrega: infraestrutura"),
    (r"^03-orquestracao", "Entrega: orquestração"), (r"^03-testes-adv", "Testes adversariais"),
    (r"^04-conferencia", "Conferência do contrato (script)"), (r"^04-entrega", "Entrega não vazia (script)"),
    (r"^04-seguranca", "Auditoria de segurança"), (r"^04-regras", "Auditoria de regras"),
    (r"^04-adversarial", "Mutações e testes adversariais (script)"), (r"^05-conferencia", "Conferência final (script)"), (r"^05-revisao", "Revisão e veredito"),
    (r"^06-docs", "Documentação gerada"), (r"^99-final", "Resultado final"),
]


# ----------------------------------------------------------------- leitura ----
def ler(p, limite=600_000):
    try:
        with open(p, encoding="utf-8", errors="replace") as fh:
            return fh.read(limite)
    except OSError:
        return ""


def mascarar(texto):
    if squad_segredos:
        try:
            texto = squad_segredos.mascarar(texto, root=ROOT, hashes=squad_segredos.segredos_conhecidos(ROOT, max_idade=60))
        except Exception:
            pass
    texto = CPF_RE.sub(lambda m: m.group(0)[:3] + ".***.***-" + m.group(0)[-2:], texto)
    return EMAIL_RE.sub(lambda m: m.group(0) if m.group(0).endswith(".gserviceaccount.com") else "***@***", texto)


def jsonl(p):
    out = []
    for linha in ler(p, 50_000_000).splitlines():
        try:
            out.append(json.loads(linha))
        except ValueError:
            continue
    return out


def resumo(texto):
    m = re.search(r"<!--\s*squad:resumo(.*?)-->", texto, re.S)
    if not m:
        return None
    out = {}
    for linha in m.group(1).splitlines():
        if ":" in linha:
            k, v = linha.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def runs():
    lista = []
    for p in glob.glob(os.path.join(ROOT, ".squad", "runs", "*", "estado.json")):
        try:
            e = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        rid = os.path.basename(os.path.dirname(p))
        tarefa = ler(os.path.join(os.path.dirname(p), "00-tarefa.md")).strip().splitlines()
        lista.append({"id": rid, "status": e.get("status"), "modo": e.get("modo"), "iter": e.get("iter"),
                      "passo": e.get("passo"), "criado_em": e.get("criado_em"),
                      "tarefa": mascarar(next((l.lstrip("# ").strip() for l in tarefa if l.strip()), rid))[:160]})
    return sorted(lista, key=lambda r: r["id"], reverse=True)


LINK_RE = re.compile(r"^\s*[-*]\s*([^:<>\n]{1,40}):\s*(https?://\S+)\s*$", re.M)


def links_ambiente(texto):
    """Linhas '- Rótulo: https://...' da seção '## Links do ambiente' do project.md."""
    m = re.search(r"^##\s*Links do ambiente.*?$(.*?)(?=^##\s|\Z)", texto, re.M | re.S)
    if not m:
        return []
    corpo = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S)
    return [{"rotulo": r.strip(), "url": u} for r, u in LINK_RE.findall(corpo)][:12]


def projeto():
    texto = ler(os.path.join(ROOT, ".squad", "project.md"))
    campos = {}
    for k, rx in (("nome", r"Nome do projeto:\s*(.+)"), ("objetivo", r"Objetivo do pipeline:\s*(.+)"),
                  ("consumidores", r"Consumidores dos dados:\s*(.+)"), ("fuso", r"Fuso de negócio:\s*(.+)"),
                  ("orcamento", r"orcamento_run_usd:\s*([\d.,]+)"), ("max_iteracoes", r"max_iteracoes:\s*(\d+)")):
        m = re.search(rx, texto)
        if m and "<PREENCHER" not in m.group(1):
            campos[k] = mascarar(m.group(1).strip())
    campos["links"] = links_ambiente(texto)
    return campos


def etapas(arquivos):
    """Em que passo o run está, pelos arquivos que já existem."""
    nomes = " ".join(arquivos)
    marcos = [("inicio", r"00-tarefa|01-varredura"), ("entender", r"01-(brief|perfil|impacto)"), ("plano", r"02-plano"),
              ("build", r"03-"), ("auditoria", r"04-"), ("revisao", r"05-revisao"), ("fim", r"06-docs|99-final")]
    return [k for k, rx in marcos if re.search(rx, nomes)]


def linhas_com(texto, rx, limite=12):
    out = []
    for l in texto.splitlines():
        l = re.sub(r"^[-*•]\s+", "", l.strip().strip("|").strip())
        if l and re.search(rx, l) and not l.startswith(("<!--", "-->")):
            out.append(mascarar(re.sub(r"\s*\|\s*", " · ", l))[:240])
        if len(out) >= limite:
            break
    return out


def tickets(texto):
    r = resumo(texto) or {}
    out = []
    for item in re.split(r";", r.get("tickets", "")):
        p = [x.strip() for x in item.split(">")]
        if len(p) >= 3 and p[0]:
            out.append({"id": p[0], "dono": p[1], "sev": p[2].upper(), "origem": p[3] if len(p) > 3 else ""})
    return r.get("veredito", ""), out, r.get("riscos", "")


def lista_riscos(texto, est):
    import squad_conferencia as C
    return [{**{k: mascarar(r[k]) for k in ("id", "dono", "prazo", "texto")}, "situacao": C.situacao_risco(r, est.get("riscos_decididos"))}
            for r in C.riscos(texto)]


def custo(run):
    try:
        import squad_finops as F
        F.ROOT, F.FDIR = ROOT, os.path.join(ROOT, ".squad", "finops")
        s = F.summarize(run)
        return {"total": s["total"], "moeda": s["moeda"], "por_agente": s["por_agente"], "completo": s["completo"],
                "partes": s["partes"], "sem_registro": s["sem_registro"]}
    except BaseException:  # summarize chama sys.exit quando o run não existe
        return None


def estado_run(rid):
    pasta = os.path.join(ROOT, ".squad", "runs", rid)
    if not os.path.isdir(pasta):
        return None
    try:
        est = json.load(open(os.path.join(pasta, "estado.json"), encoding="utf-8"))
    except (OSError, ValueError):
        est = {}
    arquivos = sorted(f for f in os.listdir(pasta) if f.endswith(".md"))
    brief = ler(os.path.join(pasta, "01-brief.md")) + "\n" + ler(os.path.join(pasta, "02-plano.md"))
    revs = sorted(glob.glob(os.path.join(pasta, "05-revisao-iter*.md")))
    veredito, tks, riscos = tickets(ler(revs[-1])) if revs else ("", [], "")
    relatorios = []
    for f in arquivos:
        r = resumo(ler(os.path.join(pasta, f))) or {}
        relatorios.append({"arquivo": f, "status": r.get("veredito") or r.get("status") or "",
                           "achados": r.get("abertos") or r.get("achados") or "",
                           "mtime": os.path.getmtime(os.path.join(pasta, f))})
    return {"id": rid, "estado": {k: est.get(k) for k in ("status", "passo", "iter", "modo", "criado_em", "modelos")},
            "tarefa": mascarar(ler(os.path.join(pasta, "00-tarefa.md")).strip())[:2000],
            "etapas": etapas(arquivos), "relatorios": relatorios,
            "resultado": est.get("resultado"), "estimativa": est.get("estimativa"), "aprovacao": est.get("aprovacao"),
            "tem_branch": bool((est.get("git") or {}).get("ativo")), "pr": est.get("pr"),
            "ca": linhas_com(brief, r"\bCA-\d+"), "perguntas": linhas_com(brief, r"\bQ-\d+|PENDENTE|PERGUNTA"),
            "premissas": linhas_com(brief, r"PREMISSA|\bP-\d+\b", 8),
            "veredito": veredito, "tickets": tks, "riscos": mascarar(riscos), "riscos_lista": lista_riscos(riscos, est), "custo": custo(rid)}


def eventos(rid, pos):
    """Eventos do run a partir do byte `pos` do atividade.jsonl (o navegador pede só os novos)."""
    p = os.path.join(ROOT, ".squad", "painel", "atividade.jsonl")
    out, novo_pos = [], pos
    try:
        tamanho = os.path.getsize(p)
        if pos > tamanho:
            pos = 0
        with open(p, "rb") as fh:
            fh.seek(pos)
            bruto = fh.read(4_000_000)
        corte = bruto.rfind(b"\n") + 1
        novo_pos = pos + corte
        ultimo = (runs() or [{}])[0].get("id")
        for linha in bruto[:corte].decode("utf-8", "replace").splitlines():
            try:
                e = json.loads(linha)
            except ValueError:
                continue
            if e.get("run") == rid or (not e.get("run") and (rid == ultimo or not ultimo)):
                for k in ("texto", "prompt", "alvo"):
                    if isinstance(e.get(k), str):
                        e[k] = mascarar(e[k])
                out.append(e)
    except OSError:
        pass
    # bloqueios dos hooks de segurança entram na linha do tempo
    if pos == 0:
        ini = (estado_run(rid) or {}).get("estado", {}).get("criado_em") or ""
        for e in jsonl(os.path.join(ROOT, ".squad", "quality", "events.jsonl")):
            if e.get("event", "").endswith("Block") and (e.get("ts") or "") >= ini:
                ag = (e.get("agent") or "lider").split(":")[-1]
                out.append({"ts": e.get("ts"), "run": rid, "agente": "lider" if ag == "main" else ag, "ev": "bloqueio",
                            "texto": mascarar(f"{e['event']}: {e.get('reason') or e.get('path') or e.get('command') or ''}")[:300]})
        out.sort(key=lambda e: e.get("ts") or "")
    return {"pos": novo_pos, "eventos": out}


# -------------------------------------------------------------- documentos ----
def dir_agentes():
    candidatos = [os.path.join(ROOT, ".claude", "agents")]
    if os.environ.get("CLAUDE_PLUGIN_ROOT"):
        candidatos.append(os.path.join(os.environ["CLAUDE_PLUGIN_ROOT"], "agents"))
    candidatos.append(os.path.join(os.path.dirname(os.path.dirname(AQUI)), "agents"))  # rodando de dentro do plugin
    candidatos += sorted(glob.glob(os.path.expanduser("~/.claude/plugins/**/data-squad*/**/agents"), recursive=True))
    for c in candidatos:
        if os.path.isfile(os.path.join(c, "lider.md")):
            return c
    return None


def documentos():
    grupos = []

    def grupo(titulo, itens):
        itens = [i for i in itens if os.path.isfile(os.path.join(ROOT, i["caminho"])) or i["caminho"].startswith("@agentes/")]
        if itens:
            grupos.append({"titulo": titulo, "itens": itens})
    grupo("Projeto", [{"caminho": ".squad/project.md", "nome": "Perfil do projeto: objetivos, stack e gates"},
                      {"caminho": ".squad/context/regras.md", "nome": "Regras de negócio"},
                      {"caminho": ".squad/context/contexto.md", "nome": "Contexto e consumidores"},
                      {"caminho": ".squad/context/glossario.md", "nome": "Glossário"}])
    for r in runs()[:8]:
        pasta = os.path.join(ROOT, ".squad", "runs", r["id"])
        itens = []
        for f in sorted(os.listdir(pasta)):
            if f.endswith(".md"):
                nome = next((n for rx, n in NOMES_RUN if re.match(rx, f)), f)
                it = re.search(r"-iter(\d+)", f)
                itens.append({"caminho": f".squad/runs/{r['id']}/{f}", "nome": nome + (f" · iteração {it.group(1)}" if it else "")})
        grupo(f"Run {r['id']}", itens)
    ag = dir_agentes()
    if ag:
        grupo("O que cada agente faz", [{"caminho": f"@agentes/{f}", "nome": f[:-3]} for f in sorted(os.listdir(ag)) if f.endswith(".md")])
    grupo("Como o squad trabalha", [{"caminho": ".squad/protocol.md", "nome": "Protocolo"},
                                    {"caminho": ".squad/quality/checklist.md", "nome": "Checklist de produto"},
                                    {"caminho": ".squad/quality/checklist-processo.md", "nome": "Checklist de processo"},
                                    {"caminho": ".squad/quality/scorecard.md", "nome": "Scorecard de qualidade"}])
    docs = sorted(glob.glob(os.path.join(ROOT, "docs", "squad", "**", "*.md"), recursive=True))
    grupo("Documentação entregue (docs/squad)", [{"caminho": os.path.relpath(p, ROOT).replace(os.sep, "/"), "nome": os.path.relpath(p, os.path.join(ROOT, "docs", "squad"))} for p in docs])
    return grupos


def doc(caminho):
    if caminho.startswith("@agentes/"):
        base = dir_agentes()
        nome = os.path.basename(caminho)
        return mascarar(ler(os.path.join(base, nome))) if base and re.match(r"^[\w.-]+\.md$", nome) else None
    alvo = os.path.realpath(os.path.join(ROOT, caminho))
    permitido = [os.path.realpath(os.path.join(ROOT, d)) for d in (".squad", os.path.join("docs", "squad"))]
    if not any(alvo == d or alvo.startswith(d + os.sep) for d in permitido) or not alvo.endswith((".md", ".json")):
        return None
    if os.sep + "painel" + os.sep in alvo or os.path.basename(alvo).startswith("."):
        return None
    return mascarar(ler(alvo))


def agentes_info():
    base = dir_agentes()
    rt = {}
    try:
        rt = json.load(open(os.path.join(ROOT, ".squad", "roteamento.json"), encoding="utf-8")).get("padrao", {})
    except (OSError, ValueError):
        pass
    out = {}
    for nome, modelo in rt.items():
        desc = ""
        if base:
            m = re.search(r"^description:\s*(.+)$", ler(os.path.join(base, f"{nome}.md")), re.M)
            desc = m.group(1).strip() if m else ""
        out[nome] = {"modelo": modelo, "descricao": desc}
    return out


# ---------------------------------------------------------------- perguntas ----
def pasta_perguntas():
    return os.path.join(ROOT, ".squad", "painel", "perguntas")


def perguntas_abertas():
    """Perguntas que um hook vivo está esperando (ele renova o mtime a cada 0,5 s)."""
    out = []
    for p in sorted(glob.glob(os.path.join(glob.escape(pasta_perguntas()), "*.json"))):
        if p.endswith(".resposta.json"):
            continue
        try:
            if time.time() - os.path.getmtime(p) < 5 and not os.path.exists(p[:-5] + ".resposta.json"):
                with open(p, encoding="utf-8") as fh:
                    out.append(json.load(fh))
        except (OSError, ValueError):
            continue
    return out


def responder(pid, corpo):
    """Grava a resposta do humano; None se deu certo, ou o motivo da recusa."""
    aberta = next((q for q in perguntas_abertas() if q.get("id") == pid), None)
    if not aberta:
        return "essa pergunta já foi respondida ou voltou para o terminal"
    if corpo.get("terminal"):
        r = {"terminal": True}
    else:
        dadas = corpo.get("answers") if isinstance(corpo.get("answers"), dict) else {}
        r = {"answers": {q["question"]: str(dadas.get(q["question"]) or "").strip()[:MAX_MSG] for q in aberta["questions"]}}
        if not all(r["answers"].values()):
            return "falta responder alguma pergunta"
    p = os.path.join(pasta_perguntas(), aberta["id"] + ".resposta.json")
    with open(p + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(r, fh, ensure_ascii=False)
    os.replace(p + ".tmp", p)
    return None


# ---------------------------------------------------------------- mensagens ----
TOKEN = secrets.token_urlsafe(24)
MAX_MSG = 4000


def agora_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def anexar(rel, obj):
    p = os.path.join(ROOT, ".squad", "painel", rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")


def nova_mensagem(para, texto):
    """Grava a mensagem do chat; o hook squad_mensagens.py entrega ao agente."""
    para = para if para in AGENTES_VALIDOS else "lider"
    m = {"id": uuid.uuid4().hex[:12], "ts": agora_iso(), "para": para, "texto": texto}
    anexar("mensagens.jsonl", m)
    run = (runs() or [{}])[0].get("id")
    anexar("atividade.jsonl", {"ts": m["ts"], "run": run, "agente": "humano", "ev": "humano", "via": "painel",
                               "para": para, "msg_id": m["id"], "texto": texto})
    if DEMO["ativo"]:
        threading.Thread(target=entrega_demo, args=(m, run), daemon=True).start()
    else:
        threading.Thread(target=talvez_retomar, daemon=True).start()
    return m


# ------------------------------------------------- retomar o líder parado ----
RETOMADA = {"ativa": True, "rodando": False, "permissao": "auto", "modelo": None, "trava": threading.Lock()}
PROMPT_RETOMADA = ("[painel] O humano mandou uma mensagem pelo painel do squad; ela vem junto, no contexto. "
                   "Leia e siga o protocolo do squad a partir dela.")
ESPERA_RETOMADA_S = 5


def claude_bin():
    return shutil.which("claude")


def estado_lider():
    """(parado, sessao): parado quando o último evento do líder é 'aguardando' (o Stop da vez dele)."""
    p = os.path.join(ROOT, ".squad", "painel", "atividade.jsonl")
    ultimo, sessao = None, None
    try:
        with open(p, "rb") as fh:
            fh.seek(max(0, os.path.getsize(p) - 1_000_000))
            linhas = fh.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return False, None
    for linha in linhas:
        try:
            e = json.loads(linha)
        except ValueError:
            continue
        if e.get("agente") == "lider":
            ultimo = "pergunta" if e.get("pergunta") else e.get("ev")  # pergunta aberta: a sessão está viva
            sessao = e.get("sessao") or sessao
    return ultimo == "aguardando", sessao


def pendentes():
    pasta = os.path.join(ROOT, ".squad", "painel")
    return [m for m in jsonl(os.path.join(pasta, "mensagens.jsonl"))
            if m.get("id") and not os.path.exists(os.path.join(pasta, "entregues", m["id"]))]


def talvez_retomar():
    """Se a mensagem não foi entregue em alguns segundos e o líder está parado, retoma a sessão dele.
    A mensagem chega pelo hook squad_mensagens.py (UserPromptSubmit), então nunca é entregue duas vezes."""
    time.sleep(ESPERA_RETOMADA_S)
    if not RETOMADA["ativa"] or not RETOMADA["trava"].acquire(blocking=False):
        return
    try:
        while RETOMADA["ativa"] and pendentes():
            antes = {m["id"] for m in pendentes()}
            parado, sessao = estado_lider()
            exe = claude_bin()
            if not (parado and sessao and exe):
                return
            RETOMADA["rodando"] = True
            cmd = [exe, "-p", PROMPT_RETOMADA, "--resume", sessao, "--permission-mode", RETOMADA["permissao"],
                   "--output-format", "json"] + (["--model", RETOMADA["modelo"]] if RETOMADA["modelo"] else [])
            with open(os.path.join(ROOT, ".squad", "painel", "retomadas.log"), "a", encoding="utf-8") as log:
                log.write(f"\n=== {agora_iso()} retomando a sessão {sessao}\n")
                log.flush()
                subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
                log.write(f"=== {agora_iso()} fim da retomada\n")
            if antes <= {m["id"] for m in pendentes()}:  # falhou sem entregar nada: não insiste em laço
                return
    finally:
        RETOMADA["rodando"] = False
        RETOMADA["trava"].release()


def entrega_demo(m, run):
    """No demo não há Claude: simula a entrega e uma resposta curta do líder."""
    time.sleep(2)
    os.makedirs(os.path.join(ROOT, ".squad", "painel", "entregues"), exist_ok=True)
    open(os.path.join(ROOT, ".squad", "painel", "entregues", m["id"]), "w").close()
    anexar("atividade.jsonl", {"ts": agora_iso(), "run": run, "agente": m["para"], "ev": "entregue", "msg_id": m["id"],
                               "texto": "recebeu a mensagem do painel"})
    time.sleep(1.5)
    anexar("atividade.jsonl", {"ts": agora_iso(), "run": run, "agente": m["para"], "ev": "fala",
                               "texto": f"(demo) Recebi pelo painel: \u201c{m['texto'][:140]}\u201d. Num run de verdade, eu leria e seguiria a partir daqui."})


AGENTES_VALIDOS = {"lider", "regras-negocio", "perfilador-dados", "explorador-impacto", "eng-dados", "eng-infra",
                   "eng-orquestracao", "seguranca", "testador-adversarial", "revisor", "documentador"}


# ------------------------------------------------------------------ servidor ----
class Painel(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def enviar(self, corpo, tipo="application/json; charset=utf-8", codigo=200):
        dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/favicon.ico":
                return self.enviar(b"", "image/x-icon", 204)
            if u.path in ("/", "/index.html"):
                return self.enviar(ler(os.path.join(AQUI, "squad_painel.html")).replace("__SQUAD_TOKEN__", TOKEN),
                                   "text/html; charset=utf-8")
            if u.path.startswith("/api/") and "checar" not in q:
                VISTO["pagina"] = time.time()
                if q.get("visivel") == "1":
                    VISTO["visivel"] = time.time()
            if u.path == "/api/geral":
                return self.enviar(json.dumps({"projeto": projeto(), "runs": runs(), "agentes": agentes_info(),
                                               "raiz": os.path.basename(ROOT), "raiz_abs": ROOT, "demo": DEMO["ativo"],
                                               "pagina_aberta": time.time() - VISTO["pagina"] < 90,
                                               "visivel_ha": round(time.time() - VISTO["visivel"], 1),
                                               "retomada": {"ativa": RETOMADA["ativa"], "rodando": RETOMADA["rodando"],
                                                            "disponivel": bool(claude_bin())}}, ensure_ascii=False))
            if u.path == "/api/run":
                return self.enviar(json.dumps(estado_run(q.get("id", "")), ensure_ascii=False))
            if u.path == "/api/eventos":
                r = eventos(q.get("run", ""), int(q.get("pos", "0") or 0))
                return self.enviar(json.dumps(dict(r, abertas=perguntas_abertas()), ensure_ascii=False))
            if u.path == "/api/entrega":
                e = squad_entrega.entrega(ROOT, q.get("run", ""))
                if e:
                    e["final"] = mascarar(e["final"])
                return self.enviar(json.dumps(e, ensure_ascii=False), codigo=200 if e else 404)
            if u.path == "/api/diff":
                t = squad_entrega.diff(ROOT, q.get("run", ""), q.get("arquivo", ""))
                return self.enviar(json.dumps({"diff": mascarar(t)} if t is not None else {"erro": "arquivo fora desta entrega"},
                                              ensure_ascii=False), codigo=200 if t is not None else 404)
            if u.path == "/api/docs":
                return self.enviar(json.dumps(documentos(), ensure_ascii=False))
            if u.path == "/api/doc":
                texto = doc(q.get("caminho", ""))
                if texto is None:
                    return self.enviar(json.dumps({"erro": "arquivo fora das pastas do squad"}), codigo=404)
                return self.enviar(json.dumps({"caminho": q.get("caminho"), "texto": texto}, ensure_ascii=False))
        except BrokenPipeError:
            return
        self.enviar(json.dumps({"erro": "não encontrado"}), codigo=404)


    def do_POST(self):
        u = urlparse(self.path)
        host = (self.headers.get("Host") or "").split(":")[0]
        if host not in ("127.0.0.1", "localhost") or self.headers.get("X-Squad-Token") != TOKEN:
            return self.enviar(json.dumps({"erro": "não autorizado"}), codigo=403)
        if u.path not in ("/api/mensagem", "/api/retomada", "/api/resposta", "/api/pr"):
            return self.enviar(json.dumps({"erro": "não encontrado"}), codigo=404)
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 64_000)
            corpo = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            corpo = corpo if isinstance(corpo, dict) else {}
            texto = str(corpo.get("texto") or "").strip()[:MAX_MSG]
        except (ValueError, UnicodeDecodeError):
            return self.enviar(json.dumps({"erro": "corpo inválido"}), codigo=400)
        if u.path == "/api/resposta":
            erro = responder(str(corpo.get("id") or ""), corpo)
            return self.enviar(json.dumps({"erro": erro} if erro else {"ok": True}, ensure_ascii=False), codigo=409 if erro else 200)
        if u.path == "/api/pr":
            if DEMO["ativo"]:
                return self.enviar(json.dumps({"ok": False, "msg": "No demo o PR não é criado."}))
            with TRAVA_PR:  # dois cliques não criam dois PRs
                try:
                    r = squad_entrega.criar_pr(ROOT, str(corpo.get("run") or ""), mascarar)
                except (OSError, subprocess.SubprocessError) as e:
                    r = {"ok": False, "msg": f"não consegui criar o PR: {type(e).__name__}"}
            return self.enviar(json.dumps(r, ensure_ascii=False))
        if u.path == "/api/retomada":
            RETOMADA["ativa"] = bool(corpo.get("ativa"))
            if RETOMADA["ativa"]:
                threading.Thread(target=talvez_retomar, daemon=True).start()
            return self.enviar(json.dumps({"ativa": RETOMADA["ativa"]}))
        if not texto:
            return self.enviar(json.dumps({"erro": "mensagem vazia"}), codigo=400)
        return self.enviar(json.dumps(nova_mensagem(str(corpo.get("para") or "lider"), texto), ensure_ascii=False))


DEMO = {"ativo": False}
TRAVA_PR = threading.Lock()


# ------------------------------------------------------- abrir sozinho ----
VISTO = {"pagina": 0.0, "visivel": 0.0, "inicio": time.time()}  # último pedido vindo de uma página aberta
PORTA_PADRAO = 8765
PARAR_APOS_S = 1800  # aberto sozinho e sem nenhuma página por 30 min: encerra


def arquivo_porta():
    return os.path.join(ROOT, ".squad", "painel", "porta")


def mesma_pasta(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def painel_no_ar():
    """(url, tem_pagina_aberta) do painel deste projeto, ou None."""
    try:
        with open(arquivo_porta(), encoding="utf-8") as fh:
            url = f"http://127.0.0.1:{int(fh.read())}"
        direto = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with direto.open(url + "/api/geral?checar=1", timeout=1) as r:
            g = json.load(r)
        return (url, bool(g.get("pagina_aberta"))) if mesma_pasta(g["raiz_abs"], ROOT) else None
    except (OSError, ValueError, KeyError):
        return None


def porta_livre(porta=PORTA_PADRAO):
    for p in range(porta, porta + 50):
        with socket.socket() as s:
            s.settimeout(0.3)
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    sys.exit("não achei porta livre para o painel")


def abrir_navegador(url):
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
                                                 or "microsoft" in os.uname().release.lower()):
        return  # sem tela, o webbrowser poderia abrir um navegador de texto
    try:
        webbrowser.open(url)
    except Exception:
        pass


def garantir():
    """Sobe o painel solto, se este projeto ainda não tem um, e abre a página se ela não está aberta."""
    achado = painel_no_ar()
    if not achado:
        os.makedirs(os.path.dirname(arquivo_porta()), exist_ok=True)
        cmd = [sys.executable, "-B", os.path.abspath(__file__), "--raiz", ROOT, "--automatico"]
        solto = {"start_new_session": True}
        if os.name == "nt":
            solto = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
        with open(os.path.join(ROOT, ".squad", "painel", "painel.log"), "w", encoding="utf-8") as log:
            subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **solto)
        for _ in range(30):
            time.sleep(0.1)
            achado = painel_no_ar()
            if achado:
                break
    if not achado:
        return None
    if not achado[1]:
        abrir_navegador(achado[0])
    return achado[0]


def encerrar_sem_uso(srv):
    while time.time() - max(VISTO["pagina"], VISTO["inicio"]) < PARAR_APOS_S:
        time.sleep(30)
    srv.shutdown()


def main():
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--porta", type=int, help="padrão: 8765, ou a próxima livre")
    ap.add_argument("--raiz", help="raiz do projeto (padrão: a pasta que contém .squad/)")
    ap.add_argument("--demo", action="store_true", help="simula um run do desafio do repasse num diretório temporário")
    ap.add_argument("--velocidade", type=float, default=1.0, help="no --demo: 2 = duas vezes mais rápido")
    ap.add_argument("--sem-navegador", action="store_true")
    ap.add_argument("--garantir", action="store_true", help="abre o painel em segundo plano, se ainda não estiver aberto")
    ap.add_argument("--automatico", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--sem-retomar", action="store_true",
                    help="não retomar sozinho a sessão do líder parado quando chega mensagem pelo chat")
    ap.add_argument("--permissao", default="auto",
                    help="modo de permissão da retomada (claude -p --permission-mode); padrão: auto")
    ap.add_argument("--modelo", help="modelo da retomada (padrão: o do Claude Code)")
    a = ap.parse_args()
    # aberto sozinho = o terminal do Claude Code está aberto: retomar criaria uma segunda conversa
    RETOMADA.update(ativa=not (a.sem_retomar or a.automatico), permissao=a.permissao, modelo=a.modelo)
    if a.demo:
        import squad_painel_demo
        ROOT = squad_painel_demo.preparar()
        DEMO["ativo"] = True
        threading.Thread(target=squad_painel_demo.rodar, args=(ROOT, a.velocidade), daemon=True).start()
    elif a.raiz:
        ROOT = os.path.abspath(a.raiz)
    if not os.path.isdir(os.path.join(ROOT, ".squad")):
        sys.exit(f"não achei .squad/ em {ROOT}. Rode na raiz do projeto, use --raiz, ou experimente --demo.")
    if a.garantir:
        url = garantir()
        print(url or "o painel não subiu; veja .squad/painel/painel.log")
        return
    if not (a.demo or a.automatico or a.porta) and painel_no_ar():
        url = painel_no_ar()[0]
        print(f"O painel deste projeto já está aberto em {url}")
        if not a.sem_navegador:
            abrir_navegador(url)
        return
    porta = a.porta or porta_livre()
    srv = ThreadingHTTPServer(("127.0.0.1", porta), Painel)
    url = f"http://127.0.0.1:{porta}"
    if not a.demo:
        os.makedirs(os.path.dirname(arquivo_porta()), exist_ok=True)
        with open(arquivo_porta(), "w", encoding="utf-8") as fh:
            fh.write(str(porta))
    if a.automatico:
        threading.Thread(target=encerrar_sem_uso, args=(srv,), daemon=True).start()
    print(f"Painel do squad em {url}  (projeto: {ROOT})" + ("  [DEMO]" if a.demo else ""))
    print("Ctrl+C para sair.")
    if not (a.sem_navegador or a.automatico):
        threading.Timer(0.8, lambda: abrir_navegador(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
