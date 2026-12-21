"""~/AbyssAI/src/api_client.py — Ollama chat with uncensored models and long requests."""
from __future__ import annotations

import http.client
import json
import socket
import ssl
import threading
from typing import Iterator, List
from urllib.parse import urlsplit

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
from src.prompt import analysis_marker_present, build_user_prompt, get_system
from src.safety import (
    analysis_has_crisis_markers,
    clean_model_output,
    crisis_reply,
    moderate_output,
    screen_query,
)


class ModelGuardError(RuntimeError):
    """Raised when a cold model load would exceed the configured safety budget."""


class OllamaError(RuntimeError):
    """Raised for a clear, user-facing Ollama failure."""


class GuideLockedError(RuntimeError):
    """Abyss Guide only appears after a completed full psyche analysis."""


class GenerationCancelled(RuntimeError):
    """Raised when the user stops an in-flight model generation."""


def _abort_handle(handle) -> None:
    """Close a socket/connection/response so a blocked Ollama call wakes now."""
    if isinstance(handle, socket.socket):
        try:
            handle.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
    try:
        handle.close()
    except Exception:
        pass


class GenerationControl:
    """Cancels the active Ollama request, including while prompt evaluation runs.

    The HTTP connection's socket is attached as soon as it connects, so calling
    cancel() shuts it down even before Ollama sends response headers.
    """

    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._handles: list = []

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def check(self) -> None:
        if self._event.is_set():
            raise GenerationCancelled("Generation stopped.")

    def cancel(self) -> None:
        self._event.set()
        with self._lock:
            handles = list(self._handles)
        for handle in handles:
            _abort_handle(handle)

    def _attach(self, handle) -> None:
        with self._lock:
            if self._event.is_set():
                _abort_handle(handle)
                raise GenerationCancelled("Generation stopped.")
            self._handles.append(handle)

    def _detach(self, handle) -> None:
        with self._lock:
            try:
                self._handles.remove(handle)
            except ValueError:
                pass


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
        "Set ABYSS_ALLOW_LARGE_MODEL=1 if you accept the risk."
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
    student_prompts: str | None = None,
) -> list:
    messages = [{"role": "system", "content": get_system(agent)}]
    if agent != "guide":
        for turn in (history or [])[-8:]:
            if not isinstance(turn, dict):
                continue
            role = turn.get("role")
            if role not in {"user", "assistant"}:
                continue
            content = str(turn.get("content") or "")
            if role == "assistant":
                content = clean_model_output(content)
                if analysis_marker_present(content):
                    # Keep the fact that the analysis happened without feeding
                    # the whole old analysis back for a small model to copy.
                    content = (
                        "[You previously delivered a full psyche analysis in this room. "
                        "Do not repeat it unless the student explicitly asks for a fresh "
                        "full analysis.]"
                    )
            if content.strip():
                messages.append({"role": role, "content": content})
    messages.append({
        "role": "user",
        "content": build_user_prompt(
            query,
            contexts,
            agent=agent,
            analysis=analysis,
            student_prompts=student_prompts,
        ),
    })
    return messages


class _OllamaStream:
    """Minimal cancellable wrapper around an http.client response."""

    def __init__(self, conn, resp, handles: list, cancel_control: GenerationControl | None):
        self._conn = conn
        self._resp = resp
        self._handles = list(handles)
        self._control = cancel_control

    def iter_lines(self) -> Iterator[bytes]:
        while True:
            if self._control is not None:
                self._control.check()
            try:
                line = self._resp.readline()
            except (socket.timeout, TimeoutError) as exc:
                if self._control is not None and self._control.cancelled:
                    raise GenerationCancelled("Generation stopped.") from exc
                raise OllamaError(
                    f"Ollama stopped streaming after {OLLAMA_TIMEOUT}s."
                ) from exc
            except (OSError, ValueError, http.client.HTTPException) as exc:
                if self._control is not None and self._control.cancelled:
                    raise GenerationCancelled("Generation stopped.") from exc
                raise OllamaError(f"Ollama stream failed: {exc}") from exc
            if not line:
                break
            yield line.rstrip(b"\r\n")

    def close(self) -> None:
        if self._control is not None:
            for handle in self._handles:
                self._control._detach(handle)
        try:
            self._resp.close()
        except Exception:
            pass
        try:
            self._conn.close()
        except Exception:
            pass


def _post_chat(
    payload: dict,
    stream: bool = False,
    cancel_control: GenerationControl | None = None,
):
    """POST /api/chat over a socket GenerationControl can shut down mid-wait."""
    if cancel_control is not None:
        cancel_control.check()
    parts = urlsplit(OLLAMA_BASE_URL)
    scheme = parts.scheme.lower()
    if scheme not in {"http", "https"} or not parts.hostname:
        raise OllamaError(f"Invalid OLLAMA_BASE_URL: {OLLAMA_BASE_URL}")
    port = parts.port or (443 if scheme == "https" else 80)
    path = (parts.path.rstrip("/") or "") + "/api/chat"

    if scheme == "https":
        conn = http.client.HTTPSConnection(
            parts.hostname,
            port,
            timeout=OLLAMA_CONNECT_TIMEOUT,
            context=ssl.create_default_context(),
        )
    else:
        conn = http.client.HTTPConnection(
            parts.hostname, port, timeout=OLLAMA_CONNECT_TIMEOUT
        )

    handles: list = []
    resp = None
    try:
        try:
            conn.connect()
        except (socket.timeout, TimeoutError) as exc:
            if cancel_control is not None and cancel_control.cancelled:
                raise GenerationCancelled("Generation stopped.") from exc
            raise OllamaError(
                f"Cannot connect to Ollama within {OLLAMA_CONNECT_TIMEOUT:.0f}s "
                f"at {OLLAMA_BASE_URL}. Is 'ollama serve' running?"
            ) from exc
        except OSError as exc:
            if cancel_control is not None and cancel_control.cancelled:
                raise GenerationCancelled("Generation stopped.") from exc
            raise OllamaError(
                f"Cannot reach Ollama at {OLLAMA_BASE_URL}. Is 'ollama serve' running?"
            ) from exc

        sock = conn.sock
        handles = [sock, conn]
        if cancel_control is not None and sock is not None:
            cancel_control._attach(sock)
            cancel_control._attach(conn)
        if sock is not None:
            try:
                sock.settimeout(OLLAMA_TIMEOUT)
            except OSError:
                pass

        body = json.dumps(payload).encode("utf-8")
        try:
            conn.request(
                "POST",
                path,
                body=body,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/x-ndjson",
                    "Connection": "close",
                },
            )
            resp = conn.getresponse()
        except (socket.timeout, TimeoutError) as exc:
            if cancel_control is not None and cancel_control.cancelled:
                raise GenerationCancelled("Generation stopped.") from exc
            raise OllamaError(
                f"Ollama did not answer within {OLLAMA_TIMEOUT}s. The request was "
                "stopped by the configured read timeout."
            ) from exc
        except (OSError, http.client.HTTPException, ValueError) as exc:
            if cancel_control is not None and cancel_control.cancelled:
                raise GenerationCancelled("Generation stopped.") from exc
            raise OllamaError(
                f"Cannot reach Ollama at {OLLAMA_BASE_URL}. Is 'ollama serve' running?"
            ) from exc

        if resp.status != 200:
            detail = ""
            try:
                detail = resp.read(300).decode("utf-8", "replace").strip()
            except Exception:
                pass
            raise OllamaError(
                f"Ollama returned HTTP {resp.status}: {detail or 'no detail'}"
            )

        handles.append(resp)
        if cancel_control is not None:
            cancel_control._attach(resp)
        return _OllamaStream(conn, resp, handles, cancel_control)
    except BaseException:
        if cancel_control is not None:
            for handle in handles:
                cancel_control._detach(handle)
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass
        try:
            conn.close()
        except Exception:
            pass
        raise


def _payload(
    query: str,
    contexts: List[dict],
    history: List[dict] | None,
    stream: bool,
    agent: str = "apollyon",
    analysis: str | None = None,
    student_prompts: str | None = None,
) -> dict:
    return {
        "model": OLLAMA_MODEL,
        "messages": _messages(
            query, contexts, history, agent, analysis, student_prompts=student_prompts
        ),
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


def _iter_stream(resp, cancel_control: GenerationControl | None) -> Iterator[str]:
    try:
        for line in resp.iter_lines():
            if cancel_control is not None:
                cancel_control.check()
            if not line:
                continue
            try:
                data = json.loads(line)
            except ValueError:
                continue
            if data.get("error"):
                raise OllamaError(f"Ollama error: {data['error']}")
            token = (data.get("message") or {}).get("content") or ""
            if token:
                yield token
            if data.get("done"):
                break
    except GenerationCancelled:
        raise
    except OllamaError:
        raise
    except Exception as exc:
        if cancel_control is not None and cancel_control.cancelled:
            raise GenerationCancelled("Generation stopped.") from exc
        raise OllamaError(f"Ollama stream failed: {exc}") from exc


def query_ollama(
    query: str,
    contexts: List[dict],
    history: List[dict] | None = None,
    *,
    agent: str = "apollyon",
    analysis: str | None = None,
    student_prompts: str | None = None,
    cancel_control: GenerationControl | None = None,
) -> str:
    if cancel_control is not None:
        cancel_control.check()
    fixed = _preflight(query, agent, analysis)
    if fixed:
        return fixed

    reason = model_guard_reason()
    if reason:
        raise ModelGuardError(reason)

    with _generation_lock:
        if cancel_control is not None:
            cancel_control.check()
        # Re-check after waiting: another request may have just loaded the model.
        reason = model_guard_reason()
        if reason:
            raise ModelGuardError(reason)

        resp = _post_chat(
            _payload(
                query, contexts, history, True, agent, analysis,
                student_prompts=student_prompts,
            ),
            stream=True,
            cancel_control=cancel_control,
        )
        parts: list[str] = []
        try:
            for token in _iter_stream(resp, cancel_control):
                parts.append(token)
            if cancel_control is not None:
                cancel_control.check()
        finally:
            resp.close()
        content = "".join(parts)
        if not content.strip():
            raise OllamaError("Ollama returned an empty response.")
        previous = [
            str(turn.get("content") or "")
            for turn in (history or [])
            if isinstance(turn, dict) and turn.get("role") == "assistant"
        ]
        cleaned = clean_model_output(
            content, query=query, previous_assistant=previous
        )
        if not cleaned.strip():
            raise OllamaError("Ollama returned only a copy of the prompt.")
        return moderate_output(cleaned)


def stream_ollama(
    query: str,
    contexts: List[dict],
    history: List[dict] | None = None,
    *,
    agent: str = "apollyon",
    analysis: str | None = None,
    student_prompts: str | None = None,
    cancel_control: GenerationControl | None = None,
) -> Iterator[str]:
    if cancel_control is not None:
        cancel_control.check()
    fixed = _preflight(query, agent, analysis)
    if fixed:
        yield fixed
        return

    reason = model_guard_reason()
    if reason:
        raise ModelGuardError(reason)

    with _generation_lock:
        if cancel_control is not None:
            cancel_control.check()
        reason = model_guard_reason()
        if reason:
            raise ModelGuardError(reason)
        resp = _post_chat(
            _payload(
                query, contexts, history, True, agent, analysis,
                student_prompts=student_prompts,
            ),
            stream=True,
            cancel_control=cancel_control,
        )
        try:
            yield from _iter_stream(resp, cancel_control)
        finally:
            resp.close()
