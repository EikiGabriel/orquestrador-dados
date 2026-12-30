"""Funções compartilhadas pelos hooks do Data Squad (só biblioteca padrão)."""
import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import squad_segredos  # noqa: E402

SQUAD_AGENTS = {
    "lider", "regras-negocio", "perfilador-dados", "explorador-impacto", "eng-infra", "eng-dados",
    "eng-orquestracao", "testador-adversarial", "seguranca", "revisor", "documentador",
}
CPF_RE = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
REPORT_RE = re.compile(r"\.squad/runs/[\w.-]+/[\w.-]+\.md")


def project_dir(payload):
    return os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()


def squad_ativo(root):
    """Hooks de plugin rodam em todo projeto: só agem onde o squad foi instalado."""
    return os.path.isfile(os.path.join(root, ".squad", "protocol.md"))


def agent_name(payload):
    """'data-squad:eng-dados' (plugin) e 'eng-dados' (projeto) viram 'eng-dados'; sem agente = 'main'."""
    name = payload.get("agent_type") or "main"
    return name.split(":")[-1]


def mask_pii(text):
    if not isinstance(text, str):
        return text
    text = CPF_RE.sub(lambda m: m.group(0)[:3] + ".***.***-" + m.group(0)[-2:], text)
    return EMAIL_RE.sub("***@***", text)


def mask_all(text, root=None, hashes=None):
    """Segredos (valores da configuração do projeto, tokens, chave=valor) e dados pessoais."""
    try:
        text = squad_segredos.mascarar(text, root=root, hashes=hashes)
    except Exception:
        pass
    return mask_pii(text)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def append_event(root, event):
    """Grava um evento em .squad/quality/events.jsonl. Nunca levanta exceção."""
    try:
        qdir = os.path.join(root, ".squad", "quality")
        os.makedirs(qdir, exist_ok=True)
        event.setdefault("ts", now_iso())
        with open(os.path.join(qdir, "events.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _iter_transcript(path):
    if not path or not os.path.exists(path):
        return
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def _assistant_message(entry):
    if not isinstance(entry, dict):
        return None
    msg = entry.get("message")
    if isinstance(msg, dict) and (entry.get("type") == "assistant" or msg.get("role") == "assistant"):
        return msg
    return None


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def _texts_of(msg):
    """Texto e entregas por ferramenta (ex.: SubagentHandback) de uma mensagem do agente."""
    content = msg.get("content")
    if isinstance(content, str):
        return [content]
    out = []
    for block in content or []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text":
            out.append(block.get("text", ""))
        elif block.get("type") == "tool_use" and "handback" in str(block.get("name", "")).lower():
            out.extend(_strings(block.get("input")))
    return out


def final_report_text(payload):
    """O que o agente entregou: texto final + argumentos de SubagentHandback (subagente em segundo plano)."""
    parts = []
    direct = payload.get("last_assistant_message")
    if isinstance(direct, str):
        parts.append(direct)
    elif isinstance(direct, dict):
        parts.extend(_texts_of(direct))
    path = payload.get("agent_transcript_path") or payload.get("transcript_path")
    last = []
    for entry in _iter_transcript(path):
        msg = _assistant_message(entry)
        if msg:
            texts = [t for t in _texts_of(msg) if t.strip()]
            if texts:
                last = texts
    return "\n".join(parts + last)


def transcript_usage(path, desde="", ate=""):
    """Soma o uso de tokens de um transcript, deduplicando por id de mensagem. `desde` e `ate` (UTC) recortam um período."""
    per_msg, models = {}, {}
    for idx, entry in enumerate(_iter_transcript(path) or []):
        msg = _assistant_message(entry)
        if not msg or not msg.get("usage"):
            continue
        ts = str(entry.get("timestamp") or "")[:19]
        if (desde and ts < desde[:19]) or (ate and ts > ate[:19]):
            continue
        usage = msg["usage"]
        key = msg.get("id") or f"_{idx}"
        prev = per_msg.get(key)
        if prev is None or (usage.get("output_tokens") or 0) >= (prev.get("output_tokens") or 0):
            per_msg[key] = usage
        if msg.get("model"):
            models[key] = msg["model"]
    total = {"tokens_in": 0, "tokens_out": 0, "cache_read": 0, "cache_write": 0, "cache_write_1h": 0}
    for usage in per_msg.values():
        total["tokens_in"] += int(usage.get("input_tokens") or 0)
        total["tokens_out"] += int(usage.get("output_tokens") or 0)
        total["cache_read"] += int(usage.get("cache_read_input_tokens") or 0)
        cw = int(usage.get("cache_creation_input_tokens") or 0)
        cw1h = int((usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0)
        total["cache_write"] += cw - cw1h
        total["cache_write_1h"] += cw1h
    counts = {}
    for model in models.values():
        counts[model] = counts.get(model, 0) + 1
    total["modelo"] = max(counts, key=counts.get) if counts else None
    total["mensagens"] = len(per_msg)
    return total
