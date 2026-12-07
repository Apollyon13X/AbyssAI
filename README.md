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

**Contract Address:** `0x4b49B353c0bBC7820d7220AC3B1a1f9D3b2b2654` (BSC)

**Buy $ABYSS on $QOMX DEX (LIVE):** https://dex.qomx.io/swap?from=0x4b49B353c0bBC7820d7220AC3B1a1f9D3b2b2654&to=0xC9e127bFcA0b16c276444FdC9600EE876281a831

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

#

# AbyssAI - Cross-Platform Installation Guide

## Supported Operating Systems

### Windows
1. **Prerequisites:**
   - Windows 10 or 11 (64-bit)
   - Python 3.10 or newer
   - Git for Windows
   - [Ollama](https://ollama.com/download) installed

2. **Installation Steps:**
   ```powershell
   # Clone the repository
   git clone https://github.com/apollyon13x/abyssai.git ~/AbyssAI
   
   # Change to directory
   cd ~/AbyssAI
   
   # Create virtual environment
   python3 -m venv --system-site-packages .venv
   . .venv/bin/activate
   
   # Install dependencies
   pip install -r requirements.txt
   
   # Install Ollama model
   ollama pull gurubot/TopicalStorm-uncensored:latest
   
   # Run the application
   chmod +x AbyssAI.sh
   ./AbyssAI.sh
   ```

### macOS
1. **Prerequisites:**
   - macOS 12.0 (Monterey) or newer
   - Apple Silicon (M1/M2/M3) or Intel Mac
   - Homebrew package manager (recommended)
   - [Ollama](https://ollama.com/download) for macOS

2. **Installation Steps:**
   ```bash
   # Clone the repository
   git clone https://github.com/apollyon13x/abyssai.git ~/AbyssAI
   
   # Change to directory
   cd ~/AbyssAI
   
   # Create virtual environment
   python3 -m venv --system-site-packages .venv
   source .venv/bin/activate
   
   # Install dependencies
   pip3 install -r requirements.txt
   
   # Install Ollama model
   ollama pull gurubot/TopicalStorm-uncensored:latest
   
   # Run the application
   chmod +x AbyssAI.sh
   ./AbyssAI.sh
   ```

### Linux Distributions

#### Debian/Ubuntu
```bash
# Install system dependencies
sudo apt update
sudo apt install -y python3-pip git curl

# Clone the repository
git clone https://github.com/apollyon13x/abyssai.git ~/AbyssAI
cd ~/AbyssAI

# Create virtual environment
python3 -m venv --system-site-packages .venv
source .venv/bin/activate

# Install Python dependencies
pip3 install -r requirements.txt

# Install Ollama
curl -fsSL https://ollama.com/install.sh | bash
ollama pull gurubot/TopicalStorm-uncensored:latest

# Run the application
chmod +x AbyssAI.sh
./AbyssAI.sh
```

#### Arch Linux
```bash
# Install system dependencies
sudo pacman -S python-pip git curl

# Clone the repository
git clone https://github.com/apollyon13x/abyssai.git ~/AbyssAI
cd ~/AbyssAI

# Create virtual environment
python3 -m venv --system-site-packages .venv
source .venv/bin/activate

# Install Python dependencies
pip3 install -r requirements.txt

# Install Ollama
curl -fsSL https://ollama.com/install.sh | bash
ollama pull gurubot/TopicalStorm-uncensored:latest

# Run the application
chmod +x AbyssAI.sh
./AbyssAI.sh
```

#### RedHat/CentOS/Fedora
```bash
# Install system dependencies
sudo dnf install -y python3-pip git curl

# Clone the repository
git clone https://github.com/apollyon13x/abyssai.git ~/AbyssAI
cd ~/AbyssAI

# Create virtual environment
python3 -m venv --system-site-packages .venv
source .venv/bin/activate

# Install Python dependencies
pip3 install -r requirements.txt

# Install Ollama
curl -fsSL https://ollama.com/install.sh | bash
ollama pull gurubot/TopicalStorm-uncensored:latest

# Run the application
chmod +x AbyssAI.sh
./AbyssAI.sh
```

## Quick Install (All Platforms)
```bash
# Single command install (after installing prerequisites)
git clone https://github.com/apollyon13x/abyssai.git
cd abyssai
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama pull gurubot/TopicalStorm-uncensored:latest
chmod +x AbyssAI.sh
./AbyssAI.sh
```

## Post-Installation
- Access the application at `http://localhost:5000` (or as configured)
- First run may take a moment to index and load the model
- Configure your API keys or use local mode (no API keys required)
- Set `ACTIVE_MODEL_VERSION` in `src/config.py` to switch between model tiers:
  - Version 1: `phi3:3.8b` (small, weak machines)
  - Version 2: `gurubot/TopicalStorm-uncensored:latest` (balanced, default)
  - Version 3: `llama3:70b-q4_0` (large, GPU required)
  - Version 4: `codellama:34b-q4_0` (code-specialized)


---

# Dark Psychology as Defense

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
- **DEX:** https://dex.qomx.io/swap?from=0x4b49B353c0bBC7820d7220AC3B1a1f9D3b2b2654&to=0xC9e127bFcA0b16c276444FdC9600EE876281a831
- **Telegram (paid divination skills):** @Apollyon13x
- **Admin:** death@abyssai.space
- **Tech support:** the_tech_executor@abyssai.space

---

> The abyss — all-seeing, ever-opening, sleepless and countless eyes — is staring at you. Are you rising from the ashes, or getting devoured?
>
> Your move.

---

# PROMO CODE — Portfolio Presentation

## No Coin Holding Required ✅

**Promo Code:** `ABYSS_PORTFOLIO_2026`

### What It Unlocks
- Lifetime access to **all 4 model versions** in AbyssAI
- Full divination skill access (Natal Chart, Numerology, Tarot, Dream Interpretation)
- Advisory hall entry (13-day retention)
- Exporter tools (PDF/DOCX/MD/JSON)
- Community forum access

### How to Use
1. Message `@Apollyon13x` on Telegram
2. Send: `PROMO: ABYSS_PORTFOLIO_2026`
3. Receive lifetime activation key
4. No coin holding required
5. One-time activation, permanent access

### Portfolio Presentation Notes
- Demonstrates community-accessible model
- No financial barrier to entry
- Focus on technology, not speculation
- Shows developer-centric approach
- Ideal for open source portfolio

### Target Audience
- AI researchers and developers
- Privacy advocates
- Open source proponents
- Psychology and occult studies enthusiasts
- Developers wanting local AI solutions


---

# New Website — abyssai.site

## Coming Soon 🌐

**Status:** Under Construction

### What's Coming
- **Full web interface** for AbyssAI oracle
- **Divination skills** (Natal Chart, Numerology, Tarot, Dream Interpretation)
- **Advisory hall** with 13-day retention
- **PDF/DOCX/MD/JSON exports**
- **Community features** and forums
- **Sia decentralized storage** integration preview
- **Model version selector** UI

### Timeline
- **Beta release:** Q1 2027
- **Full release:** Q2 2027
- **Early access:** Available for testers and promo code holders

### Current Access Points
- **Desktop App:** github.com/apollyon13x/abyssai (fully functional)
- **Telegram Bot:** @Apollyon13x (divination skills, promo codes)
- **GitHub Repository:** All source code and updates

### Contact
- **Website (coming):** abyssai.space
- **Telegram:** @Apollyon13x
- **Email:** tech@abyssai.site (when website launches)

> The desktop application remains the primary interface until the web version launches.
> All local features are fully functional without the web interface.

## 🤖 Two-Agents Architecture — Abyss Whisperer + Apollyon

### The Dual-Current System

Abyss AI now operates with **two synchronized agents** working in concert:

**Agent 1: Abyss Whisperer (Research)**
- Gathers, curates, and indexes external information
- Sources from .org domains, CIA archives, Wikileaks
- Feeds confidential PDFs into the platform's knowledge base
- Operates with strict anonymity — no tracking, no profiling
- Output: Structured research in .md, .csv, .docx, .pdf, .json formats

**Agent 2: Professor Apollyon (Oracle)**
- Receives the indexed research as context
- Provides deep psychological, archetypal, esoteric analysis
- Accesses the confidential sources when appropriate
- Delivers sharp, uncompromising insights — no sugarcoating
- Specializes in: inner work, shadow patterns, childhood roots, behavioral scripts

### The Workflow

```text
Abyss Whisperer Research
    ↓ (feeds PDFs into knowledge base)
Professor Apollyon Oracle
    ↓ (analyzes with full context)
Deep Insight Delivery
```

### 🔐 Confidential Sources Fetching

**Important:** To access CIA's reading room and Wikileaks archives, 
**VPN must be disabled**. These sources block traffic from VPN exit nodes.

**The Three Sources Now Integrated:**

1. **`.org` Domains** — Independent research institutions, non-profits, 
   academic archives. Accessible anytime via SearXNG.

2. **CIA's Disclosed Archives** — Declassified documents, 
   intelligence reports, freedom of information releases. 
   **VPN must be OFF** to access ciagov's reading room.

3. **Wikileaks Mirrors** — Released diplomatic cables, 
   military documents, official secrets. 
   **VPN must be OFF** to access Wikileaks endpoints.

### `fetch_all_sources()` — The Integration Point

The upgraded `src/pdf_utils.py` now includes:

```python
results = fetch_all_sources("psychopathy narcissism childhood")
# Returns dict with:
# - org_sites: [list of .org URLs]  
# - cia_archives: [list of declassified doc URLs]  
# - wikileaks: [list of Wikileak doc URLs]
# - processed: [PDFs created for AbyssAI indexing]
```

**Usage:**

```python
from src.pdf_utils import process_info_sources

# Fetch and index confidential sources
results = process_info_sources(
    "childhood trauma patterns", 
    Path("/home/ghost/abyssai/data/private")
)
```

### 🔥 Professor Apollyon — Unfiltered

> "Most people live their entire lives without ever understanding 
> why they are the way they are. The patterns repeat, 
> generation after generation, because the root was never 
> examined. I go to the root. I strip away the narrative. 
> What remains is the truth — ugly, beautiful, undeniable."

### 📝 X / Twitter Post (Sample)

> Thread: The real reason you repeat your parents' patterns.
> 
> 1. It's not genetics. It's transmission.
> 2. The unspoken rules. The silent wounds. The inherited trauma.
> 3. I scraped .org archives, CIA declassified docs, 
>    and Wikileaks mind-control programs.
> 4. The common denominator: childhood adaptation strategies.
> 
> I don't do "motivation." I do root-cause analysis. 
> Take what's useful. Discard the rest.
> 
> — Professor Apollyon
> 
> #AbyssAI #Psychology #ShadowWork #NoSugarcoating

### 📸 Screenshot Description (Talk with Apollyon)

*A black-terminal interface with green/amber terminal text. 
Apollyon's persona prompt visible. The conversation scrolls up — 
discussing a childhood pattern — "the invisible contract." 
Apollyon's response is sharp, cutting through layers of rationalization. 
No emojis. No padding. Just the raw insight. The user is seeing 
their own childhood reflected, uncomfortably, accurately. 
The kind of truth that lands like a blade — precise, necessary, 
immediately actionable.*

---

> "The sword has two edges. One cuts the false. The other reveals the real. 
> I use both. Always. — Professor Apollyon"
