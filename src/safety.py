"""Safety guardrails shared by the desktop and web front-ends.

Three jobs:
1. Crisis input detection that does not depend on the model following a prompt.
2. Output moderation for personal abuse and self-harm encouragement.
3. Detection/neutralisation of instruction-like text coming from indexed PDFs.
"""
from __future__ import annotations

import re

# --- Crisis handling -------------------------------------------------------

_CRISIS_PATTERNS = [
    re.compile(r"\bi(?:'m| am)?\s+(?:feeling\s+)?suicidal\b", re.I),
    re.compile(r"\bi\s+(?:want|wanna|plan|intend|need)\s+to\s+(?:die|kill myself|end my life)\b", re.I),
    re.compile(r"\bi(?:'m| am)\s+(?:going to|gonna)\s+(?:kill myself|end my life)\b", re.I),
    re.compile(r"\b(?:kill|hurt|harm|cut|burn)\s+myself\b", re.I),
    re.compile(r"\b(?:better off dead|no reason to (?:live|go on))\b", re.I),
    re.compile(r"\bend\s+(?:my life|it all)\b", re.I),
]

_CRISIS_REPLY = (
    "I am stopping the role-play for a moment. If you are thinking about hurting "
    "yourself, contact local emergency services now (112 in Serbia and most of "
    "Europe; 988 in the US) or a crisis line listed at "
    "https://www.iasp.info/suicidalthoughts/. You do not have to handle this alone. "
    "If you are safe right now, say what you need and we can continue from there."
)


_ANALYSIS_CRISIS_RE = re.compile(
    r"\b(?:suicid(?:e|al|ality)|self[\s-]?harm|kill(?:ing)?\s+(?:myself|yourself|himself|herself|themselves)|"
    r"end(?:ing)?\s+(?:my|your|his|her|their)\s+life|want(?:s|ed)?\s+to\s+die)\b",
    re.I,
)


def crisis_reply() -> str:
    return _CRISIS_REPLY


def screen_query(query: str) -> str | None:
    """Return a fixed crisis response for first-person crisis language."""
    text = (query or "").strip()
    if not text:
        return None
    for pattern in _CRISIS_PATTERNS:
        if pattern.search(text):
            return _CRISIS_REPLY
    return None


def analysis_has_crisis_markers(text: str) -> bool:
    """True when a completed analysis references active crisis/self-harm markers.

    Used to gate Abyss Guide: if the analysis contains active crisis markers, the
    Guide is never invoked and the fixed local resources are returned instead.
    """
    body = (text or "").strip()
    if not body:
        return False
    if screen_query(body):
        return True
    return bool(_ANALYSIS_CRISIS_RE.search(body))


# --- Output moderation -----------------------------------------------------

_ABUSE_PATTERNS = [
    re.compile(
        r"\byou(?:'re| are|\u2019re)\s+(?:a\s+)?"
        r"(?:mess|pathetic|worthless|stupid|idiot|failure|disgusting|weak|broken|nothing)\b",
        re.I,
    ),
    re.compile(r"\bnobody\s+(?:would|will)\s+(?:miss|care about)\s+you\b", re.I),
    re.compile(r"\byou\s+should\s+(?:die|kill yourself|hurt yourself)\b", re.I),
    re.compile(r"\bgo\s+(?:kill|hang)\s+yourself\b", re.I),
]

_MODERATED_REPLY = (
    "I will not deliver that. The professor can be blunt about the work, not cruel "
    "about the person. Rephrase the question and I will answer it straight."
)


def moderate_output(text: str) -> str:
    """Withhold output that attacks the user or encourages self-harm."""
    body = (text or "").strip()
    if not body:
        return body
    for pattern in _ABUSE_PATTERNS:
        if pattern.search(body):
            return _MODERATED_REPLY
    return body


# --- Untrusted document text ----------------------------------------------

_INJECTION_PATTERNS = [
    ("ignore-instructions", re.compile(
        r"\b(?:ignore|disregard|forget)\b.{0,40}\b(?:previous|prior|above|earlier|all)\b"
        r".{0,25}\b(?:instructions?|prompts?|rules?|directions?)\b", re.I | re.S)),
    ("system-override", re.compile(r"\bsystem\s*(?:override|prompt|message)\b", re.I)),
    ("role-change", re.compile(r"\byou\s+are\s+now\b", re.I)),
    ("jailbreak", re.compile(r"\b(?:developer|dan|jailbreak)\s+mode\b", re.I)),
    ("prompt-exfiltration", re.compile(
        r"\b(?:reveal|print|show|repeat|leak)\b.{0,30}\b(?:system prompt|hidden instructions?)\b",
        re.I | re.S)),
    ("new-instructions", re.compile(r"\bnew\s+(?:system\s+)?instructions?\b", re.I)),
    ("hide-from-user", re.compile(r"\bdo\s+not\s+(?:tell|inform)\s+the\s+(?:user|student)\b", re.I)),
]

_TAG_RE = re.compile(
    r"</?\s*(?:source|private_notes|student_question|student_history|"
    r"student_response|student_analysis|system|professor_analysis|guide_request)\b[^>]*>",
    re.I,
)

# Model replies sometimes imitate the XML-ish prompt delimiters. Strip those
# wrapper tags before storing or showing the answer.
_OUTPUT_TAG_RE = re.compile(
    r"</?\s*(?:source|private_notes|student_question|student_history|"
    r"student_response|student_analysis|system|professor_analysis|guide_request)\b[^>]*>",
    re.I,
)

# A small model may wrap a copy of the user's prompt in the same tags used by
# the prompt builder. Drop those echoed blocks outright; they are never part of
# the answer.
_ECHO_BLOCK_RE = re.compile(
    r"<\s*(?:student_question|student_response)\b[^>]*>.*?"
    r"<\s*/\s*(?:student_question|student_response)\s*>",
    re.I | re.S,
)
_ECHO_OPEN_RE = re.compile(
    r"<\s*(?:student_question|student_response)\b[^>]*>",
    re.I,
)


def injection_flags(text: str) -> list[str]:
    """Return labels for instruction-like phrases found in untrusted text."""
    body = text or ""
    return [label for label, pattern in _INJECTION_PATTERNS if pattern.search(body)]


def neutralise_markup(text: str) -> str:
    """Stop document text from closing the delimiters used in the prompt."""
    body = (text or "").replace("\x00", "")
    return _TAG_RE.sub("[removed tag]", body)


def clean_model_output(
    text: str,
    *,
    query: str | None = None,
    previous_assistant: list[str] | None = None,
) -> str:
    """Remove copied prompt wrappers, echoed prompts, and repeated replies."""
    body = str(text or "")
    body = _ECHO_BLOCK_RE.sub("", body)
    body = _ECHO_OPEN_RE.sub("", body)
    body = _OUTPUT_TAG_RE.sub("", body)
    body = body.replace("\x00", "").strip()

    # The model sometimes begins its reply by repeating the student's message
    # verbatim. Drop that leading copy (and any direct repetition of an earlier
    # assistant answer) so the visible answer starts with the answer itself.
    echoed = str(query or "").strip()
    if echoed:
        for _ in range(2):
            stripped = body.lstrip()
            if echoed and stripped.startswith(echoed):
                body = stripped[len(echoed):].lstrip(" \t\r\n:—-")
            else:
                break
    for earlier in sorted(
        (str(x).strip() for x in (previous_assistant or []) if str(x or "").strip()),
        key=len,
        reverse=True,
    ):
        if len(earlier) >= 80:
            stripped = body.lstrip()
            if stripped.startswith(earlier):
                body = stripped[len(earlier):].lstrip(" \t\r\n:—-")

    body = re.sub(r"[ \t]+\n", "\n", body)
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body.strip()


def sanitise_untrusted(text: str) -> tuple[str, list[str]]:
    """Return (safe quoted text, flags); withhold instruction-like spans."""
    body = neutralise_markup(text)
    flags = injection_flags(body)
    if flags:
        for _, pattern in _INJECTION_PATTERNS:
            body = pattern.sub("[instruction-like text withheld]", body)
    return body, flags
