#!/usr/bin/env python3
"""Hook de atividade do Data Squad: alimenta o painel ao vivo (squad_painel.py).

Eventos que ele trata:
- PreToolUse (todas as ferramentas): o que cada agente está fazendo agora (lendo, escrevendo,
  rodando, delegando). Junto, a última fala do agente, tirada do transcript (o texto que ele
  escreve entre uma ferramenta e outra, ou o raciocínio quando o transcript traz).
- SubagentStart / SubagentStop: quando cada agente entra e sai, com a última mensagem dele.
- UserPromptSubmit: o que o humano escreveu. Num comando do squad, também abre o painel.
- Stop: o líder terminou a vez dele e está esperando.
- AskUserQuestion: a pergunta (antes) e a resposta do humano (depois).
- PostToolUse e PostToolUseFailure (Bash): links de execução impressos pelos comandos (ex.: a URL do run no Airflow
  ou no Databricks), só dos hosts listados em "## Links do ambiente" no .squad/project.md.

Grava em .squad/painel/atividade.jsonl (fica fora do git), com segredos e CPF/e-mail mascarados.
Nunca bloqueia nada: sai sempre com 0 e é inerte em projeto sem .squad/.
"""
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from urllib.parse import urlparse

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from squad_common import agent_name, mask_all, now_iso, project_dir, squad_ativo, squad_segredos  # noqa: E402

MAX_TEXTO = 600
MAX_PROMPT = 1500
TAIL_BYTES = 256 * 1024


def rel(root, caminho):
    if not caminho:
        return ""
    try:
        r = os.path.relpath(caminho, root)
        return caminho if r.startswith("..") else r.replace(os.sep, "/")
    except ValueError:
        return caminho


def run_atual(root):
    """Run em andamento mais recente (pelo estado.json)."""
    melhor, mtime = None, -1
    for p in glob.glob(os.path.join(root, ".squad", "runs", "*", "estado.json")):
        try:
            m = os.path.getmtime(p)
            if m > mtime and json.load(open(p, encoding="utf-8")).get("status") != "concluido":
                melhor, mtime = os.path.basename(os.path.dirname(p)), m
        except (OSError, ValueError):
            continue
    return melhor


def descrever(root, tool, ti):
    """(categoria, alvo, texto) legíveis para o painel."""
    ti = ti if isinstance(ti, dict) else {}
    caminho = rel(root, ti.get("file_path") or ti.get("notebook_path") or ti.get("path") or "")
    if tool == "Read":
        return "ler", caminho, f"lendo {caminho}"
    if tool == "Write":
        return "escrever", caminho, f"escrevendo {caminho}"
    if tool in ("Edit", "MultiEdit", "NotebookEdit"):
        return "escrever", caminho, f"editando {caminho}"
    if tool == "Grep":
        return "ler", caminho, f"procurando '{ti.get('pattern', '')}'" + (f" em {caminho}" if caminho else "")
    if tool == "Glob":
        return "ler", caminho, f"listando {ti.get('pattern', '')}"
    if tool == "Bash":
        cmd = (ti.get("command") or "").strip()
        desc = (ti.get("description") or "").strip()
        if ".squad/bin/squad.py" in cmd:
            sub = cmd.split(".squad/bin/squad.py", 1)[1].split()
            return "script", "squad.py", "script: squad.py " + " ".join(sub[:1]) + (f" ({desc})" if desc else "")
        return "executar", cmd[:200], desc or cmd[:200]
    if tool in ("Agent", "Task"):
        return "delegar", ti.get("subagent_type") or "", ti.get("description") or "delegando"
    if tool == "Skill":
        return "outro", ti.get("skill") or "", f"carregando a skill {ti.get('skill', '')}"
    if tool in ("WebSearch", "WebFetch"):
        return "pesquisar", ti.get("url") or ti.get("query") or "", f"pesquisando {ti.get('query') or ti.get('url') or ''}"
    if tool.startswith("Task") or tool == "TodoWrite":
        return "outro", "", "atualizando a lista de tarefas"
    return "outro", "", tool


def transcript_do_agente(payload):
    """Transcript do agente que chamou o hook (o da sessão principal ou o do subagente)."""
    agent_id = payload.get("agent_id")
    if payload.get("agent_transcript_path"):
        return payload["agent_transcript_path"]
    tp = payload.get("transcript_path") or ""
    if not agent_id:
        return tp
    base = os.path.dirname(tp)
    sessao = payload.get("session_id") or os.path.splitext(os.path.basename(tp))[0]
    for padrao in (os.path.join(base, sessao, "subagents", f"agent-{agent_id}.jsonl"),
                   os.path.join(base, "**", f"agent-{agent_id}*.jsonl")):
        achados = glob.glob(padrao, recursive=True)
        if achados:
            return achados[0]
    return None  # sem o transcript do subagente: melhor não mostrar fala do que mostrar a do líder


def ultima_fala(caminho):
    """(tipo, texto) do último texto ou raciocínio do agente no transcript."""
    if not caminho or not os.path.exists(caminho):
        return None
    try:
        with open(caminho, "rb") as fh:
            fh.seek(max(0, os.path.getsize(caminho) - TAIL_BYTES))
            linhas = fh.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None
    for linha in reversed(linhas):
        try:
            entrada = json.loads(linha)
        except ValueError:
            continue
        msg = entrada.get("message") if isinstance(entrada, dict) else None
        if not isinstance(msg, dict) or (entrada.get("type") != "assistant" and msg.get("role") != "assistant"):
            continue
        blocos = msg.get("content") if isinstance(msg.get("content"), list) else []
        for b in reversed(blocos):
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text" and (b.get("text") or "").strip():
                return "fala", b["text"].strip()
            if b.get("type") == "thinking" and (b.get("thinking") or "").strip():
                return "raciocinio", b["thinking"].strip()
    return None


def ja_vista(root, chave, texto):
    """Evita repetir a mesma fala a cada ferramenta (um arquivo pequeno por agente)."""
    h = hashlib.sha1(texto.encode("utf-8", "replace")).hexdigest()
    p = os.path.join(root, ".squad", "painel", f".fala-{hashlib.sha1(chave.encode()).hexdigest()[:12]}")
    try:
        if open(p, encoding="utf-8").read() == h:
            return True
    except OSError:
        pass
    try:
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(h)
    except OSError:
        pass
    return False


URL_RE = re.compile(r"https?://[^\s'\"<>()\[\]]+")


def hosts_do_ambiente(root):
    """Hosts dos links da seção '## Links do ambiente' do project.md."""
    try:
        texto = open(os.path.join(root, ".squad", "project.md"), encoding="utf-8").read()
    except OSError:
        return set()
    m = re.search(r"^##\s*Links do ambiente.*?$(.*?)(?=^##\s|\Z)", texto, re.M | re.S)
    if not m:
        return set()
    corpo = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S)
    return {urlparse(u).hostname for u in URL_RE.findall(corpo) if urlparse(u).hostname}


def links_de_execucao(root, resposta):
    hosts = hosts_do_ambiente(root)
    if not hosts:
        return []
    if isinstance(resposta, dict):
        resposta = " ".join(str(resposta.get(k) or "") for k in ("stdout", "stderr", "output", "error"))
    vistos = []
    for u in URL_RE.findall(str(resposta or "")[:200_000]):
        u = u.rstrip(".,;:")
        if urlparse(u).hostname in hosts and u not in vistos:
            vistos.append(u)
    return vistos[-3:]


COMANDOS_COM_PAINEL = re.compile(r"^\s*/(?:data-squad:)?(?:squad|squad-retomar|regras|painel)(?:\s|$)")


def abrir_painel(root, prompt):
    """Abre o painel quando a pessoa manda um comando do squad. Fora do computador dela, não faz sentido."""
    if not COMANDOS_COM_PAINEL.match(str(prompt or "")) or re.search(r"--demo\b", str(prompt)):
        return
    if os.environ.get("SQUAD_PAINEL", "").lower() in ("nao", "não", "0", "no") or os.environ.get("CI") \
            or os.environ.get("CLAUDE_CODE_REMOTE") == "true" or os.environ.get("CLAUDE_CODE_ENTRYPOINT", "").startswith("sdk"):
        return
    try:
        with open(os.path.join(root, ".squad", "project.md"), encoding="utf-8") as fh:
            if re.search(r"^\s*-\s*painel_automatico:\s*n[aã]o\b", fh.read(), re.M | re.I):
                return
    except OSError:
        pass
    r = subprocess.run([sys.executable, "-B", os.path.join(root, ".squad", "bin", "squad_painel.py"), "--garantir"],
                       cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=6)
    url = r.stdout.strip()
    if url.startswith("http"):
        print(json.dumps({"systemMessage": f"Painel ao vivo do squad: {url}"}, ensure_ascii=False))


def gravar(root, eventos):
    pasta = os.path.join(root, ".squad", "painel")
    os.makedirs(pasta, exist_ok=True)
    with open(os.path.join(pasta, "atividade.jsonl"), "a", encoding="utf-8") as fh:
        for e in eventos:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")

DO_HARNESS = re.compile(r"\s*(<(agent-message|task-notification|system-reminder)\b|\[SYSTEM NOTIFICATION)")


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return
    root = project_dir(payload)
    if not squad_ativo(root):
        return
    hashes = squad_segredos.segredos_conhecidos(root, max_idade=60)

    def m(texto, limite=MAX_TEXTO):
        texto = mask_all(str(texto or ""), root, hashes)
        return texto if len(texto) <= limite else texto[:limite] + "…"

    evento = payload.get("hook_event_name", "")
    agente = agent_name(payload)
    agente = "lider" if agente == "main" else agente
    base = {"ts": now_iso(), "run": run_atual(root), "agente": agente, "agent_id": payload.get("agent_id")}
    if agente == "lider" and payload.get("session_id"):
        base["sessao"] = payload["session_id"]  # o painel usa para retomar o líder parado
    eventos = []

    if evento == "PreToolUse":
        fala = ultima_fala(transcript_do_agente(payload))
        if fala and not ja_vista(root, payload.get("agent_id") or "lider", fala[1]):
            eventos.append(dict(base, ev=fala[0], texto=m(fala[1])))
        tool = payload.get("tool_name") or ""
        ti = payload.get("tool_input") or {}
        cat, alvo, texto = descrever(root, tool, ti)
        e = dict(base, ev="ferramenta", tool=tool, categoria=cat, alvo=m(alvo, 200), texto=m(texto, 300))
        if tool == "AskUserQuestion":
            qs = [str(q.get("question") or "") for q in ti.get("questions") or [] if isinstance(q, dict)]
            e = dict(base, ev="aguardando", pergunta=True, texto=m(" ".join(qs)))
        if cat == "delegar":
            e.update(ev="delegacao", para=(ti.get("subagent_type") or "").split(":")[-1],
                     prompt=m(ti.get("prompt"), MAX_PROMPT), modelo=ti.get("model"))
        eventos.append(e)
    elif evento == "PostToolUse" and payload.get("tool_name") == "AskUserQuestion":
        r = payload.get("tool_response")
        respostas = (r.get("answers") if isinstance(r, dict) else None) or {}
        if respostas:
            eventos.append(dict(base, agente="humano", ev="humano", texto=m(" · ".join(f"{q} → {v}" for q, v in respostas.items()), MAX_PROMPT)))
    elif evento in ("PostToolUse", "PostToolUseFailure"):
        falhou = evento == "PostToolUseFailure"
        for u in links_de_execucao(root, payload.get("error") if falhou else payload.get("tool_response")):
            eventos.append(dict(base, ev="link", url=m(u, 500), falhou=falhou,
                                texto=("execução que falhou: " if falhou else "link de execução: ") + str(urlparse(u).hostname)))
    elif evento == "SubagentStart":
        eventos.append(dict(base, ev="inicio_agente"))
    elif evento == "SubagentStop":
        eventos.append(dict(base, ev="fim_agente", texto=m(payload.get("last_assistant_message"), MAX_TEXTO)))
    elif evento == "UserPromptSubmit" and str(payload.get("prompt") or "").startswith("[painel]"):
        eventos.append(dict(base, ev="retomada", texto="retomado pelo painel para ler a sua mensagem"))
    elif evento == "UserPromptSubmit" and DO_HARNESS.match(str(payload.get("prompt") or "")):
        pass  # relatório de subagente ou aviso de tarefa: o Claude Code entrega como prompt, mas não foi o humano
    elif evento == "UserPromptSubmit":
        eventos.append(dict(base, agente="humano", ev="humano", texto=m(payload.get("prompt"), MAX_PROMPT)))
    elif evento == "Stop":
        fala = ultima_fala(payload.get("transcript_path"))
        eventos.append(dict(base, ev="aguardando", texto=m(fala[1]) if fala else ""))
    if eventos:
        gravar(root, eventos)
    if evento == "UserPromptSubmit":
        abrir_painel(root, payload.get("prompt"))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass  # o painel nunca pode atrapalhar o trabalho
    sys.exit(0)
