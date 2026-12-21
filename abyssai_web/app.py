import hmac
import os
import secrets
import sys
import threading
import time
from functools import wraps
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory

ROOT = Path(__file__).resolve().parent
# Support both layouts:
#   1. ~/abyssai_web next to ~/AbyssAI  (separate sibling directories)
#   2. repo_root/abyssai_web inside the cloned AbyssAI repo (src/ is a sibling)
_SIBLING_ABYSS = ROOT.parent / "AbyssAI"
_DEFAULT_ABYSS_ROOT = _SIBLING_ABYSS if (_SIBLING_ABYSS / "src").is_dir() else ROOT.parent
ABYSS_ROOT = Path(os.getenv("ABYSSAI_ROOT", str(_DEFAULT_ABYSS_ROOT))).resolve()
if str(ABYSS_ROOT) not in sys.path:
    sys.path.insert(0, str(ABYSS_ROOT))

from src.api_client import (  # noqa: E402
    GuideLockedError,
    OllamaError,
    check_ollama_health,
    model_guard_reason,
    query_ollama,
)
from src.chat_store import (  # noqa: E402
    CHAT_RETENTION_DAYS,
    append_message,
    create_chat,
    delete_chat,
    export_filename,
    export_markdown,
    export_pdf,
    get_chat,
    history_for,
    list_chats,
    mark_analysis_complete,
    purge_expired,
)
from src.config import (  # noqa: E402
    ACTIVE_MODEL_VERSION,
    MODEL_METADATA,
    OLLAMA_MODEL,
    OLLAMA_MODEL_V1,
    OLLAMA_MODEL_V2,
    OLLAMA_MODEL_V3,
    OLLAMA_MODEL_V4,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
    OLLAMA_TIMEOUT,
    PDF_ROOT,
    RESEARCH_SLOTS,
)
from src.index import index_path_for, load_prebuilt_index, process_pdfs, search  # noqa: E402
from src.pdf_utils import process_info_sources  # noqa: E402
from src.prompt import AGENTS, ANALYSIS_MARKER, FULL_ANALYSIS_INSTRUCTION  # noqa: E402
from src.safety import (  # noqa: E402
    analysis_has_crisis_markers,
    crisis_reply,
    screen_query,
)
from src.system_health import storage_status  # noqa: E402

app = Flask(
    __name__,
    template_folder=str(ROOT / "templates"),
    static_folder=str(ROOT / "static"),
)
# No artificial request-body cap: long confessions must reach the model.
app.config["MAX_CONTENT_LENGTH"] = None

INDEX_FILE = index_path_for(PDF_ROOT)

_lock = threading.Lock()
_model_gate = threading.BoundedSemaphore(1)
_index_gate = threading.BoundedSemaphore(1)
research_slots = {i: None for i in range(RESEARCH_SLOTS)}
chat_history: list[dict] = []

TOKEN_FILE = Path(os.getenv(
    "ABYSSAI_TOKEN_FILE",
    str(Path.home() / ".config" / "abyssai" / "web_token"),
))


def _load_token() -> str:
    """Use ABYSSAI_API_TOKEN, or a persistent 0600 token file, or a temp token."""
    env_token = os.getenv("ABYSSAI_API_TOKEN", "").strip()
    if env_token:
        return env_token
    try:
        if TOKEN_FILE.exists():
            token = TOKEN_FILE.read_text(encoding="utf-8").strip()
            if len(token) >= 16:
                return token
        token = secrets.token_urlsafe(32)
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.write_text(token + "\n", encoding="utf-8")
        os.chmod(TOKEN_FILE, 0o600)
        return token
    except OSError as exc:
        token = secrets.token_urlsafe(32)
        print(f"WARNING: cannot use token file {TOKEN_FILE}: {exc}")
        print(f"WARNING: using an in-memory token for this run: {token}")
        return token


API_TOKEN = _load_token()

# The entrance asks for a promo code rather than exposing the API token to the
# person at the door. A correct code is exchanged once for the session token;
# every data route still requires that token header. Override with
# ABYSSAI_PROMO_CODE (case-insensitive, spaces trimmed).
DEFAULT_PROMO_CODE = "WHISPERS13"
PROMO_CODE = (os.getenv("ABYSSAI_PROMO_CODE", "").strip() or DEFAULT_PROMO_CODE).upper()

_UNLOCK_WINDOW_SECONDS = 600.0
_UNLOCK_MAX_FAILURES = 8
_unlock_failures: dict[str, list[float]] = {}


def _client_key() -> str:
    return request.remote_addr or "local"


def _unlock_blocked(key: str, now: float) -> tuple[bool, list[float]]:
    attempts = [t for t in _unlock_failures.get(key, []) if now - t < _UNLOCK_WINDOW_SECONDS]
    if attempts:
        _unlock_failures[key] = attempts
    else:
        _unlock_failures.pop(key, None)
    return len(attempts) >= _UNLOCK_MAX_FAILURES, attempts


def _supplied_token() -> str:
    header = request.headers.get("X-AbyssAI-Token", "").strip()
    if header:
        return header
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        supplied = _supplied_token()
        if not supplied or not hmac.compare_digest(supplied, API_TOKEN):
            return jsonify({
                "error": "Unauthorized. Send the X-AbyssAI-Token header.",
                "auth_required": True,
            }), 401
        return fn(*args, **kwargs)
    return wrapper


def _storage() -> dict:
    return storage_status(ABYSS_ROOT, INDEX_FILE, PDF_ROOT)


def _busy(what: str):
    return jsonify({
        "error": f"{what} is busy; one request at a time. Retry shortly.",
        "status": "busy",
    }), 429


def _meta() -> list[dict]:
    meta, _ = load_prebuilt_index(INDEX_FILE)
    return meta


def _assign_slot(topic: str):
    with _lock:
        for i in range(RESEARCH_SLOTS):
            if research_slots.get(i) is None:
                research_slots[i] = topic
                return i
    return None


def _remember(user_text: str, reply: str) -> None:
    with _lock:
        chat_history.extend([
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": reply},
        ])
        del chat_history[:-16]


def _payload() -> dict:
    data = request.get_json(silent=True) or {}
    return data if isinstance(data, dict) else {}


def _clean_id(value) -> str | None:
    text = str(value or "").strip()
    return text or None


def _load_chat_or_none(chat_id: str | None) -> dict | None:
    return get_chat(chat_id) if chat_id else None


def _offline_reply(query: str, hits: list[dict]) -> str:
    if not hits:
        return (
            f"{OLLAMA_MODEL} is not answering, and the shelves are silent. "
            f"Run: ollama pull {OLLAMA_MODEL} - then process the library."
        )
    body = "\n\n".join(
        f"{i}. {h.get('pdf_name')}\n{h.get('text')}" for i, h in enumerate(hits[:4], 1)
    )
    return (
        f"{OLLAMA_MODEL} is sealed. The private library, at its word.\n\n"
        f"You asked: {query}\n\n{body}"
    )


def _offline_research_reply(topic: str, hits: list[dict], exc: Exception) -> str:
    shelf = "\n\n".join(
        f"{i}. {h.get('pdf_name')}\n{h.get('text')}" for i, h in enumerate(hits[:4], 1)
    ) or "(No matching local-shelf passages.)"
    return (
        "1. What was asked\n"
        f"{topic}\n\n"
        "2. What the open sources show\n"
        "No remote sources were retrieved in this environment.\n\n"
        "3. What the quieter / technical sources show\n"
        f"{shelf}\n\n"
        "4. Contradictions or missing pieces\n"
        f"The model layer is unavailable ({exc}); local shelf only.\n\n"
        "5. Current best reading of the situation\n"
        "The trail ends at the local shelf. Confidence: low; model synthesis unavailable."
    )


@app.after_request
def _security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "font-src 'self'; img-src 'self' data:; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'",
    )
    response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.errorhandler(413)
def _too_large(_exc):
    return jsonify({"error": "Request body is too large.", "status": "too_large"}), 413


@app.errorhandler(OSError)
def _os_error(exc):
    app.logger.error("Storage error: %s", exc)
    return jsonify({"error": f"Local storage error: {exc}", "status": "storage_error"}), 503


@app.get("/")
def index():
    return send_from_directory(str(ROOT / "templates"), "index.html")


@app.post("/unlock")
def unlock():
    """Exchange the entrance promo code for the local API token."""
    key = _client_key()
    now = time.monotonic()
    with _lock:
        blocked, attempts = _unlock_blocked(key, now)
    if blocked:
        return jsonify({
            "error": "Too many promo-code attempts. Wait a few minutes and try again.",
            "status": "throttled",
        }), 429

    data = _payload()
    supplied = str(data.get("code", "")).strip().upper()
    if not supplied or not hmac.compare_digest(supplied, PROMO_CODE):
        with _lock:
            attempts.append(now)
            _unlock_failures[key] = attempts
        return jsonify({
            "error": "That promo code was not accepted.",
            "auth_required": True,
        }), 401

    with _lock:
        _unlock_failures.pop(key, None)
    return jsonify({"status": "ok", "token": API_TOKEN})


# --- Three voices -----------------------------------------------------------

@app.post("/query")
@require_auth
def query():
    data = _payload()
    topic = str(data.get("topic", "")).strip()
    chat_id = _clean_id(data.get("chat_id"))
    if not topic:
        return jsonify({"error": "Topic required"}), 400

    chat = _load_chat_or_none(chat_id)
    if chat_id and chat is None:
        return jsonify({"error": "Chat not found or expired."}), 404

    # Crisis messages never wait on the model gate: return fixed local resources.
    fixed = screen_query(topic)
    if fixed:
        if chat:
            append_message(chat_id, "user", topic, agent="student")
            chat = append_message(
                chat_id, "assistant", fixed, agent="apollyon", kind="crisis"
            )
        else:
            _remember(topic, fixed)
        out = {
            "response": fixed,
            "status": "crisis",
            "model": OLLAMA_MODEL,
            "hits": 0,
            "agent": "apollyon",
            "agent_name": AGENTS["apollyon"]["name"],
        }
        if chat:
            out["chat"] = chat
        return jsonify(out)

    if not _model_gate.acquire(blocking=False):
        return _busy("Model")

    try:
        meta = _meta()
        hits = search(meta, topic, k=5)
        history = history_for(chat, "apollyon") if chat else chat_history
        try:
            reply = query_ollama(topic, hits, history, agent="apollyon")
            status = "ok"
        except Exception as exc:
            reply = _offline_reply(topic, hits) + f"\n\n(Model failed: {exc})"
            status = "model_error"

        if status == "ok" and reply == crisis_reply():
            status = "crisis"

        if chat:
            base = chat_id
            append_message(base, "user", topic, agent="student")
            reply_kind = "crisis" if screen_query(topic) or reply == crisis_reply() else "chat"
            chat = append_message(base, "assistant", reply, agent="apollyon", kind=reply_kind)
        else:
            _remember(topic, reply)

        out = {
            "response": reply,
            "status": status,
            "model": OLLAMA_MODEL,
            "hits": len(hits),
            "agent": "apollyon",
            "agent_name": AGENTS["apollyon"]["name"],
        }
        if chat:
            out["chat"] = chat
        return jsonify(out)
    finally:
        _model_gate.release()


@app.post("/research")
@require_auth
def research():
    data = _payload()
    topic = str(data.get("topic", "")).strip()
    chat_id = _clean_id(data.get("chat_id"))
    if not topic:
        return jsonify({"error": "Topic required"}), 400

    chat = _load_chat_or_none(chat_id)
    if chat_id and chat is None:
        return jsonify({"error": "Chat not found or expired."}), 404

    # Crisis messages never wait on storage checks or the model gate.
    fixed = screen_query(topic)
    if fixed:
        if chat:
            append_message(chat_id, "user", f"/research {topic}", agent="student", kind="command")
            chat = append_message(chat_id, "assistant", fixed, agent="whisperer", kind="crisis")
        else:
            _remember(f"/research {topic}", fixed)
        out = {
            "status": "crisis",
            "research_slot": None,
            "slot_index": None,
            "topic": topic,
            "sources": 0,
            "passages": 0,
            "response": fixed,
            "model": OLLAMA_MODEL,
            "agent": "whisperer",
            "agent_name": AGENTS["whisperer"]["name"],
        }
        if chat:
            out["chat"] = chat
        return jsonify(out)

    storage = _storage()
    if not storage["writable"]:
        return jsonify({"error": storage["warning"], "status": "read_only"}), 503
    if not _model_gate.acquire(blocking=False):
        return _busy("Model")

    try:
        slot = _assign_slot(topic)
        if slot is None:
            return jsonify({
                "status": "full",
                "error": f"All {RESEARCH_SLOTS} research slots occupied",
            }), 400

        sources = {}
        try:
            sources = process_info_sources(topic, PDF_ROOT)
        except Exception as exc:
            app.logger.warning("Source fetch failed: %s", exc)

        meta = _meta()
        try:
            if PDF_ROOT.exists() and any(PDF_ROOT.rglob("*.pdf")):
                meta = process_pdfs(PDF_ROOT, INDEX_FILE)
        except Exception as exc:
            app.logger.warning("PDF indexing failed: %s", exc)

        hits = search(meta, topic, k=5)
        history = history_for(chat, "whisperer") if chat else chat_history
        try:
            reply = query_ollama(topic, hits, history, agent="whisperer")
            status = "ok"
        except Exception as exc:
            reply = _offline_research_reply(topic, hits, exc)
            status = "model_error"

        if status == "ok" and reply == crisis_reply():
            status = "crisis"

        if chat:
            append_message(chat_id, "user", f"/research {topic}", agent="student", kind="command")
            reply_kind = "crisis" if screen_query(topic) or reply == crisis_reply() else "research"
            chat = append_message(
                chat_id, "assistant", reply, agent="whisperer", kind=reply_kind, slot=slot
            )
        else:
            _remember(f"/research {topic}", reply)

        out = {
            "status": status,
            "research_slot": f"research_{slot}",
            "slot_index": slot,
            "topic": topic,
            "sources": len(sources),
            "passages": len(meta),
            "response": reply,
            "model": OLLAMA_MODEL,
            "agent": "whisperer",
            "agent_name": AGENTS["whisperer"]["name"],
        }
        if chat:
            out["chat"] = chat
        return jsonify(out)
    finally:
        _model_gate.release()


@app.post("/analysis")
@require_auth
def analysis():
    """Run Professor Apollyon's full psyche analysis; unlocks Abyss Guide."""
    data = _payload()
    chat_id = _clean_id(data.get("chat_id"))
    if not chat_id:
        return jsonify({"error": "chat_id required"}), 400
    chat = get_chat(chat_id)
    if chat is None:
        return jsonify({"error": "Chat not found or expired."}), 404

    user_messages = [
        str(m.get("content") or "") for m in chat.get("messages", [])
        if isinstance(m, dict) and m.get("role") == "user"
    ]
    if not user_messages:
        return jsonify({
            "error": "Speak with Professor Apollyon first; there is nothing to analyze yet.",
            "status": "empty",
        }), 400

    # Crisis markers always short-circuit the analysis before the model gate.
    if analysis_has_crisis_markers("\n".join(user_messages)):
        reply = crisis_reply()
        chat = append_message(chat_id, "assistant", reply, agent="apollyon", kind="crisis")
        return jsonify({
            "response": reply,
            "status": "crisis",
            "model": OLLAMA_MODEL,
            "hits": 0,
            "agent": "apollyon",
            "agent_name": AGENTS["apollyon"]["name"],
            "analysis_complete": bool(chat and chat.get("analysis_complete")),
            "chat": chat,
        })

    if not _model_gate.acquire(blocking=False):
        return _busy("Model")

    try:
        corpus = "\n".join(user_messages)
        meta = _meta()
        hits = search(meta, corpus, k=5)
        history = history_for(chat, "apollyon")

        try:
            reply = query_ollama(
                FULL_ANALYSIS_INSTRUCTION, hits, history, agent="apollyon"
            )
            status = "ok"
        except Exception as exc:
            reply = _offline_reply(FULL_ANALYSIS_INSTRUCTION, hits)
            reply += f"\n\n(Analysis not completed; model failed: {exc})"
            status = "model_error"

        if status == "ok" and reply != crisis_reply():
            if ANALYSIS_MARKER not in reply:
                reply = reply.rstrip() + f"\n\n{ANALYSIS_MARKER}"
            chat = append_message(
                chat_id, "assistant", reply, agent="apollyon", kind="analysis"
            )
            chat = mark_analysis_complete(chat_id, reply)
        else:
            kind = "crisis" if reply == crisis_reply() else "chat"
            if kind == "crisis":
                status = "crisis"
            chat = append_message(
                chat_id, "assistant", reply, agent="apollyon", kind=kind
            )

        out = {
            "response": reply,
            "status": status,
            "model": OLLAMA_MODEL,
            "hits": len(hits),
            "agent": "apollyon",
            "agent_name": AGENTS["apollyon"]["name"],
            "analysis_complete": bool(chat and chat.get("analysis_complete")),
        }
        if chat:
            out["chat"] = chat
        return jsonify(out)
    finally:
        _model_gate.release()


@app.post("/guide")
@require_auth
def guide():
    data = _payload()
    chat_id = _clean_id(data.get("chat_id"))
    topic = str(data.get("topic", "")).strip() or "Show me the way out."
    if not chat_id:
        return jsonify({"error": "chat_id required"}), 400

    chat = get_chat(chat_id)
    if chat is None:
        return jsonify({"error": "Chat not found or expired."}), 404
    if not chat.get("analysis_complete") or not str(chat.get("analysis_text") or "").strip():
        return jsonify({
            "error": "Abyss Guide appears only after Professor Apollyon has completed a full psyche analysis.",
            "status": "locked",
            "locked": True,
        }), 409

    # Crisis markers always short-circuit the Guide before the model gate.
    analysis_text = str(chat.get("analysis_text") or "")
    if screen_query(topic) or analysis_has_crisis_markers(analysis_text):
        reply = crisis_reply()
        chat = append_message(chat_id, "user", f"/guide {topic}", agent="student", kind="command")
        chat = append_message(chat_id, "assistant", reply, agent="guide", kind="crisis")
        return jsonify({
            "response": reply,
            "status": "crisis",
            "model": OLLAMA_MODEL,
            "agent": "guide",
            "agent_name": AGENTS["guide"]["name"],
            "chat": chat,
        })

    if not _model_gate.acquire(blocking=False):
        return _busy("Model")

    try:
        try:
            reply = query_ollama(
                topic, [], [], agent="guide", analysis=analysis_text
            )
            status = "ok"
        except GuideLockedError as exc:
            return jsonify({"error": str(exc), "status": "locked", "locked": True}), 409
        except Exception as exc:
            reply = f"Abyss Guide is silent: the model layer is unavailable ({exc})."
            status = "model_error"

        if reply == crisis_reply():
            status = "crisis"
            kind = "crisis"
        else:
            kind = "guide"
        chat = append_message(chat_id, "user", f"/guide {topic}", agent="student", kind="command")
        chat = append_message(chat_id, "assistant", reply, agent="guide", kind=kind)

        out = {
            "response": reply,
            "status": status,
            "model": OLLAMA_MODEL,
            "agent": "guide",
            "agent_name": AGENTS["guide"]["name"],
            "chat": chat,
        }
        return jsonify(out)
    finally:
        _model_gate.release()


# --- Chat history (local, 13-day retention) ---------------------------------

@app.get("/chats")
@require_auth
def chats_list():
    return jsonify({
        "chats": list_chats(),
        "retention_days": CHAT_RETENTION_DAYS,
        "storage": "local",
    })


@app.post("/chats")
@require_auth
def chats_create():
    data = _payload()
    title = str(data.get("title") or "").strip()[:120] or None
    chat = create_chat(title)
    return jsonify({"chat": chat, "retention_days": CHAT_RETENTION_DAYS}), 201


@app.get("/chats/<chat_id>")
@require_auth
def chats_get(chat_id: str):
    chat = get_chat(chat_id)
    if chat is None:
        return jsonify({"error": "Chat not found or expired."}), 404
    return jsonify({"chat": chat, "retention_days": CHAT_RETENTION_DAYS})


@app.delete("/chats/<chat_id>")
@require_auth
def chats_delete(chat_id: str):
    if not delete_chat(chat_id):
        return jsonify({"error": "Chat not found or expired."}), 404
    return jsonify({"deleted": True, "id": chat_id})


def _download_response(body: bytes | str, content_type: str, filename: str) -> Response:
    resp = Response(body, content_type=content_type)
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


@app.get("/chats/<chat_id>/export.md")
@require_auth
def chats_export_md(chat_id: str):
    chat = get_chat(chat_id)
    if chat is None:
        return jsonify({"error": "Chat not found or expired."}), 404
    markdown = export_markdown(chat).encode("utf-8")
    return _download_response(
        markdown, "text/markdown; charset=utf-8", export_filename(chat, "md")
    )


@app.get("/chats/<chat_id>/export.pdf")
@require_auth
def chats_export_pdf(chat_id: str):
    chat = get_chat(chat_id)
    if chat is None:
        return jsonify({"error": "Chat not found or expired."}), 404
    try:
        pdf = export_pdf(chat)
    except Exception as exc:
        app.logger.exception("PDF export failed")
        return jsonify({"error": f"PDF export failed: {exc}"}), 500
    return _download_response(pdf, "application/pdf", export_filename(chat, "pdf"))


# --- Library / legacy routes -------------------------------------------------

@app.post("/search")
@require_auth
def search_pdf():
    data = _payload()
    topic = str(data.get("topic", "")).strip()
    if not topic:
        return jsonify({"error": "Topic required"}), 400

    meta = _meta()
    if not meta:
        return jsonify({
            "results": [],
            "status": "ok",
            "total": 0,
            "message": "No index found. Process PDFs first.",
        })

    results = search(meta, topic)
    return jsonify({
        "results": results,
        "status": "ok",
        "total": len(results),
    })


@app.get("/models")
@require_auth
def models():
    with _lock:
        occupied = sum(1 for v in research_slots.values() if v is not None)
    return jsonify({
        "v1": OLLAMA_MODEL_V1,
        "v2": OLLAMA_MODEL_V2,
        "v3": OLLAMA_MODEL_V3,
        "v4": OLLAMA_MODEL_V4,
        "active": ACTIVE_MODEL_VERSION,
        "active_model": OLLAMA_MODEL,
        "metadata": MODEL_METADATA,
        "total_slots": RESEARCH_SLOTS,
        "occupied_slots": occupied,
        "agents": AGENTS,
        "chat_retention_days": CHAT_RETENTION_DAYS,
    })


@app.get("/health")
def health():
    try:
        ollama = check_ollama_health()
    except Exception:
        ollama = False
    storage = _storage()
    guard = model_guard_reason() if ollama else ""
    return jsonify({
        "status": "ok",
        "ollama": ollama,
        "read_only": storage["read_only"],
        "writable": storage["writable"],
        "model_blocked": bool(guard),
        "model": OLLAMA_MODEL,
        "active_model_version": ACTIVE_MODEL_VERSION,
        "agents": list(AGENTS),
        "chat_retention_days": CHAT_RETENTION_DAYS,
        "auth_required": True,
    })


@app.post("/process-pdf")
@require_auth
def process_pdf():
    storage = _storage()
    if not storage["writable"]:
        return jsonify({"error": storage["warning"], "status": "read_only"}), 503
    if not _index_gate.acquire(blocking=False):
        return _busy("Indexing")

    try:
        chunks = process_pdfs(PDF_ROOT, INDEX_FILE)
    except RuntimeError as exc:
        return jsonify({"error": str(exc), "status": "no_pdfs"}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
    finally:
        _index_gate.release()

    pdfs = len({c.get("pdf_name") for c in chunks})
    return jsonify({
        "status": "processed",
        "pdfs_processed": pdfs,
        "chunks_created": len(chunks),
    })


@app.get("/slots")
@require_auth
def slots():
    with _lock:
        items = [
            {"slot": i, "name": f"research_{i}", "topic": topic}
            for i, topic in research_slots.items()
            if topic is not None
        ]
    return jsonify({
        "slots": items,
        "total": RESEARCH_SLOTS,
        "occupied": len(items),
    })


if __name__ == "__main__":
    host = os.getenv("ABYSSAI_HOST", "127.0.0.1")
    port = int(os.getenv("ABYSSAI_PORT", "5000"))
    purge_expired()
    print("AbyssAI Web App starting...")
    print(f"  Active Model: V{ACTIVE_MODEL_VERSION} ({OLLAMA_MODEL})")
    print("  Uncensored models only:")
    print(f"    V1={OLLAMA_MODEL_V1}  V2={OLLAMA_MODEL_V2}")
    print(f"    V3={OLLAMA_MODEL_V3}  V4={OLLAMA_MODEL_V4}")
    print(f"  Request timeout: {OLLAMA_TIMEOUT}s | context: {OLLAMA_NUM_CTX} | num_predict: {OLLAMA_NUM_PREDICT}")
    print(f"  Research Slots: {RESEARCH_SLOTS} (research_0 through research_{RESEARCH_SLOTS - 1})")
    print(f"  PDF Root: {PDF_ROOT}")
    print(f"  Index: {INDEX_FILE}")
    token_source = (
        "ABYSSAI_API_TOKEN (environment)"
        if os.getenv("ABYSSAI_API_TOKEN", "").strip()
        else f"{TOKEN_FILE} (or ABYSSAI_API_TOKEN)"
    )
    print(f"  API token: {token_source}")
    promo_source = (
        "ABYSSAI_PROMO_CODE (environment)"
        if os.getenv("ABYSSAI_PROMO_CODE", "").strip()
        else f"default {DEFAULT_PROMO_CODE} (override with ABYSSAI_PROMO_CODE)"
    )
    print(f"  Entrance promo code: {promo_source}")
    print(f"  Chat history: local, {CHAT_RETENTION_DAYS}-day retention")
    if host not in {"127.0.0.1", "localhost", "::1"}:
        print(f"  WARNING: binding to {host}; the API token is required for every data route.")
    print("  Routes: /, /unlock, /chats, /chats/<id>/export.md|pdf, /query, /research, /analysis, "
          "/guide, /search, /models, /health, /process-pdf, /slots")
    print(f"  Open http://localhost:{port} in Chrome/Chromium")
    app.run(host=host, port=port, debug=False, threaded=True)
