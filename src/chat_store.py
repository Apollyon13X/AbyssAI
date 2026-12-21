"""~/AbyssAI/src/chat_store.py — local chat history with 13-day retention and MD/PDF export.

Chats live only on this machine as 0600 JSON files in 0700 directory
(~/.local/share/abyssai/chats by default). Each chat expires 13 days after it
was created and is deleted on the next store access.
"""
from __future__ import annotations

import html
import io
import json
import os
import re
import threading
import unicodedata
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from src.prompt import AGENTS, ANALYSIS_MARKER, analysis_marker_present
from src.safety import analysis_has_crisis_markers, clean_model_output

CHAT_RETENTION_DAYS = max(1, int(os.getenv("ABYSSAI_CHAT_RETENTION_DAYS", "13")))
CHAT_DIR = Path(os.getenv(
    "ABYSSAI_CHAT_DIR",
    str(Path.home() / ".local" / "share" / "abyssai" / "chats"),
)).expanduser()
MAX_MESSAGES = 400
MAX_CONTENT_CHARS = None  # No truncation: long confessions are stored in full.
MAX_TITLE_CHARS = 64
_ID_RE = re.compile(r"^[a-f0-9]{12,32}$")

_lock = threading.RLock()


def _now() -> datetime:
    return datetime.now().astimezone()


def _iso(dt: datetime) -> str:
    return dt.astimezone().isoformat(timespec="seconds")


def _parse(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt


def _ensure_dir() -> None:
    CHAT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(CHAT_DIR, 0o700)
    except OSError:
        pass


def _valid_id(chat_id: str) -> bool:
    return bool(_ID_RE.fullmatch(str(chat_id or "")))


def _path(chat_id: str) -> Path:
    if not _valid_id(chat_id):
        raise ValueError("Invalid chat id")
    return CHAT_DIR / f"{chat_id}.json"


def _expired(chat: dict, now: datetime | None = None) -> bool:
    expires = _parse(chat.get("expires_at"))
    if expires is None:
        return True
    return expires <= (now or _now())


def _purge_expired_locked(now: datetime | None = None) -> int:
    if not CHAT_DIR.exists():
        return 0
    now = now or _now()
    removed = 0
    for path in CHAT_DIR.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict) or _expired(data, now):
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
    for tmp in CHAT_DIR.glob(".tmp-*"):
        try:
            tmp.unlink()
        except OSError:
            pass
    return removed


def purge_expired(now: datetime | None = None) -> int:
    with _lock:
        return _purge_expired_locked(now)


def _write(chat: dict) -> None:
    _ensure_dir()
    path = _path(chat["id"])
    payload = json.dumps(chat, ensure_ascii=False, indent=2)
    tmp = CHAT_DIR / f".tmp-{chat['id']}-{uuid.uuid4().hex[:8]}"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _sync_analysis_from_messages(chat: dict) -> bool:
    """Backfill Guide unlock for chats whose Apollyon reply already has the marker.

    Replies that imitated prompt wrapper tags are skipped when a cleaner marked
    analysis exists in the same chat.
    """
    if chat.get("analysis_complete"):
        return False
    candidates: list[tuple[dict, str, str]] = []
    for message in reversed(chat.get("messages") or []):
        if not isinstance(message, dict):
            continue
        if message.get("role") != "assistant" or message.get("agent") != "apollyon":
            continue
        if message.get("kind") == "crisis":
            continue
        raw = str(message.get("content") or "")
        text = clean_model_output(raw)
        if not text or "(Model failed:" in text or "(Analysis not completed" in text:
            continue
        if not analysis_marker_present(text):
            continue
        if analysis_has_crisis_markers(text):
            continue
        candidates.append((message, text, raw))
    wrapper_re = re.compile(
        r"<\s*/?\s*(?:student_question|student_response|student_analysis)\b",
        re.I,
    )
    ordered = [c for c in candidates if not wrapper_re.search(c[2])] + [
        c for c in candidates if wrapper_re.search(c[2])
    ]
    for message, text, _raw in ordered:
        chat["analysis_complete"] = True
        chat["analysis_text"] = text
        chat["analysis_ts"] = message.get("ts") or _iso(_now())
        if message.get("kind") != "analysis":
            message["kind"] = "analysis"
        return True
    return False


def _load_locked(chat_id: str) -> dict | None:
    if not _valid_id(chat_id):
        return None
    path = _path(chat_id)
    if not path.exists():
        return None
    try:
        chat = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(chat, dict) or chat.get("id") != chat_id:
        return None
    if _expired(chat):
        try:
            path.unlink()
        except OSError:
            pass
        return None
    if _sync_analysis_from_messages(chat):
        _write(chat)
    return chat


def _plain_preview(content: str, limit: int = 110) -> str:
    text = clean_model_output(str(content or ""))
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"^[ \t]*#{1,6}[ \t]+", "", text, flags=re.M)
    text = re.sub(r"[*_~]+", "", text)
    text = re.sub(r"^[ \t]*>[ \t]?", "", text, flags=re.M)
    text = re.sub(r"^[ \t]*[-*•][ \t]+", "", text, flags=re.M)
    flat = " ".join(text.split())
    return flat[:limit] + ("…" if len(flat) > limit else "")


def _clean_title(text: str) -> str:
    flat = _plain_preview(text, limit=10_000)
    flat = re.sub(r"^/(?:research|guide|analysis)\s+", "", flat, flags=re.I)
    if not flat:
        return "New reading"
    return flat[:MAX_TITLE_CHARS].rstrip() + ("…" if len(flat) > MAX_TITLE_CHARS else "")


def create_chat(title: str | None = None) -> dict:
    with _lock:
        _purge_expired_locked()
        now = _now()
        chat = {
            "id": uuid.uuid4().hex[:16],
            "title": _clean_title(title or "New reading"),
            "created_at": _iso(now),
            "updated_at": _iso(now),
            "expires_at": _iso(now + timedelta(days=CHAT_RETENTION_DAYS)),
            "analysis_complete": False,
            "analysis_text": "",
            "analysis_ts": None,
            "messages": [],
        }
        _write(chat)
        return chat


def get_chat(chat_id: str) -> dict | None:
    with _lock:
        _purge_expired_locked()
        return _load_locked(chat_id)


def list_chats() -> list[dict]:
    with _lock:
        _purge_expired_locked()
        if not CHAT_DIR.exists():
            return []
        chats: list[dict] = []
        for path in CHAT_DIR.glob("*.json"):
            chat = _load_locked(path.stem)
            if not chat:
                continue
            messages = chat.get("messages") or []
            last = messages[-1] if messages else None
            preview = ""
            if isinstance(last, dict):
                role = last.get("role")
                who = AGENTS.get(str(last.get("agent") or ""), {}).get("short", "")
                raw_preview = _plain_preview(str(last.get("content") or ""))
                preview = f"{who}: {raw_preview}" if role != "user" and who else raw_preview
            chats.append({
                "id": chat["id"],
                "title": chat.get("title") or "New reading",
                "created_at": chat.get("created_at"),
                "updated_at": chat.get("updated_at"),
                "expires_at": chat.get("expires_at"),
                "message_count": len(messages),
                "preview": preview,
                "analysis_complete": bool(chat.get("analysis_complete")),
            })
        chats.sort(key=lambda c: str(c.get("updated_at") or ""), reverse=True)
        return chats


def save_chat(chat: dict) -> dict:
    with _lock:
        chat["updated_at"] = _iso(_now())
        _write(chat)
        return chat


def delete_chat(chat_id: str) -> bool:
    with _lock:
        _purge_expired_locked()
        if not _valid_id(chat_id):
            return False
        path = _path(chat_id)
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False


def append_message(
    chat_id: str,
    role: str,
    content: str,
    *,
    agent: str | None = None,
    kind: str | None = None,
    slot: int | None = None,
) -> dict | None:
    """Append one message. role is 'user' or 'assistant'."""
    if role not in {"user", "assistant"}:
        raise ValueError("role must be 'user' or 'assistant'")
    body = str(content or "").strip()
    if not body:
        raise ValueError("message content is empty")
    if MAX_CONTENT_CHARS is not None and len(body) > MAX_CONTENT_CHARS:
        body = body[:MAX_CONTENT_CHARS] + "\n\n[message truncated]"
    agent_name = "student" if role == "user" else (agent or "apollyon")
    with _lock:
        chat = _load_locked(chat_id)
        if chat is None:
            return None
        messages = chat.setdefault("messages", [])
        if not any(m.get("role") == "user" for m in messages) and role == "user":
            chat["title"] = _clean_title(body)
        message = {
            "id": uuid.uuid4().hex[:12],
            "role": role,
            "agent": agent_name,
            "content": body,
            "ts": _iso(_now()),
        }
        if kind:
            message["kind"] = kind
        if slot is not None:
            message["slot"] = slot
            message["slot_name"] = f"research_{slot}"
        messages.append(message)
        if len(messages) > MAX_MESSAGES:
            chat["messages"] = messages[-MAX_MESSAGES:]
        chat["updated_at"] = _iso(_now())
        _write(chat)
        return chat


def mark_analysis_complete(chat_id: str, analysis_text: str) -> dict | None:
    """Mark the chat as having a completed full psyche analysis (unlocks Guide)."""
    with _lock:
        chat = _load_locked(chat_id)
        if chat is None:
            return None
        text = clean_model_output(str(analysis_text or ""))
        if not analysis_marker_present(text):
            text = f"{text}\n\n{ANALYSIS_MARKER}".strip()
        chat["analysis_complete"] = True
        chat["analysis_text"] = text
        chat["analysis_ts"] = _iso(_now())
        chat["updated_at"] = _iso(_now())
        _write(chat)
        return chat


def history_for(chat: dict, agent: str = "apollyon") -> list[dict]:
    """Build plain chat history for the model without leaking other voices."""
    if not chat or agent == "guide":
        return []
    out: list[dict] = []
    for message in (chat.get("messages") or [])[-16:]:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        who = message.get("agent")
        if role == "user":
            content = str(message.get("content") or "")
            low = content.lstrip().lower()
            if message.get("kind") == "command" and agent != "whisperer":
                continue
            if agent != "whisperer" and low.startswith(("/research", "/guide", "/analysis")):
                continue
            if agent == "whisperer" and not low.startswith("/research") and message.get("kind") == "command":
                continue
            out.append({"role": "user", "content": content})
        elif role == "assistant" and who == agent:
            text = clean_model_output(str(message.get("content") or ""))
            # Old timeout/failure fallbacks are app notices, not model answers.
            if (
                "(Model failed:" in text
                or "(Analysis not completed; model failed:" in text
                or "The model layer is unavailable (" in text
            ):
                continue
            low = text.lstrip().lower()
            if agent == "whisperer" and len(text) < 600 and low.startswith((
                "i cannot provide", "i can't provide", "i cannot help with",
                "i can't help with", "i'm sorry, but i can't",
            )):
                # Refusals from the old censored model must not steer the uncensored one.
                continue
            if text:
                out.append({"role": "assistant", "content": text})
    return out


# --- Export -----------------------------------------------------------------

def _fmt_dt(value: Any, fallback: str = "") -> str:
    dt = _parse(value)
    if dt is None:
        return fallback
    return dt.astimezone().strftime("%Y-%m-%d %H:%M %Z")


def _agent_info(message: dict) -> tuple[str, str]:
    if message.get("role") == "user":
        return "Student", ""
    agent = str(message.get("agent") or "apollyon")
    info = AGENTS.get(agent, AGENTS["apollyon"])
    return info["name"], info["role"]


def export_markdown(chat: dict) -> str:
    title = chat.get("title") or "New reading"
    lines = [
        f"# {title}",
        "",
        "**AbyssAI — Private transcript**",
        "",
        f"- Chat ID: `{chat.get('id', '')}`",
        f"- Created: {_fmt_dt(chat.get('created_at'))}",
        f"- Updated: {_fmt_dt(chat.get('updated_at'))}",
        f"- Expires: {_fmt_dt(chat.get('expires_at'))} "
        f"(kept locally for {CHAT_RETENTION_DAYS} days)",
        f"- Messages: {len(chat.get('messages') or [])}",
        "",
        "---",
        "",
    ]
    messages = chat.get("messages") or []
    if not messages:
        lines.extend(["_No messages in this chat yet._", ""])
    for message in messages:
        name, role_label = _agent_info(message)
        stamp = _fmt_dt(message.get("ts"))
        role_suffix = f" — {role_label}" if role_label else ""
        lines.append(f"## {name}{role_suffix}")
        meta = stamp
        if message.get("slot_name"):
            meta += f" · {message['slot_name']}"
        lines.append(f"_{meta}_")
        lines.append("")
        lines.append(_structured_markdown(message).strip())
        lines.append("")
        lines.append("---")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def export_filename(chat: dict, extension: str) -> str:
    raw = unicodedata.normalize("NFKD", str(chat.get("title") or "chat"))
    ascii_title = raw.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_title).strip("-").lower()[:40]
    base = f"abyssai-{slug}-{chat.get('id', 'chat')}" if slug else f"abyssai-chat-{chat.get('id', 'chat')}"
    return f"{base}.{extension.lstrip('.')}"


# --- PDF --------------------------------------------------------------------

_PDF_REGISTERED = False


def _register_pdf_fonts() -> dict[str, str]:
    global _PDF_REGISTERED
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    candidates = {
        "AbyssSans": ["/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
        "AbyssSans-Bold": ["/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
        "AbyssSans-Oblique": ["/usr/share/fonts/TTF/DejaVuSans-Oblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"],
        "AbyssSans-BoldOblique": ["/usr/share/fonts/TTF/DejaVuSans-BoldOblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf"],
        "AbyssMono": ["/usr/share/fonts/TTF/DejaVuSansMono.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"],
        "AbyssSerif-Bold": ["/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"],
    }
    if not _PDF_REGISTERED:
        for name, paths in candidates.items():
            path = next((p for p in paths if os.path.isfile(p)), None)
            if not path:
                raise RuntimeError(f"PDF export font missing: {name}")
            pdfmetrics.registerFont(TTFont(name, path))
        pdfmetrics.registerFontFamily(
            "AbyssSans",
            normal="AbyssSans",
            bold="AbyssSans-Bold",
            italic="AbyssSans-Oblique",
            boldItalic="AbyssSans-BoldOblique",
        )
        _PDF_REGISTERED = True
    return {
        "sans": "AbyssSans",
        "bold": "AbyssSans-Bold",
        "italic": "AbyssSans-Oblique",
        "mono": "AbyssMono",
        "serif_bold": "AbyssSerif-Bold",
    }


_INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)")

_SECTION_LABELS = {
    "guide": [
        r"Current position in the Abyss",
        r"The next foothold",
        r"Why this step and no other",
        r"What the ground feels like after this step",
        r"The step that becomes available only after this one is done",
    ],
    "whisperer": [
        r"What was asked",
        r"What the open sources show",
        r"What the quieter\s*/\s*technical sources show",
        r"Contradictions or missing pieces",
        r"Current best reading of the situation(?:\s*\(with confidence level\))?",
    ],
    "analysis": [
        r"The presenting pattern",
        r"What the pattern protects(?:\s*\([^)]*\))?",
        r"The defense and its cost",
        r"The story being repeated",
        r"The hidden strength(?:\s*\([^)]*\))?",
        r"The workable center(?:\s*\([^)]*\))?",
        r"The unfinished question(?:\s*\([^)]*\))?",
    ],
}


def _structured_markdown(message: dict) -> str:
    """Promote bare section labels (from Guide/Whisperer/analysis) to headings."""
    text = str(message.get("content") or "")
    if message.get("role") != "user":
        text = clean_model_output(text)
    kind = message.get("kind")
    agent = message.get("agent")
    key = "analysis" if kind == "analysis" else agent if agent in {"guide", "whisperer"} else None
    if not key:
        return text
    pattern = re.compile(
        r"^[ \t]*(?:\d+[.)][ \t]*)?(?:\*\*)?("
        + "|".join(_SECTION_LABELS[key])
        + r")(?:\*\*)?[ \t]*:?[ \t]*$",
        re.I | re.M,
    )
    return pattern.sub(lambda m: f"### {m.group(1).strip()}", text)


def _pdf_inline(text: str) -> str:
    body = html.escape(str(text), quote=False)
    body = _INLINE_CODE_RE.sub(
        lambda m: f'<font name="AbyssMono" size="8.6" color="#3b2f2a">{m.group(1)}</font>',
        body,
    )
    body = _BOLD_RE.sub(r"<b>\1</b>", body)
    body = _ITALIC_RE.sub(r"<i>\1</i>", body)
    return body


def _pdf_markdown_blocks(text: str, styles: dict, fonts: dict) -> list:
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.platypus import HRFlowable, Paragraph, Preformatted, Spacer

    body_style = styles["Body"]
    story: list = []
    lines = str(text or "").replace("\r\n", "\n").split("\n")
    para: list[str] = []
    in_code = False
    code: list[str] = []

    def flush_para() -> None:
        if not para:
            return
        joined = " ".join(" ".join(para).split())
        if joined:
            story.append(Paragraph(_pdf_inline(joined), body_style))
            story.append(Spacer(1, 2.2 * mm))
        para.clear()

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                block = "\n".join(code)
                story.append(Preformatted(block, styles["Code"]))
                story.append(Spacer(1, 2.4 * mm))
                code.clear()
                in_code = False
            else:
                flush_para()
                in_code = True
            continue
        if in_code:
            code.append(line)
            continue
        if not stripped:
            flush_para()
            continue
        heading = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if heading:
            flush_para()
            level = len(heading.group(1))
            style = styles[f"H{min(level, 3)}"]
            story.append(Paragraph(_pdf_inline(heading.group(2)), style))
            story.append(Spacer(1, 1.6 * mm))
            continue
        if re.fullmatch(r"(?:---+|\*\*\*+)", stripped):
            flush_para()
            story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#ded7cf"),
                                    spaceBefore=1.5 * mm, spaceAfter=2.5 * mm))
            continue
        numbered = re.match(r"^(\d+)[.)]\s+(.+)$", stripped)
        if numbered:
            flush_para()
            story.append(Paragraph(
                _pdf_inline(numbered.group(2)),
                styles["List"],
                bulletText=f"{numbered.group(1)}.",
            ))
            continue
        bullet = re.match(r"^[-*•]\s+(.+)$", stripped)
        if bullet:
            flush_para()
            story.append(Paragraph(_pdf_inline(bullet.group(1)), styles["List"], bulletText="•"))
            continue
        quote = re.match(r"^>\s?(.*)$", stripped)
        if quote:
            flush_para()
            story.append(Paragraph(_pdf_inline(quote.group(1)), styles["Quote"]))
            continue
        para.append(line)
    if in_code and code:
        story.append(Preformatted("\n".join(code), styles["Code"]))
    else:
        flush_para()
    return story


def export_pdf(chat: dict) -> bytes:
    """Render a clean, searchable A4 PDF of the chat. Returns bytes."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        BaseDocTemplate, Frame, HRFlowable, KeepTogether, PageTemplate, Paragraph, Spacer,
    )

    fonts = _register_pdf_fonts()
    ink = colors.HexColor("#181419")
    muted = colors.HexColor("#6f6763")
    ember = colors.HexColor("#8f3528")
    ember_bright = colors.HexColor("#c45c4a")
    rule = colors.HexColor("#dcd5ce")
    paper = colors.HexColor("#ffffff")

    styles = {
        "Title": ParagraphStyle("A-Title", fontName=fonts["serif_bold"], fontSize=22, leading=27,
                                textColor=ink, spaceAfter=2.5 * mm),
        "Meta": ParagraphStyle("A-Meta", fontName=fonts["sans"], fontSize=8.6, leading=12.5,
                               textColor=muted, spaceAfter=0.8 * mm),
        "Speaker": ParagraphStyle("A-Speaker", fontName=fonts["sans"], fontSize=9.2, leading=12,
                                  textColor=ember, spaceAfter=0.8 * mm),
        "Stamp": ParagraphStyle("A-Stamp", fontName=fonts["sans"], fontSize=7.6, leading=10,
                                textColor=muted, spaceAfter=2.2 * mm),
        "Body": ParagraphStyle("A-Body", fontName=fonts["sans"], fontSize=9.6, leading=14.6,
                               textColor=ink, spaceAfter=2.2 * mm),
        "List": ParagraphStyle("A-List", fontName=fonts["sans"], fontSize=9.6, leading=14.6,
                               textColor=ink, leftIndent=5 * mm, bulletIndent=0.5 * mm,
                               bulletFontName=fonts["sans"], bulletFontSize=9.6,
                               spaceAfter=1.1 * mm),
        "Quote": ParagraphStyle("A-Quote", fontName=fonts["italic"], fontSize=9.4, leading=14.2,
                                textColor=colors.HexColor("#4a423f"), leftIndent=4 * mm,
                                borderPadding=(0, 0, 0, 2.5 * mm), spaceAfter=2 * mm),
        "H1": ParagraphStyle("A-H1", fontName=fonts["bold"], fontSize=13.5, leading=17.5,
                             textColor=ink, spaceBefore=1 * mm, spaceAfter=1.2 * mm),
        "H2": ParagraphStyle("A-H2", fontName=fonts["bold"], fontSize=11.4, leading=15,
                             textColor=ink, spaceBefore=0.8 * mm, spaceAfter=1 * mm),
        "H3": ParagraphStyle("A-H3", fontName=fonts["bold"], fontSize=10.2, leading=13.8,
                             textColor=ink, spaceBefore=0.6 * mm, spaceAfter=0.8 * mm),
        "Code": ParagraphStyle("A-Code", fontName=fonts["mono"], fontSize=8.1, leading=11.4,
                               textColor=colors.HexColor("#2f2926"), backColor=colors.HexColor("#f4f1ed"),
                               borderPadding=(2.5 * mm, 2.5 * mm, 2.5 * mm, 2.5 * mm), spaceAfter=2.4 * mm),
    }

    title = str(chat.get("title") or "New reading")
    expires = _fmt_dt(chat.get("expires_at"))
    created = _fmt_dt(chat.get("created_at"))
    updated = _fmt_dt(chat.get("updated_at"))
    chat_id = str(chat.get("id") or "")
    messages = chat.get("messages") or []

    buf = io.BytesIO()
    doc = BaseDocTemplate(
        buf, pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm, topMargin=24 * mm, bottomMargin=21 * mm,
        title=f"AbyssAI — {title}", author="AbyssAI",
        subject=f"Private chat transcript · kept locally for {CHAT_RETENTION_DAYS} days",
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")

    def draw_page(canvas, document) -> None:
        canvas.saveState()
        w, h = A4
        canvas.setFillColor(paper)
        canvas.rect(0, 0, w, h, fill=1, stroke=0)
        canvas.setFillColor(ink)
        canvas.setFont(fonts["sans"], 8.2)
        canvas.drawString(20 * mm, h - 14.2 * mm, "AbyssAI")
        canvas.setFillColor(muted)
        canvas.setFont(fonts["sans"], 7.6)
        canvas.drawRightString(w - 20 * mm, h - 14.2 * mm, "PRIVATE TRANSCRIPT · LOCAL ONLY")
        canvas.setStrokeColor(rule)
        canvas.setLineWidth(0.5)
        canvas.line(20 * mm, h - 16.8 * mm, w - 20 * mm, h - 16.8 * mm)
        canvas.line(20 * mm, 16.2 * mm, w - 20 * mm, 16.2 * mm)
        canvas.setFillColor(muted)
        canvas.setFont(fonts["sans"], 7.4)
        canvas.drawString(20 * mm, 11.8 * mm, f"Expires {expires} · {CHAT_RETENTION_DAYS}-day local retention")
        canvas.drawRightString(w - 20 * mm, 11.8 * mm, f"Page {document.page}")
        # thin ember seal tick
        canvas.setFillColor(ember_bright)
        canvas.rect(20 * mm, h - 17.5 * mm, 10 * mm, 0.9, fill=1, stroke=0)
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(id="page", frames=[frame], onPage=draw_page)])

    story: list = [
        Spacer(1, 2 * mm),
        Paragraph("ABYSSAI · PRIVATE ROOM", ParagraphStyle(
            "Kicker", fontName=fonts["bold"], fontSize=7.6, leading=10, textColor=ember,
            spaceAfter=2.2 * mm, charSpace=1.2)),
        Paragraph(html.escape(title, quote=False), styles["Title"]),
        Paragraph(
            f"Created {created} &nbsp;·&nbsp; Updated {updated} &nbsp;·&nbsp; {len(messages)} "
            f"message{'s' if len(messages) != 1 else ''}", styles["Meta"]),
        Paragraph(
            f"Chat ID {html.escape(chat_id, quote=False)} &nbsp;·&nbsp; Expires {expires} "
            f"&nbsp;·&nbsp; stored only on this machine", styles["Meta"]),
        Spacer(1, 3.5 * mm),
        HRFlowable(width="100%", thickness=0.8, color=rule, spaceBefore=1 * mm, spaceAfter=5.5 * mm),
    ]

    if not messages:
        story.append(Paragraph("No messages in this chat yet.", styles["Body"]))
    for message in messages:
        name, role_label = _agent_info(message)
        stamp = _fmt_dt(message.get("ts"))
        slot = f" &nbsp;·&nbsp; {html.escape(str(message.get('slot_name')))}" if message.get("slot_name") else ""
        speaker = html.escape(name)
        if role_label:
            speaker += f" <font color='#8a807b'>· {html.escape(role_label)}</font>"
        header = [
            Paragraph(speaker, styles["Speaker"]),
            Paragraph(f"{stamp}{slot}", styles["Stamp"]),
        ]
        blocks = _pdf_markdown_blocks(_structured_markdown(message), styles, fonts)
        if not blocks:
            blocks = [Paragraph("(empty)", styles["Body"])]
        # Keep speaker header with first lines of content where it fits.
        if len(blocks) >= 2:
            story.append(KeepTogether(header + blocks[:2]))
            story.extend(blocks[2:])
        else:
            story.extend(header)
            story.extend(blocks)
        if message is not messages[-1]:
            story.append(Spacer(1, 1.2 * mm))
            story.append(HRFlowable(width="100%", thickness=0.35, color=rule,
                                    spaceBefore=1.2 * mm, spaceAfter=4.2 * mm))
    doc.build(story)
    return buf.getvalue()
