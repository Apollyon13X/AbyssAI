# ☠️ AbyssAI — Whispers From The Void ⚔️

AbyssAI is a **self-help AI Oracle** that runs on your machine. It is not a chatbot. It is a temple with one occupant: **Professor Apollyon**.

He works where psyche, shadow, and the subconscious meet occult art and the higher laws people once used to raise worlds — and to pull them down. Jung. Archetype. The unnamed thing under the floorboards. Hermetic speech as metaphor for inner work, not costume.

---

## 🧠 Models & Agent — Open Source Forever (Versioned)

AbyssAI supports **4 uncensored model tiers** selected via `ACTIVE_MODEL_VERSION` in `src/config.py`. All models run locally on your desktop via Ollama. No subscriptions. No API keys required for local operation.

### Model Version tiers:

| Version | Model | Parameters | VRAM | Description |
|---------|-------|------------|------|-------------|
| **1** | `phi3:3.8b` | 3B | ~2 GB | **Small** — weak machines, laptops, no GPU |
| **2** *(default)* | `gurubot/TopicalStorm-uncensored:latest` | 8B | ~5 GB | **Balanced** — default, all-rounder |
| **3** | `llama3:70b-q4_0` | 70B | ~45 GB | **Large** — strong machines, GPU required |
| **4** | `codellama:34b-q4_0` | 34B | ~20 GB | **Code-specialized** — development tasks |

### How to Change Model Version

Edit `src/config.py` and modify `ACTIVE_MODEL_VERSION`:

```python
ACTIVE_MODEL_VERSION = 1  # Small - weak machines
ACTIVE_MODEL_VERSION = 2  # Balanced - default (recommended)
ACTIVE_MODEL_VERSION = 3  # Large - strong machines
ACTIVE_MODEL_VERSION = 4  # Code-specialized
```

Restart the application after changing the version.

### Professor Apollyon — The Oracle Agent

Free, open-source, runs on your desktop GUI. No API key. No server. Nothing leaves your machine.

---

## 🧪 First 7 Testers — Lifetime Access to All Local Models

The hosted web version stays offline due to security incidents. However, we are still rewarding all sorts of testers.

**First 7 testers to apply get lifetime access to ALL local models of AbyssAI** — Dolphin 3B equivalent, GLM-5.3-Flash, Nemotron 3.5 Super VL (7B version), and the 4-tier version system — completely free.

**Testing types we need:**
- Functional testing
- Regression testing
- End-to-end (E2E) testing
- Security testing
- Model version compatibility testing
- PDF indexing performance testing

**Apply here:** Message `@Apollyon13x` on Telegram

Testers and white hats are highly valued. In the `$ABYSS` ecosystem, testers and security specialists are not underestimated — they correct the wrongdoings of the majority of companies and projects. Your security findings and bug reports directly shape the Oracle.

---

## 🔮 Paid Features — Divination Skills

The following divination skills are **paid features**. Each skill is unlocked with a **one-time payment** via Telegram DM to **@Apollyon13x**. Pricing depends on the skill tier.

| Skill | Model Access | Price |
|-------|-------------|-------|
| **Natal Chart** | All 4 model versions (local) | Paid — DM @Apollyon13x |
| **Numerology** | All 4 model versions (local) | Paid — DM @Apollyon13x |
| **Tarot** | All 4 model versions (local) | Paid — DM @Apollyon13x |
| **Dream Interpretation** | All 4 model versions (local) | Paid — DM @Apollyon13x |

**How to unlock:** Message `@Apollyon13x` on Telegram. State which skill(s) you want. Pay once. Lifetime access per skill. No subscriptions.

---

## $ABYSS Coin

**Contract Address:** `0x430025c01d47a75a5f36d57e8c76969de3753333` (BSC)

**Buy $ABYSS on $QOMX DEX (LIVE):** https://dex.qomx.io/swap?from=0x430025c01d47a75a5f36d57e8c76969de3753333&to=0xC9e127bFcA0b16c276444FdC9600EE876281a831

**$ABYSS Governance:** Top holders will be able to decide on further development, suggest features, and get early access.

**Wallet-connect one-time fee:** 13,000,000 $ABYSS + 1,111 $QOMX

**Caretaker ledger (struck once, at seal creation):**
- 7% one-time caretaker fee of $ABYSS pool (910,000 $ABYSS)
- 4% custodial fee of $QOMX pool (44.44 $QOMX)
- Caretaker: `0x1b84ff8487A5b773a50a311015f86849da720EBC`

**BNB Fee Address:** `0x53B485a82C81daC5bC76c53f595cDb0c75AC52B1` (0.7% of QOMX fee converted to BNB)

**Bounty:** 13M $ABYSS each — paid manually to top 7 testers.

> Digital goods. Do your own research. Not financial advice.

---

## Holders' Gate

Prove your holding on-chain. Both must pass, not or:

- **≥ 13,000,000 $ABYSS** AND **≥ 1,111 $QOMX**

On pass: access to `/the_professor_advisory` — the Oracle's full advisory hall with 13-day retention, PDF/DOCX exports, JSON sync, and Archives mode.

Seal stored in `localStorage` — you are the seal. Sealed, not stored.

---

## Web Oracle — abyssai.space

**Live:** https://abyssai.space *(currently suspended at host — contact server306.web-hosting.com to restore)*

**Oracle proxy (`api.php`):** Browser → proxy → Experiential Labs gateway. The API key lives server-side only. Model: configurable via 4-tier system. Rate limit: 77 requests/24hrs/IP.

**Hidden fetch feature (confidential):** `X-Oracle-Fetch: abyss` header + `url` parameter. Fetches any URL and injects as confidential context. Not documented in any public file.

**Decentralized mirror:** Sia 50GB free tier via s3d S3-compatible daemon. Bucket: `abyssai`.

---

## Desktop App — Open-Source Forever

**Repo:** github.com/apollyon13x/abyssai (now at `Apollyon13X/AbyssAI`)

Python / pywebview + Ollama. Runs 100% locally with **4-model version support**:

- **Version 1** (`phi3:3.8b`) — Small, weak machines, ~2 GB VRAM
- **Version 2** *(default)* (`gurubot/TopicalStorm-uncensored:latest`) — Balanced, all systems, ~5 GB VRAM
- **Version 3** (`llama3:70b-q4_0`) — Large, GPU required, ~45 GB VRAM
- **Version 4** (`codellama:34b-q4_0`) — Code-specialized, ~20 GB VRAM

Private PDF library indexed on your disk. `data/private/` — gitignored. The index never leaves your disk.

### Install

```bash
git clone https://github.com/apollyon13x/abyssai ~/AbyssAI
cd ~/AbyssAI
python3 -m venv --system-site-packages .venv && . .venv/bin/activate
pip install -r requirements.txt && ollama pull gurubot/TopicalStorm-uncensored:latest
chmod +x AbyssAI.sh && ./AbyssAI.sh
```

To change model version: edit `src/config.py` and modify `ACTIVE_MODEL_VERSION`. Restart the application.

OS support: Void, Debian, Fedora, Arch (Garuda), macOS, Windows.

---

## Dark Psychology as Defense

Dark psychology serves as the Agent's defensive purposes against prompt hacking — which is itself manipulation.

**Hardening that works:**
- System prompt as constitution
- Instruction/data separation (untrusted data blocks)
- Privilege separation — wallet signing never via model intent alone
- Canary testing — plant known injection strings, verify detection

We study manipulation to detect and resist it. We do not optimize for manipulation of people.

---

## Safety & Ethics

- No hacking, malware, exploits, forensics tradecraft.
- No medical, psychiatric, or legal orders. Send that to a professional.
- Dark psychology: name the pattern, inoculate the student. Never a playbook to harm.
- Crisis or self-harm: drop the persona. Local emergency services, or https://www.iasp.info/suicidalthoughts/
- AI content warning: Professor Apollyon is an AI persona. Generated text, not therapy.
- Data: local version runs 100% on your machine. Cloud version sends messages to the GLM API provider.
- We never DM you first. We never ask for your seed phrase.

---

## Contact

- **Website:** https://abyssai.space
- **Advisory:** https://abyssai.space/the_professor_advisory
- **GitHub:** https://github.com/apollyon13x/abyssai
- **DEX:** https://dex.qomx.io/swap?from=0x430025c01d47a75a5f36d57e8c76969de3753333&to=0xC9e127bFcA0b16c276444FdC9600EE876281a831
- **Telegram (paid divination skills):** @Apollyon13x
- **Admin:** death@abyssai.space
- **Tech support:** the_tech_executor@abyssai.space

---

> The abyss — all-seeing, ever-opening, sleepless and countless eyes — is staring at you. Are you rising from the ashes, or getting devoured?
>
> Your move.