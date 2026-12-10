"""Funções compartilhadas pelos hooks do squad (só biblioteca padrão)."""
import json
import os
from datetime import datetime, timezone

SQUAD_AGENTS = {
    "lider", "regras-negocio", "perfilador-dados", "explorador-impacto", "eng-infra", "eng-dados",
    "eng-orquestracao", "testador-adversarial", "seguranca", "finops", "revisor", "documentador", "qualidade",
}


def project_dir(payload):
    return os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()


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
    if entry.get("type") == "assistant" and isinstance(msg, dict):
        return msg
    if isinstance(msg, dict) and msg.get("role") == "assistant":
        return msg
    return None


def _text_of(msg):
    content = msg.get("content")
    if isinstance(content, str):
        return content
    parts = []
    for block in content or []:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
    return "\n".join(parts)


def last_assistant_text(payload):
    """Texto da última resposta do agente (campo direto ou transcript)."""
    direct = payload.get("last_assistant_message")
    if isinstance(direct, str) and direct.strip():
        return direct
    if isinstance(direct, dict):
        text = _text_of(direct)
        if text.strip():
            return text
    path = payload.get("agent_transcript_path") or payload.get("transcript_path")
    last = ""
    for entry in _iter_transcript(path):
        msg = _assistant_message(entry)
        if msg:
            text = _text_of(msg)
            if text.strip():
                last = text
    return last


def transcript_usage(path):
    """Soma o uso de tokens de um transcript, deduplicando por id de mensagem."""
    per_msg = {}
    models = {}
    for idx, entry in enumerate(_iter_transcript(path) or []):
        msg = _assistant_message(entry)
        if not msg:
            continue
        usage = msg.get("usage") or {}
        if not usage:
            continue
        key = msg.get("id") or f"_{idx}"
        prev = per_msg.get(key)
        if prev is None or (usage.get("output_tokens") or 0) >= (prev.get("output_tokens") or 0):
            per_msg[key] = usage
        if msg.get("model"):
            models[key] = msg["model"]
    total = {"tokens_in": 0, "tokens_out": 0, "cache_read": 0, "cache_write": 0}
    for usage in per_msg.values():
        total["tokens_in"] += int(usage.get("input_tokens") or 0)
        total["tokens_out"] += int(usage.get("output_tokens") or 0)
        total["cache_read"] += int(usage.get("cache_read_input_tokens") or 0)
        total["cache_write"] += int(usage.get("cache_creation_input_tokens") or 0)
    counts = {}
    for model in models.values():
        counts[model] = counts.get(model, 0) + 1
    total["modelo"] = max(counts, key=counts.get) if counts else None
    total["mensagens"] = len(per_msg)
    return total
