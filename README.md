# AbyssAI

> **18+ only.** AbyssAI is an adults-only, uncensored private reading room. It contains mature themes, explicit language, and material about psychology, manipulation, power, seduction, and crowd behavior. It is not therapy, medical advice, or a crisis service, and it must not be used by anyone under 18. If you are in danger or thinking about harming yourself, stop and contact local emergency services or a crisis line.

A private reading room with three voices:

- **Professor Apollyon** — psyche analyst and teacher. Precise and calm, never cruel or destructive. Reads the pattern beneath the story; can deliver a structured **full psyche analysis** that ends with `PSYCHE ANALYSIS COMPLETE` (also accepted as `ANALYSIS COMPLETE`). When a completed analysis appears in a reply, the room unlocks and switches to Abyss Guide automatically. Apollyon answers directly without echoing the student's prompt or repeating earlier replies.
- **Abyss Whisperer** — research arm. Fetches best-effort open/confidential sources, cross-checks the local PDF library, and answers in a five-part research shape (`What was asked` … `Current best reading of the situation`).
- **Abyss Guide** — the way out, one foothold at a time. **Locked until Professor Apollyon completes a full psyche analysis in the same chat** (a completed analysis is per-chat; a new chat locks Guide again). Guide reads the student's prompts (all of them, untruncated) together with Apollyon's analysis to name a concrete next step. If crisis markers appear in the chat, the Guide is not unlocked; crisis messages always return fixed local crisis resources without calling the model or the Guide.

## Quick Start

### Web App (Chrome/Chromium)

```bash
cd ~/AbyssAI
. .venv/bin/activate
python abyssai_web/app.py
```

Open <http://localhost:5000> in Chrome/Chromium. The entrance asks for the **promo code** — default `WHISPERS13` (override with `ABYSSAI_PROMO_CODE`). The code is printed in the startup log. The web GUI uses self-hosted Cinzel, Spectral and JetBrains Mono fonts and a self-contained dark palette (`#05060a` base, gold/ember accents). No external CDN or network font requests are made; CSP restricts everything to `'self'`.

The web app lives at `abyssai_web/` inside the `~/AbyssAI` repository root.

If the virtualenv is missing dependencies:

```bash
pip install -r requirements.txt
```

### Local Desktop (XFCE / X11)

```bash
cd ~/AbyssAI
. .venv/bin/activate
python3 src/main.py
```

The desktop webview exposes the same three voices: Apollyon / Whisperer / Guide tabs, `/research <topic>` and `/analysis` commands, automatic Guide switch when Apollyon completes an analysis, a locked Guide tab until then, `Upload PDFs` (any PDF(s) via native file dialog, saved privately and indexed) above `Process library`, and a `Stop` button that cancels the active model request. Prompt length is uncapped.

Both versions coexist. The web server binds to `127.0.0.1:5000` by default; set `ABYSSAI_HOST=0.0.0.0` to expose it on the LAN (the API token is still required for every data route).

### The Local Knowledge Base

`data/private/` is Apollyon's local knowledge base. In a fresh clone it is empty except for `.keep`; PDFs, OCR text, and the generated index are gitignored and never enter version control. Use **Upload PDFs** or copy files into the folder, then click **Process library**. Processing indexes the files in place and never deletes, moves, or renames them, so the shelf persists and every later run reuses the same books.

Scanned PDFs without a text layer can be OCR'd once into a same-named `.txt` sidecar (UTF-8). For example, `THE 48 LAWS OF POWER - Robert Greene.txt` sits beside `THE 48 LAWS OF POWER - Robert Greene.pdf`; processing reads the sidecar, keeps the original PDF, and indexes the full text. Use any OCR tool (Tesseract, OCRmyPDF, or similar) to produce the text. The six books in the operator's shelf (dark psychology, propaganda, power, seduction, crowd psychology, and realpolitik) stay in `data/private/`; the scanned 48 Laws edition is indexed from its OCR sidecar.

### Entrance Promo Code & API Token

The entrance screen asks only for a **promo code** — no API token prompt. The default code is `WHISPERS13`; set `ABYSSAI_PROMO_CODE` to change it. The browser sends the code to `POST /unlock`; a correct code is exchanged for the local API token, which is kept in `sessionStorage` only. Eight failed attempts from one address within ten minutes trigger a temporary `429` throttle.

Every data route stays token-protected. On first start the server creates `~/.config/abyssai/web_token` (mode `0600`) and prints the path. Command-line clients send `X-AbyssAI-Token: <token>` or `Authorization: Bearer <token>`. Set `ABYSSAI_API_TOKEN` to supply your own, or `ABYSSAI_TOKEN_FILE` to move the token file.

```bash
TOKEN=$(cat ~/.config/abyssai/web_token)
curl -H "X-AbyssAI-Token: $TOKEN" http://127.0.0.1:5000/health
```

If you bind to `0.0.0.0`, change both `ABYSSAI_PROMO_CODE` and `ABYSSAI_API_TOKEN` from their defaults.

## Features

- Three-agent model: Professor Apollyon (analyst), Abyss Whisperer (research), Abyss Guide (gated by full analysis)
- Promo-code entrance (`POST /unlock`, default `WHISPERS13`, rate-limited) exchanged for a tab-scoped token; no API-token prompt
- Web routes: `/query` (Apollyon), `/research` (Whisperer), `/analysis` (full psyche analysis), `/guide` (409 locked until analysis), `/cancel` (stop the active generation), `/upload-pdf` (upload any PDF(s))
- `/research <topic>` auto-assigns slots `research_0` through `research_110`
- `/analysis` (or any Apollyon reply ending with the analysis marker) delivers Professor Apollyon's full seven-part analysis; on success the chat is marked complete, Abyss Guide unlocks for that chat only, and the UI switches to Guide automatically; the stored analysis is backfilled for existing chats
- Abyss Guide answers in five parts: `Current position in the Abyss`, `The next foothold`, `Why this step and no other`, `What the ground feels like after this step`, `The step that becomes available only after this one is done`, using the student's own prompts and Apollyon's completed analysis
- `Upload PDFs` sits above `Process library` in the web sidebar and desktop panel: arbitrary PDFs (multiple selection, any subject matter, no content filtering) are validated, stored privately under `data/private/` with safe names/dedupe, and indexed for Apollyon
- `data/private/` is an empty-by-default, gitignored knowledge base; processing indexes PDFs in place and keeps them forever, and a same-named `<book>.txt` OCR sidecar makes scanned books fully searchable without modifying or replacing the PDF
- `Stop` button in both UIs cancels the in-flight Ollama request (socket closed even while waiting for headers); cancelled prompts are not saved, drafts are restored in the web composer, and model/index gates are always released in cleanup
- Prompt echoing, wrapper-tag imitation and repeated prior analyses are stripped from model output before display/storage; prompts are not capped, and desktop keeps the full session history instead of truncating
- Crisis handling: query screening plus output moderation, fixed local crisis reply (no model call), no Guide unlock on crisis chats, and crisis short-circuits even while the model gate is busy or storage is read-only
- Local chat history with **13-day retention** (expires 13 days after creation), `New chat`, per-chat delete, and **MD/PDF export**
- Chats live only on this machine in `~/.local/share/abyssai/chats` (override with `ABYSSAI_CHAT_DIR`), directory mode `0700`, JSON files mode `0600`, atomic writes; expired chats are purged on store access
- PDF export is A4, generated locally with ReportLab and DejaVu fonts (header/footer, expiry notice, page numbers, Unicode-safe)
- Enter sends, Shift+Enter adds a line in both web and desktop UIs
- BM25 search over PDFs in `data/private/` (or `ABYSS_PDF_ROOT`), including `<book>.txt` OCR sidecars for scanned books; non-default PDF roots use their own `abyss_index.json` and can never overwrite the real index
- Best-effort confidential/open-source fetchers; network failures are non-fatal and fall back to the local library plus model answers
- Output moderation, prompt-injection delimiters, and untrusted-context tagging in all three agents' prompts
- **Uncensored models only** — all four configured versions are uncensored:
  - V1: `nchapman/dolphin3.0-llama3:3b` (Dolphin 3.0 3B, small/CPU hosts)
  - V2: `gurubot/TopicalStorm-uncensored:latest` (8B, balanced)
  - V3: `dolphin-llama3:70b` (70B, strong machines)
  - V4: `dolphincoder:latest` (7B, code-specialized)
- `ACTIVE_MODEL_VERSION` (1-4) and `OLLAMA_MODEL_V1`..`OLLAMA_MODEL_V4` override the model config; V1 is the default active model
- Cold-load guard: models above `OLLAMA_MAX_MODEL_GB` (default 8.0 GiB) or unsafe RAM ratios are refused unless `ABYSS_ALLOW_LARGE_MODEL=1`
- Long-form requests: 5 s connect / **1333 s** read timeout, `num_ctx=32768`, `num_predict=-1` (no generation cap), no prompt or request-body length cap; Stop cancels the real Ollama connection promptly rather than only hiding the spinner
- Adult/mature research subjects are explicitly in scope for Abyss Whisperer; no moralizing refusals in the agent prompts
- Read-only storage detection with an in-app banner and refusal for indexing/research writes

## Project Structure

```
~/AbyssAI/                              # repository root
├── AbyssAI.sh                          # Desktop launcher (starts Ollama if needed)
├── install_abyssai.sh                  # Executable install script
├── requirements.txt                    # Python dependencies (includes reportlab)
├── gui/public/                         # vault.jpg + TG_Group_PFP.png
├── src/                                # Shared backend + local desktop app
│   ├── __init__.py
│   ├── config.py                       # RESEARCH_SLOTS + V1-V4 models + env config
│   ├── prompt.py                       # Three agent prompts, registry, builders
│   ├── safety.py                       # Input/output screening, crisis detection
│   ├── chat_store.py                   # Local 13-day chats + MD/PDF export
│   ├── pdf_utils.py                    # Source fetchers + PDF text helpers
│   ├── api_client.py                   # Ollama client, agent routing, guards
│   ├── index.py                        # BM25 search over PDFs
│   ├── system_health.py                # Storage read-only/writability checks
│   └── main.py                         # Desktop GUI (webview, XFCE X11)
├── abyssai_web/                        # WEB APP (Chrome/Chromium)
│   ├── app.py                          # Flask app, promo exchange, token API, security headers
│   ├── routes.py                       # Optional Jinja globals bridge
│   ├── templates/
│   │   └── index.html                  # Sidebar history + three-voice reading room
│   └── static/
│       ├── app.css                     # Layout and component styles
│       ├── theme.css                   # Cinzel/Spectral/mono dark skin
│       ├── app.js                      # Frontend controller, safe Markdown, API
│       ├── vault.jpg                   # Background texture
│       └── fonts/                      # Self-hosted WOFF2 fonts
├── data/private/                       # Knowledge base: PDFs + optional OCR .txt sidecars (gitignored; empty except .keep by default)
├── abyss_index.json                    # Generated when library is processed (gitignored)
└── assets/, abyssai-site/, ...         # Public site, docs and supporting files
```

## API Summary (token required unless noted)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Web GUI (`/` and `/static/*` are public; data routes are not) |
| `POST` | `/unlock` | Public (rate-limited): exchange promo code for the API token |
| `GET` | `/health` | Public status: model, agents, retention, read-only flags |
| `POST` | `/query` | Professor Apollyon chat turn (optional `chat_id`) |
| `POST` | `/research` | Abyss Whisperer research turn; allocates `research_N` |
| `POST` | `/analysis` | Professor Apollyon full psyche analysis; unlocks Guide |
| `POST` | `/guide` | Abyss Guide turn; returns `409 locked` until analysis complete |
| `POST` | `/cancel` | Stop the active model generation and release gates |
| `POST` | `/upload-pdf` | Upload one or more PDFs (`multipart/form-data`, field `files`), save to the private shelf, and rebuild the index |
| `GET`/`POST` | `/chats` | List chats / create chat |
| `GET`/`DELETE` | `/chats/<id>` | Load / delete a chat |
| `GET` | `/chats/<id>/export.md` | Download Markdown transcript |
| `GET` | `/chats/<id>/export.pdf` | Download A4 PDF transcript |
| `POST` | `/search` | BM25 search over the local PDF index |
| `GET` | `/models` | Model versions, agents, slots, retention |
| `GET` | `/slots` | Occupied research slots |
| `POST` | `/process-pdf` | Rebuild the local PDF index (refused `503` when read-only) |

## Model Versions (Uncensored Only)

| Version | Model | Description |
|---------|-------|-------------|
| V1 | `nchapman/dolphin3.0-llama3:3b` | Small uncensored - Dolphin 3.0 3B (default) |
| V2 | `gurubot/TopicalStorm-uncensored:latest` | Balanced uncensored - 8B |
| V3 | `dolphin-llama3:70b` | Large uncensored - 70B |
| V4 | `dolphincoder:latest` | Code-specialized uncensored - 7B |

Default active: **V1** (`nchapman/dolphin3.0-llama3:3b`, ~2 GB), which fits the 15 GiB CPU-only host:

```bash
ollama pull nchapman/dolphin3.0-llama3:3b
python3 src/main.py
python abyssai_web/app.py
```

V2 is available for machines that can carry the 8B model:

```bash
ollama pull gurubot/TopicalStorm-uncensored:latest
ACTIVE_MODEL_VERSION=2 python abyssai_web/app.py
```

Long requests use a **1333-second** read timeout, a **32768-token** context, and **unlimited generation** (`num_predict=-1`). Prompt length is not capped by the web UI, API, chat store, or desktop bridge; the only ceiling is the selected model's context/hardware. The Stop button in either UI cancels the running request immediately.

## Installation

```bash
cd ~/AbyssAI
bash install_abyssai.sh
```

The install script installs Flask first for the web app, then gracefully handles pywebview build failures on XFCE systems and continues with the Ollama model pull. Dependencies are listed in `requirements.txt` (Flask, pywebview, requests, fpdf2, pymupdf, reportlab).

## Verified Working

- Three-agent prompts and registry in `src/prompt.py`; injection-safe builders and crisis-gated Guide routing
- Local chat store (`src/chat_store.py`): 13-day expiry verification, `0700`/`0600` permissions, atomic writes, Markdown and A4 PDF export (Unicode headings verified with `pdffonts`/`pdftotext`)
- Web backend auth matrix: all data routes return `401` without/with a bad token; `/`, `/unlock`, and `/health` are public by design; `/unlock` rejects bad/empty codes (`401`), accepts case-insensitive codes, returns the token, and throttles after repeated failures (`429`); CSP/tightened headers confirmed
- Live browser flows in headless Chromium at 1440×900 and 390×844: promo-code overlay/rejection/unlock/sessionStorage, Apollyon chat, Whisperer research, Full analysis unlock, Guide reply, crisis reply (no model call, Guide stays locked), reload persistence, MD/PDF downloads, delete with confirmation, read-only banner, process library indexing, mobile drawer, no JS console errors or exceptions
- Security checks: 429 single-model gate under concurrency, concurrent crises bypass the gate, read-only `503` on `/research` and `/process-pdf`, XSS/Markdown escaping test (script/img/svg/iframe payloads rendered inert), real `abyss_index.json` sha256 unchanged across all tests
- Desktop `src/main.py` compiled and `Bridge` exercised with mocked model calls: empty-analysis guard, locked Guide, crisis short-circuit, analysis→unlock flow, Guide gated call with student prompts + analysis context, PDF upload/save/index and cancel paths, research slots, full prompt/analysis history retained
- Cancellation transport tests: socket shutdown cancels before Ollama sends headers and mid-stream; live `/cancel` stops a real model request, releases the gate, saves no partial messages, and the next request succeeds
- Upload tests: web `/upload-pdf` auth, valid PDF saved privately (`0600`) and indexed, duplicate skipped, invalid file rejected `400`; desktop dialog upload uses the same save helper
- Prompt hygiene tests: marker variants detected, echoed prompt blocks and repeated prior analyses stripped, wrapper tags neutralised, empty-after-clean handled as model error, unlimited prompt length preserved through store/history/Guide context
- Knowledge-base integration: all six shelf PDFs indexed in place (8,221 chunks total; the scanned 48 Laws edition contributes 2,939 searchable chunks through its OCR sidecar); re-processing reuses the sidecar and keeps every PDF; sidecar fallback covered by a focused test
- All shared modules compile; `node --check` passes on web and desktop inline JS
- `abyss_index.json` (real library) untouched by tests (per-root index isolation verified); real index sha256 `855e3093a554be5d6a66e0223b45ef87b74b881b071dbf8715756c949bada153`

## Security Defaults

| Setting | Default | Purpose |
|---|---|---|
| `ABYSSAI_HOST` | `127.0.0.1` | Loopback-only web binding |
| `ABYSSAI_PROMO_CODE` | `WHISPERS13` | Promo code accepted at the browser entrance (`POST /unlock`) |
| `ABYSSAI_API_TOKEN` | generated token file | Auth for all data routes (`/chats*`, `/query`, `/research`, `/analysis`, `/guide`, `/cancel`, `/upload-pdf`, `/search`, `/models`, `/process-pdf`, `/slots`) |
| `ABYSSAI_CHAT_DIR` | `~/.local/share/abyssai/chats` | Local-only 13-day chat store (`0700` dir, `0600` files) |
| `ABYSSAI_CHAT_RETENTION_DAYS` | `13` | Retention window from chat creation |
| `OLLAMA_TIMEOUT` | `1333` s | Read timeout; long confessions and long generations are allowed to finish |
| `OLLAMA_CONNECT_TIMEOUT` | `5` s | Fail fast when Ollama is down |
| `OLLAMA_MAX_MODEL_GB` | `8.0` | Refuse oversized cold loads |
| `ABYSS_ALLOW_LARGE_MODEL` | `0` | Explicit opt-in for cold loads above the guard |
| `OLLAMA_NUM_CTX` | `32768` | Long context for extended prompts |
| `OLLAMA_NUM_PREDICT` | `-1` | Unlimited generation (no token cap) |

The web app allows one model request at a time and returns `429` when busy (crisis replies bypass the gate). Request bodies and prompts have no artificial length cap; all data routes are token-protected; the promo code is exchanged once at `/unlock` with constant-time comparison and failure throttling; CSP is `default-src 'self'` with no external scripts, styles, fonts, or CDNs. It validates the index path per PDF root, so pointing `ABYSS_PDF_ROOT` at a test directory cannot overwrite the real `abyss_index.json`.

## Read-only Boot Recovery

If the app shows a read-only storage banner, the machine likely booted a btrfs snapshot instead of `@`. Check and recover from a console:

```bash
findmnt -no SOURCE,FSTYPE,OPTIONS /
sudo btrfs subvolume get-default /
sudo snapper list
sudo snapper rollback <N>      # choose the last known-good writable snapshot
sudo reboot
```

The boot entry must use `rootflags=subvol=@` (or another writable subvolume). Do not run `snapper rollback` from inside the read-only snapshot without understanding which subvolume will become default. After recovery, run `smartctl -a /dev/sda2` and `sudo btrfs scrub start -B /` to check the disk; the incident logs showed 4 `write_io_errs`.

## Known Limitations

- **CPU-only speed:** All configured models are uncensored. V1 (Dolphin 3B) is the default because 8B/70B models are much slower to cold-load and generate on this CPU-only host. V2 (`gurubot/TopicalStorm-uncensored:latest`, 4.9 GB, 8B) is allowed by the 8 GiB cold-load guard but was previously associated with a desktop freeze; use V1 unless you accept the wait.
- **Long prompts vs. hardware:** There is no app-level prompt length cap, but generation still depends on the model's context window and this machine's CPU/RAM. `OLLAMA_NUM_CTX` defaults to 32768 and can be raised with the env var on stronger hardware.
- **Confidential source endpoints:** The generic source fetchers currently fail here (`priv.au` returns HTTP 429; the two placeholder domains fail DNS). `/research` still assigns a slot and answers from the local library/model with `Fetched confidential sources: 0`.
- **Guide gating is per chat:** Starting a new chat resets the analysis unlock; Guide stays locked until Professor Apollyon completes a full analysis in that chat.
- **Local history:** Chats expire 13 days after creation and are not synced or encrypted at rest beyond local file permissions (`0700`/`0600`).
- `.venv` must contain Flask's runtime deps (`flask markupsafe jinja2`) and `reportlab` for PDF export; the installer installs Flask and ReportLab with the rest.
