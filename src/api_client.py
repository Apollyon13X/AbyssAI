"""~/AbyssAI/src/api_client.py — Ollama chat with bounded loads and timeouts."""
from __future__ import annotations

import json
import threading
from typing import Iterator, List

import requests

from src.config import (
    ABYSS_ALLOW_LARGE_MODEL,
    OLLAMA_BASE_URL,
    OLLAMA_CONNECT_TIMEOUT,
    OLLAMA_MAX_MODEL_GB,
    OLLAMA_MEMORY_FRACTION,
    OLLAMA_MIN_FREE_GB,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
    OLLAMA_TIMEOUT,
)
from src.prompt import build_user_prompt, get_system
from src.safety import analysis_has_crisis_markers, crisis_reply, moderate_output, screen_query


class ModelGuardError(RuntimeError):
    """Raised when a cold model load would exceed the configured safety budget."""


class OllamaError(RuntimeError):
    """Raised for a clear, user-facing Ollama failure."""


class GuideLockedError(RuntimeError):
    """Abyss Guide only appears after a completed full psyche analysis."""


# One generation at a time: concurrent cold loads are what pushed the host
# into swap and made the desktop unresponsive.
_generation_lock = threading.Lock()


def _has_model(names: list[str], model: str) -> bool:
    """Match Ollama model names without broad prefix false-positives."""
    if model in names:
        return True
    return ":" not in model and f"{model}:latest" in names


def _tag_data() -> list[dict]:
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=4)
        resp.raise_for_status()
        return resp.json().get("models", [])
    except Exception:
        return []


def _model_size_bytes(model: str) -> int | None:
    for item in _tag_data():
        name = item.get("name", "")
        if name == model or (":" not in model and name == f"{model}:latest"):
            try:
                return int(item.get("size") or 0) or None
            except (TypeError, ValueError):
                return None
    return None


def _loaded_models() -> set[str]:
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/ps", timeout=4)
        resp.raise_for_status()
        return {m.get("name", "") for m in resp.json().get("models", [])}
    except Exception:
        return set()


def _available_ram_gb() -> float | None:
    try:
        with open("/proc/meminfo", "r", encoding="ascii") as handle:
            for line in handle:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / (1024 * 1024)
    except (OSError, ValueError):
        return None
    return None


def model_guard_reason() -> str:
    """Return a refusal message when the selected model is unsafe to cold-load."""
    if ABYSS_ALLOW_LARGE_MODEL:
        return ""
    size = _model_size_bytes(OLLAMA_MODEL)
    if not size:
        return ""
    if OLLAMA_MODEL in _loaded_models():
        return ""

    size_gb = size / (1024 ** 3)
    available = _available_ram_gb()
    too_big = size_gb > OLLAMA_MAX_MODEL_GB
    low_memory = bool(
        available is not None
        and (size_gb > available * OLLAMA_MEMORY_FRACTION
             or available - size_gb < OLLAMA_MIN_FREE_GB)
    )
    if not (too_big or low_memory):
        return ""

    memory = f"{available:.1f} GiB available" if available is not None else "RAM unknown"
    return (
        f"Refusing to cold-load {OLLAMA_MODEL}: {size_gb:.1f} GiB model, "
        f"{memory}, guard limit {OLLAMA_MAX_MODEL_GB:.1f} GiB. "
        "A cold load of this size froze the tested 15 GiB CPU-only host. "
        "Use a smaller model (ACTIVE_MODEL_VERSION=1), or set "
        "ABYSS_ALLOW_LARGE_MODEL=1 if you accept the risk."
    )


def check_ollama_health() -> bool:
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=4)
        resp.raise_for_status()
        names = [m.get("name", "") for m in resp.json().get("models", [])]
        if not _has_model(names, OLLAMA_MODEL):
            print(f"Ollama is up, but {OLLAMA_MODEL} is not pulled yet.")
            print(f"  ollama pull {OLLAMA_MODEL}")
            return False
        guard = model_guard_reason()
        if guard:
            print(f"WARNING: {guard}")
        print(f"Ollama ready ({OLLAMA_MODEL})")
        return True
    except Exception as exc:
        print(f"Cannot reach Ollama at {OLLAMA_BASE_URL}: {exc}")
        print("  On Void: ollama serve")
        return False


def _messages(
    query: str,
    contexts: List[dict],
    history: List[dict] | None,
    agent: str,
    analysis: str | None,
) -> list:
    messages = [{"role": "system", "content": get_system(agent)}]
    if agent != "guide":
        for turn in (history or [])[-8:]:
            messages.append(turn)
    messages.append({
        "role": "user",
        "content": build_user_prompt(query, contexts, agent=agent, analysis=analysis),
    })
    return messages


def _post_chat(payload: dict, stream: bool = False):
    try:
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload,
            timeout=(OLLAMA_CONNECT_TIMEOUT, OLLAMA_TIMEOUT),
            stream=stream,
        )
    except requests.exceptions.ConnectTimeout as exc:
        raise OllamaError(
            f"Cannot connect to Ollama within {OLLAMA_CONNECT_TIMEOUT:.0f}s "
            f"at {OLLAMA_BASE_URL}. Is 'ollama serve' running?"
        ) from exc
    except requests.exceptions.ReadTimeout as exc:
        raise OllamaError(
            f"Ollama did not answer within {OLLAMA_TIMEOUT}s. The request was "
            "stopped so the interface stays usable. Try a smaller model or a "
            "shorter prompt."
        ) from exc
    except requests.exceptions.ConnectionError as exc:
        raise OllamaError(
            f"Cannot reach Ollama at {OLLAMA_BASE_URL}. Is 'ollama serve' running?"
        ) from exc

    try:
        resp.raise_for_status()
    except requests.HTTPError as exc:
        detail = (resp.text or "")[:300].strip()
        raise OllamaError(
            f"Ollama returned HTTP {resp.status_code}: {detail or 'no detail'}"
        ) from exc
    return resp


def _payload(
    query: str,
    contexts: List[dict],
    history: List[dict] | None,
    stream: bool,
    agent: str = "apollyon",
    analysis: str | None = None,
) -> dict:
    return {
        "model": OLLAMA_MODEL,
        "messages": _messages(query, contexts, history, agent, analysis),
        "stream": stream,
        "options": {
            "temperature": 0.7,
            "num_ctx": OLLAMA_NUM_CTX,
            "num_predict": OLLAMA_NUM_PREDICT,
        },
    }


def _preflight(query: str, agent: str, analysis: str | None) -> str | None:
    """Return a fixed reply that short-circuits model generation, if any."""
    crisis = screen_query(query)
    if crisis:
        return crisis
    if agent not in {"apollyon", "whisperer", "guide"}:
        raise ValueError(f"Unknown agent: {agent}")
    if agent == "guide":
        if not (analysis or "").strip():
            raise GuideLockedError(
                "Abyss Guide appears only after Professor Apollyon has completed a full psyche analysis."
            )
        if analysis_has_crisis_markers(analysis or ""):
            return crisis_reply()
    return None


def query_ollama(
    query: str,
    contexts: List[dict],
    history: List[dict] | None = None,
    *,
    agent: str = "apollyon",
    analysis: str | None = None,
) -> str:
    fixed = _preflight(query, agent, analysis)
    if fixed:
        return fixed

    reason = model_guard_reason()
    if reason:
        raise ModelGuardError(reason)

    with _generation_lock:
        # Re-check after waiting: another request may have just loaded the model.
        reason = model_guard_reason()
        if reason:
            raise ModelGuardError(reason)

        resp = _post_chat(_payload(query, contexts, history, False, agent, analysis))
        try:
            data = resp.json()
        except ValueError as exc:
            raise OllamaError("Ollama returned a non-JSON response.") from exc
        content = (data.get("message") or {}).get("content") or ""
        if not content.strip():
            raise OllamaError("Ollama returned an empty response.")
        return moderate_output(content)


def stream_ollama(
    query: str,
    contexts: List[dict],
    history: List[dict] | None = None,
    *,
    agent: str = "apollyon",
    analysis: str | None = None,
) -> Iterator[str]:
    fixed = _preflight(query, agent, analysis)
    if fixed:
        yield fixed
        return

    reason = model_guard_reason()
    if reason:
        raise ModelGuardError(reason)

    with _generation_lock:
        with _post_chat(_payload(query, contexts, history, True, agent, analysis), stream=True) as resp:
            try:
                for line in resp.iter_lines():
                    if not line:
                        continue
                    try:
                        token = json.loads(line)["message"].get("content") or ""
                    except Exception:
                        continue
                    if token:
                        yield token
            except requests.exceptions.ReadTimeout as exc:
                raise OllamaError(
                    f"Ollama stopped streaming after {OLLAMA_TIMEOUT}s."
                ) from exc
