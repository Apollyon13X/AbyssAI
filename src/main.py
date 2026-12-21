"""~/AbyssAI/src/main.py — native desktop window for the three-voice reading room.

Professor Apollyon (psyche analyst) · Abyss Whisperer (research arm) ·
Abyss Guide (unlocked only after Professor Apollyon completes a full psyche analysis).
"""
from __future__ import annotations

import base64
from datetime import datetime
from pathlib import Path
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import webview

from src.api_client import (
    GenerationCancelled,
    GenerationControl,
    OllamaError,
    check_ollama_health,
    model_guard_reason,
    query_ollama,
)
from src.config import ABYSS_ROOT, OLLAMA_MODEL, PDF_ROOT, RESEARCH_SLOTS
from src.index import index_path_for, load_prebuilt_index, process_pdfs, search
from src.pdf_utils import process_info_sources, save_pdf_path
from src.prompt import (
    AGENTS,
    ANALYSIS_MARKER,
    FULL_ANALYSIS_INSTRUCTION,
    analysis_marker_present,
    unwelcome as pick_unwelcome,
)
from src.safety import analysis_has_crisis_markers, crisis_reply, screen_query
from src.system_health import storage_status

# Non-default PDF roots keep their own index so the repo's real index is never touched.
INDEX_FILE = index_path_for(PDF_ROOT)

# Research command auto-numbering slots (research_0 through research_110)
research_counter = -1
research_slots = {i: None for i in range(RESEARCH_SLOTS)}

SEAL_SVG = """<svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <circle cx="32" cy="32" r="29" stroke="currentColor" stroke-width="1.2" opacity="0.55"/>
  <circle cx="32" cy="32" r="22" stroke="currentColor" stroke-width="1.6"/>
  <path d="M11 32c8.5-12.5 33.5-12.5 42 0-8.5 12.5-33.5 12.5-42 0Z" stroke="currentColor" stroke-width="1.7"/>
  <circle cx="32" cy="32" r="5.2" fill="currentColor"/>
  <path d="M32 3v8M32 53v8M3 32h8M53 32h8" stroke="currentColor" stroke-width="1.4" opacity="0.8"/>
  <path d="M32 14l2.3 5.4L40 21l-5.7 1.6L32 28l-2.3-5.4L24 21l5.7-1.6L32 14Z" fill="currentColor" opacity="0.9"/>
</svg>"""

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>AbyssAI — Whispers From The Void</title>
<style>
  :root {
    --bg: #05060a; --panel: #0d0f16; --panel-2: #131622; --line: #201d2b; --line-2: #2e293c;
    --ink: #dcd6ca; --soft: #bdb7ab; --dim: #938c7c; --faint: #6e695d;
    --gold: #c9a15a; --gold-hi: #e6c98c; --ember: #d47c55; --blood: #7e1e2a;
    --guide: #a9bfb9; --ok: #9bbfa7; --danger: #e58b7b;
    --display: "Palatino Linotype", "Book Antiqua", Palatino, Georgia, serif;
    --body: Georgia, "Times New Roman", serif;
    --mono: ui-monospace, "DejaVu Sans Mono", "SFMono-Regular", Menlo, Consolas, monospace;
  }
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  html, body { margin: 0; height: 100%; }
  body {
    display: flex; flex-direction: column; position: relative; overflow: hidden;
    background: var(--bg); color: var(--ink); font-family: var(--body); font-size: 15px; line-height: 1.65;
  }
  ::selection { background: var(--blood); color: #fff; }
  button, textarea, input { font: inherit; color: inherit; }
  button { cursor: pointer; }
  button:disabled { cursor: not-allowed; opacity: .45; }
  .vault, .veil, .grain { position: fixed; inset: 0; pointer-events: none; }
  .vault { z-index: 0; background: var(--bg) url("__VAULT__") center / cover no-repeat; }
  .veil { z-index: 1; background:
      linear-gradient(180deg, rgb(5 6 10 / 0.86) 0%, rgb(5 6 10 / 0.93) 46%, rgb(5 6 10 / 0.985) 100%),
      radial-gradient(ellipse at 50% 18%, rgb(126 30 42 / 0.28), transparent 58%),
      radial-gradient(ellipse at 82% 10%, rgb(201 161 90 / 0.10), transparent 46%); }
  .grain { z-index: 2; opacity: 0.045; mix-blend-mode: overlay;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 180 180' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"); }
  header, main { position: relative; z-index: 3; }
  header { display: flex; align-items: center; gap: 12px; padding: 13px 20px; border-bottom: 1px solid var(--line); background: rgb(8 10 16 / 0.86); }
  .logo { width: 42px; height: 42px; flex-shrink: 0; color: var(--gold); filter: drop-shadow(0 0 14px rgb(201 161 90 / 0.28)); }
  .logo svg { width: 100%; height: 100%; display: block; }
  .brand-name { font-family: var(--display); font-size: 21px; font-weight: 700; letter-spacing: 0.2em; margin: 0; line-height: 1; color: #f1ece0; }
  .kicker { font-family: var(--mono); font-size: 8.5px; letter-spacing: 0.22em; text-transform: uppercase; color: var(--ember); margin-top: 5px; }
  .stats { margin-left: auto; font-family: var(--mono); font-size: 9.5px; letter-spacing: 0.03em; color: var(--dim); text-align: right; }
  main { flex: 1; display: grid; grid-template-columns: 280px minmax(0, 1fr); gap: 0; min-height: 0; }
  aside { border-right: 1px solid var(--line); background: linear-gradient(180deg, rgb(13 15 22 / 0.95), rgb(8 9 14 / 0.98)); padding: 20px 18px; overflow: auto; }
  aside h2 { font-family: var(--mono); font-weight: 600; font-size: 10px; letter-spacing: 0.18em; text-transform: uppercase; color: var(--gold); margin: 0 0 10px; }
  aside p { color: var(--dim); font-size: 12.5px; line-height: 1.6; margin: 0 0 12px; }
  aside .voices { list-style: none; padding: 0; margin: 0 0 16px; border-top: 1px solid var(--line); }
  aside .voices li { padding: 9px 2px; border-bottom: 1px solid var(--line); font-size: 12px; color: var(--soft); line-height: 1.45; }
  aside .voices strong { display: block; font-family: var(--mono); font-size: 9.5px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--ink); margin-bottom: 2px; }
  aside .voices li.voice-a strong { color: var(--ember); }
  aside .voices li.voice-w strong { color: var(--gold-hi); }
  aside .voices li.voice-g strong { color: var(--guide); }
  #pdfroot { font-family: var(--mono); font-size: 10px; color: var(--faint); overflow-wrap: anywhere; }
  button.primary { width: 100%; height: 42px; border: 1px solid var(--gold); border-radius: 2px; background: var(--gold); color: #0a0805; font-family: var(--mono); font-size: 10px; font-weight: 600; letter-spacing: 0.16em; text-transform: uppercase; transition: background .2s, box-shadow .2s; }
  button.primary:hover:not(:disabled) { background: var(--gold-hi); box-shadow: 0 0 24px rgb(201 161 90 / 0.26); }
  button.upload-btn { width: 100%; height: 40px; margin-bottom: 8px; border: 1px solid rgb(201 161 90 / 0.55); border-radius: 2px; background: transparent; color: var(--gold-hi); font-family: var(--mono); font-size: 10px; font-weight: 600; letter-spacing: 0.16em; text-transform: uppercase; transition: background .2s, border-color .2s; }
  button.upload-btn:hover:not(:disabled) { background: rgb(201 161 90 / 0.14); border-color: var(--gold-hi); }
  #status { margin-top: 10px; min-height: 16px; font-family: var(--mono); font-size: 10px; color: var(--dim); }
  #storage-warning, #model-warning { margin-top: 10px; padding: 9px; border: 1px solid rgb(179 86 46 / 0.65); border-radius: 2px; background: rgb(126 30 42 / 0.22); color: #f0cfc6; font-size: 11.5px; line-height: 1.45; }
  #research-counter { margin-top: 12px; font-family: var(--mono); font-size: 9.5px; color: var(--gold); letter-spacing: 0.03em; }
  .desk { display: flex; flex-direction: column; min-width: 0; min-height: 0; background: rgb(5 6 10 / 0.66); }
  .thread { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 18px; padding: 26px 26px 16px; scroll-behavior: smooth; }
  .empty { margin: auto; max-width: 600px; }
  .empty .kicker { font-size: 9.5px; letter-spacing: 0.26em; color: var(--ember); }
  .empty h2 { font-family: var(--display); font-size: 38px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; line-height: 1.12; margin: 10px 0 12px; color: #f2ede2; text-shadow: 0 0 46px rgb(126 30 42 / 0.55); }
  .empty h2 em { display: block; font-family: var(--body); font-weight: 400; font-style: italic; font-size: 0.9em; letter-spacing: 0; text-transform: none; color: var(--gold); text-shadow: none; margin-top: 4px; }
  .empty p { color: var(--soft); font-size: 14px; line-height: 1.7; margin: 0; }
  .student { align-self: flex-end; max-width: min(80%, 40rem); padding: 10px 14px; border: 1px solid rgb(179 86 46 / 0.55); border-radius: 3px; background: linear-gradient(135deg, rgb(74 26 32 / 0.72), rgb(40 20 27 / 0.85)); color: #f0e9dc; font-size: 14.5px; line-height: 1.65; overflow-wrap: anywhere; }
  .bot { display: flex; gap: 10px; align-items: flex-start; max-width: 54rem; }
  .avatar { flex: 0 0 32px; width: 32px; height: 32px; margin-top: 3px; display: grid; place-items: center; border-radius: 50%; border: 1px solid rgb(var(--agent-rgb) / 0.55); background: rgb(var(--agent-rgb) / 0.08); color: var(--agent); font-family: var(--display); font-size: 14px; font-weight: 700; }
  .bot-inner { flex: 1; min-width: 0; }
  .agent-apollyon { --agent: #d97850; --agent-rgb: 217, 120, 80; }
  .agent-whisperer { --agent: #c9a15a; --agent-rgb: 201, 161, 90; }
  .agent-guide { --agent: #a9bfb9; --agent-rgb: 169, 191, 185; }
  .who { margin: 0 0 6px; font-family: var(--mono); font-size: 9.5px; font-weight: 600; letter-spacing: 0.14em; text-transform: uppercase; color: var(--agent); }
  .who span { color: var(--dim); font-weight: 400; letter-spacing: 0.06em; text-transform: none; font-family: var(--body); font-style: italic; font-size: 11.5px; margin-left: 6px; }
  .bot-text { padding: 13px 16px; border: 1px solid var(--line); border-left: 2px solid var(--agent); border-radius: 2px 4px 4px 2px; background: linear-gradient(180deg, rgb(14 16 24 / 0.96), rgb(9 11 17 / 0.97)); color: var(--ink); font-size: 14.5px; line-height: 1.72; overflow-wrap: anywhere; box-shadow: 0 14px 38px rgb(0 0 0 / 0.30); }
  .bot.crisis .bot-text { border-left-color: var(--danger); background: rgb(126 30 42 / 0.20); }
  .bot.thinking .bot-text { color: var(--dim); font-family: var(--mono); font-size: 10.5px; letter-spacing: 0.04em; }
  .unlock { margin: -6px 0 0 42px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 13px; border: 1px solid rgb(169 191 185 / 0.32); border-radius: 3px; background: rgb(169 191 185 / 0.06); }
  .unlock p { margin: 0; color: var(--soft); font-size: 12.5px; }
  .unlock strong { font-family: var(--mono); font-size: 9.5px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--guide); }
  .unlock button { height: 32px; padding: 0 12px; border: 1px solid rgb(169 191 185 / 0.55); border-radius: 2px; background: transparent; color: var(--guide); font-family: var(--mono); font-size: 9.5px; font-weight: 600; letter-spacing: 0.12em; text-transform: uppercase; }
  .unlock button:hover { background: rgb(169 191 185 / 0.14); }
  .composer-wrap { flex: 0 0 auto; border-top: 1px solid var(--line); background: linear-gradient(180deg, rgb(8 10 16 / 0.82), rgb(6 7 12 / 0.98)); padding: 11px 24px 12px; }
  .composer-inner { max-width: 860px; margin: 0 auto; }
  .agent-bar { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; margin-bottom: 8px; }
  .agent-tabs { display: inline-flex; gap: 3px; padding: 3px; border: 1px solid var(--line); border-radius: 3px; background: rgb(10 12 18 / 0.9); }
  .agent-tab { height: 29px; padding: 0 11px; border: 0; border-radius: 2px; background: transparent; color: var(--dim); font-family: var(--mono); font-size: 9.5px; font-weight: 600; letter-spacing: 0.1em; text-transform: uppercase; }
  .agent-tab:hover:not(:disabled) { color: var(--gold-hi); }
  .agent-tab.is-active { background: rgb(201 161 90 / 0.10); box-shadow: inset 0 0 0 1px rgb(201 161 90 / 0.35); color: var(--ink); }
  .agent-tab[data-agent="apollyon"].is-active { color: #f0c0ab; }
  .agent-tab[data-agent="whisperer"].is-active { color: var(--gold-hi); }
  .agent-tab[data-agent="guide"].is-active { color: #d3e5e1; }
  .analysis-btn { height: 32px; padding: 0 12px; border: 1px solid rgb(179 86 46 / 0.65); border-radius: 2px; background: transparent; color: #e6b59c; font-family: var(--mono); font-size: 9.5px; font-weight: 600; letter-spacing: 0.1em; text-transform: uppercase; }
  .analysis-btn:hover:not(:disabled) { border-color: var(--gold); background: rgb(179 86 46 / 0.18); color: #f7ebdc; }
  .composer { display: flex; align-items: flex-end; gap: 8px; padding: 9px 9px 9px 14px; border: 1px solid var(--line-2); border-radius: 3px; background: rgb(10 12 18 / 0.97); box-shadow: 0 14px 36px rgb(0 0 0 / 0.35); }
  .composer:focus-within { border-color: rgb(201 161 90 / 0.72); box-shadow: 0 0 0 2px rgb(201 161 90 / 0.16), 0 14px 36px rgb(0 0 0 / 0.35); }
  textarea { flex: 1; min-height: 26px; max-height: 160px; padding: 5px 0; background: transparent; border: 0; color: var(--ink); resize: none; font-size: 15px; line-height: 1.6; outline: none; }
  textarea::placeholder { color: var(--dim); font-style: italic; }
  .send-btn { flex: 0 0 auto; height: 40px; padding: 0 15px; border: 1px solid var(--gold); border-radius: 2px; background: var(--gold); color: #0a0805; font-family: var(--mono); font-size: 10px; font-weight: 600; letter-spacing: 0.14em; text-transform: uppercase; transition: background .2s, box-shadow .2s; }
  .send-btn:hover:not(:disabled) { background: var(--gold-hi); box-shadow: 0 0 24px rgb(201 161 90 / 0.26); }
  .stop-btn { flex: 0 0 auto; height: 40px; padding: 0 14px; border: 1px solid rgb(229 139 123 / 0.75); border-radius: 2px; background: rgb(126 30 42 / 0.28); color: #f3c8be; font-family: var(--mono); font-size: 10px; font-weight: 600; letter-spacing: 0.14em; text-transform: uppercase; transition: background .2s, border-color .2s; }
  .stop-btn:hover:not(:disabled) { background: rgb(126 30 42 / 0.48); border-color: var(--danger); }
  .stop-btn:disabled { opacity: .65; }
  .hint { text-align: center; font-family: var(--mono); font-size: 8.5px; letter-spacing: 0.02em; color: var(--dim); margin: 7px 0 0; }
  :focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }
  @media (max-width: 780px) {
    main { grid-template-columns: 1fr; grid-template-rows: auto minmax(0, 1fr); }
    aside { border-right: 0; border-bottom: 1px solid var(--line); padding: 12px 16px; display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
    aside h2, aside .voices, aside p:not(#storage-warning):not(#model-warning), #pdfroot { display: none; }
    aside button.primary { width: auto; padding: 0 16px; }
    #status, #research-counter { margin: 0; }
    .thread { padding: 18px 14px 12px; }
    .composer-wrap { padding: 9px 12px 10px; }
    .empty h2 { font-size: 30px; }
    .student { max-width: 92%; }
  }
</style>
</head>
<body>
  <div class="vault"></div>
  <div class="veil"></div>
  <div class="grain"></div>
  <header>
    <div class="logo">__SEAL__</div>
    <div>
      <h1 class="brand-name">ABYSSAI</h1>
      <div class="kicker">Whispers from the void</div>
    </div>
    <div class="stats" id="stats">no library yet</div>
  </header>
  <main>
    <aside>
      <h2>The library</h2>
      <p>One room, three voices: Professor Apollyon reads the psyche, Abyss Whisperer checks the record, and Abyss Guide appears only after a full psyche analysis is sealed.</p>
      <ul class="voices">
        <li class="voice-a"><strong>Professor Apollyon</strong>Analyst of the soul. Precise, calm, never cruel.</li>
        <li class="voice-w"><strong>Abyss Whisperer</strong>Research arm. Digs, cross-checks, returns clean signal.</li>
        <li class="voice-g"><strong>Abyss Guide</strong>The way out. One foothold at a time, after full analysis.</li>
      </ul>
      <p id="pdfroot"></p>
      <button class="upload-btn" id="upload" type="button" title="Upload any PDFs to the private shelf for Professor Apollyon to read">Upload PDFs</button>
      <button class="primary" id="process" type="button">Process library</button>
      <p id="status" role="status"></p>
      <p id="storage-warning" hidden></p>
      <p id="model-warning" hidden></p>
      <p id="research-counter"></p>
    </aside>
    <div class="desk">
      <div class="thread" id="thread" role="log" aria-live="polite">
        <div class="empty" id="empty">
          <div class="kicker">Private reading room · three voices</div>
          <h2>What is actually <em>happening?</em></h2>
          <p>Speak plainly. Choose a voice below, or type <code>/research &lt;topic&gt;</code> to send the research arm out. Use <strong>Full analysis</strong> when Professor Apollyon has enough of the pattern to read it whole — when he ends with <strong>Analysis Complete</strong>, the room switches automatically to Abyss Guide.</p>
        </div>
      </div>
      <div class="composer-wrap">
        <div class="composer-inner">
          <div class="agent-bar">
            <div class="agent-tabs" role="tablist" aria-label="Choose a voice">
              <button class="agent-tab is-active" type="button" role="tab" aria-selected="true" data-agent="apollyon">Apollyon</button>
              <button class="agent-tab" type="button" role="tab" aria-selected="false" data-agent="whisperer">Whisperer</button>
              <button class="agent-tab" type="button" role="tab" aria-selected="false" data-agent="guide" disabled title="Abyss Guide appears only after Professor Apollyon completes a full psyche analysis">✦ Guide</button>
            </div>
            <button class="analysis-btn" id="analysis-btn" type="button" title="Ask Professor Apollyon for a full psyche analysis. A completed analysis unlocks Abyss Guide.">Full analysis</button>
          </div>
          <form class="composer" id="form" autocomplete="off">
            <label class="sr-only" for="q" style="position:absolute;left:-9999px">Message</label>
            <textarea id="q" placeholder="Speak plainly. What is actually happening?" rows="1" enterkeyhint="send"></textarea>
            <button class="stop-btn" id="stop-btn" type="button" hidden title="Stop the current generation">Stop ■</button>
            <button class="send-btn" id="send-btn" type="submit" title="Send">Send ↵</button>
          </form>
          <p class="hint">Enter sends · Shift+Enter adds a line · Stop cancels the current request · Analysis Complete switches to Abyss Guide</p>
        </div>
      </div>
    </div>
  </main>
<script>
  const AGENT_META = {
    apollyon: { name: 'Professor Apollyon', role: 'Analyst of the soul', glyph: 'A', placeholder: 'Speak plainly. What is actually happening?' },
    whisperer: { name: 'Abyss Whisperer', role: 'Research arm', glyph: 'W', placeholder: 'What should the research arm dig into?' },
    guide: { name: 'Abyss Guide', role: 'The way out', glyph: 'G', placeholder: 'State where you are. One next foothold.' },
  };
  const thread = document.getElementById('thread');
  const empty = document.getElementById('empty');
  const statsEl = document.getElementById('stats');
  const statusEl = document.getElementById('status');
  const pdfroot = document.getElementById('pdfroot');
  const storageWarning = document.getElementById('storage-warning');
  const modelWarning = document.getElementById('model-warning');
  const researchCounter = document.getElementById('research-counter');
  const input = document.getElementById('q');
  const sendBtn = document.getElementById('send-btn');
  const stopBtn = document.getElementById('stop-btn');
  const uploadBtn = document.getElementById('upload');
  const processBtn = document.getElementById('process');
  const analysisBtn = document.getElementById('analysis-btn');
  const form = document.getElementById('form');
  const tabs = Array.from(document.querySelectorAll('.agent-tab'));

  let state = { agent: 'apollyon', busy: false, stopping: false, uploading: false, analyzing: false, analysisComplete: false, researchFilled: 0, researchTotal: 0 };

  function esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  }
  function scrollBottom() { thread.scrollTop = thread.scrollHeight; }
  function hideEmpty() { if (empty) empty.hidden = true; }

  function addStudent(text) {
    hideEmpty();
    const el = document.createElement('div');
    el.className = 'student';
    el.textContent = text;
    thread.appendChild(el);
    scrollBottom();
    return el;
  }

  function addBot(agent, text, { thinking = false, crisis = false } = {}) {
    hideEmpty();
    const meta = AGENT_META[agent] || AGENT_META.apollyon;
    const wrap = document.createElement('div');
    wrap.className = `bot agent-${agent}${thinking ? ' thinking' : ''}${crisis ? ' crisis' : ''}`;
    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.setAttribute('aria-hidden', 'true');
    avatar.textContent = meta.glyph;
    const inner = document.createElement('div');
    inner.className = 'bot-inner';
    const who = document.createElement('p');
    who.className = 'who';
    who.innerHTML = `${esc(meta.name)}<span>· ${esc(meta.role)}</span>`;
    const body = document.createElement('div');
    body.className = 'bot-text';
    body.textContent = text;
    inner.appendChild(who);
    inner.appendChild(body);
    wrap.appendChild(avatar);
    wrap.appendChild(inner);
    thread.appendChild(wrap);
    scrollBottom();
    return { wrap, body };
  }

  function setBubble(bubble, text, { crisis = false } = {}) {
    bubble.wrap.classList.remove('thinking');
    bubble.wrap.classList.toggle('crisis', crisis);
    bubble.body.textContent = text;
  }

  function updateUI() {
    tabs.forEach((tab) => {
      const agent = tab.dataset.agent;
      const active = agent === state.agent;
      tab.classList.toggle('is-active', active);
      tab.setAttribute('aria-selected', active ? 'true' : 'false');
      if (agent === 'guide') tab.disabled = !state.analysisComplete || state.busy;
      else tab.disabled = state.busy;
    });
    input.placeholder = AGENT_META[state.agent].placeholder;
    sendBtn.disabled = state.busy;
    stopBtn.hidden = !state.busy;
    stopBtn.disabled = state.stopping;
    stopBtn.textContent = state.stopping ? 'Stopping…' : 'Stop ■';
    analysisBtn.disabled = state.busy;
    analysisBtn.textContent = state.analyzing ? 'Analyzing…' : 'Full analysis';
    uploadBtn.disabled = state.busy || state.uploading;
    processBtn.disabled = state.busy || state.uploading;
  }

  function setAgent(agent) {
    if (!AGENT_META[agent]) return;
    if (agent === 'guide' && !state.analysisComplete) {
      showStatus('Abyss Guide is locked until Professor Apollyon completes a full psyche analysis.');
      return;
    }
    state.agent = agent;
    updateUI();
  }

  let statusTimer = null;
  function showStatus(text, hold = 2500) {
    statusEl.textContent = text || '';
    if (statusTimer) clearTimeout(statusTimer);
    if (text && hold) statusTimer = setTimeout(() => { statusEl.textContent = ''; }, hold);
  }

  function addUnlockBanner() {
    if (document.getElementById('unlock-banner')) return;
    const banner = document.createElement('div');
    banner.className = 'unlock';
    banner.id = 'unlock-banner';
    const copy = document.createElement('p');
    copy.innerHTML = 'The analysis is sealed. <strong>Abyss Guide</strong> can now name the next foothold.';
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = 'Ask Abyss Guide';
    button.addEventListener('click', () => { setAgent('guide'); input.focus(); });
    banner.appendChild(copy);
    banner.appendChild(button);
    thread.appendChild(banner);
    scrollBottom();
  }

  function unlockGuide({ auto = false } = {}) {
    state.analysisComplete = true;
    if (auto) state.agent = 'guide';
    updateUI();
    addUnlockBanner();
    if (auto) {
      showStatus('Analysis complete. Switched to Abyss Guide.', 4500);
      input.focus();
    }
  }

  async function stopGeneration() {
    if (!state.busy || state.stopping) return;
    state.stopping = true;
    updateUI();
    try {
      // The request may still be starting or fetching sources before the
      // model control exists, so keep asking until it is actually stopped.
      for (let attempt = 0; attempt < 50 && state.busy && state.stopping; attempt += 1) {
        const result = await window.pywebview.api.cancel();
        if (result && result.cancelled) return;
        await new Promise((resolve) => setTimeout(resolve, 100));
      }
      if (state.busy) {
        state.stopping = false;
        updateUI();
      }
    } catch (err) {
      state.stopping = false;
      updateUI();
      showStatus('Could not stop generation: ' + String(err), 4000);
    }
  }

  async function refresh() {
    const s = await window.pywebview.api.stats();
    statsEl.textContent = s.label;
    pdfroot.textContent = s.pdf_root;
    const warnings = [s.storage_warning, s.model_warning].filter(Boolean).join(' ');
    storageWarning.textContent = warnings;
    storageWarning.hidden = !warnings;
    state.researchFilled = s.research_filled ?? 0;
    state.researchTotal = s.research_total ?? 0;
    researchCounter.textContent = `Research slots: ${state.researchFilled}/${state.researchTotal} · research_0…research_${Math.max(0, state.researchTotal - 1)}`;
    if (s.analysis_complete && !state.analysisComplete) unlockGuide();
  }

  async function handleResearch(topic) {
    const t = String(topic || '').trim();
    if (!t) { addBot('whisperer', 'Usage: /research <topic>'); return; }
    if (state.busy) return;
    state.busy = true; state.stopping = false; updateUI();
    const studentEl = addStudent(`/research ${t}`);
    const bubble = addBot('whisperer', 'Abyss Whisperer is digging…', { thinking: true });
    showStatus('Researching…', 0);
    try {
      const api = window.pywebview.api;
      const fn = typeof api.start_research === 'function' ? api.start_research : api.startResearch;
      const result = await fn(t);
      if (result === 'Generation stopped.') {
        studentEl.remove();
        setBubble(bubble, 'Generation stopped.');
        showStatus('Research stopped.', 4000);
        await refresh();
        return;
      }
      setBubble(bubble, result, { crisis: /stopping the role-play/i.test(String(result)) });
      showStatus('Research complete');
      await refresh();
    } catch (err) {
      setBubble(bubble, 'Research failed: ' + String(err));
      showStatus('Research error');
    } finally {
      state.busy = false; state.stopping = false; updateUI(); input.focus();
    }
  }

  async function runAnalysis() {
    if (state.busy) return;
    if (!window.pywebview.api || typeof window.pywebview.api.run_analysis !== 'function') {
      addBot('apollyon', 'Analysis bridge is unavailable.');
      return;
    }
    const wasComplete = state.analysisComplete;
    state.busy = true; state.analyzing = true; state.stopping = false; updateUI();
    const bubble = addBot('apollyon', 'Professor Apollyon is writing the full analysis…', { thinking: true });
    try {
      const result = await window.pywebview.api.run_analysis();
      const reply = result && typeof result === 'object' ? result.response : String(result);
      const crisis = Boolean(result && result.status === 'crisis');
      if (result && result.status === 'cancelled') {
        setBubble(bubble, reply || 'Generation stopped.');
        showStatus('Analysis stopped.', 4000);
      } else if (result && result.status === 'empty') {
        bubble.wrap.remove();
        showStatus(reply || 'Speak with Professor Apollyon first.', 4000);
      } else {
        setBubble(bubble, reply, { crisis });
        if (result && result.status === 'ok' && result.analysis_complete) {
          if (!wasComplete) {
            unlockGuide({ auto: true });
            showStatus('Full analysis sealed. Switched to Abyss Guide.', 4500);
          } else {
            state.analysisComplete = true;
            updateUI();
            showStatus('Full analysis sealed. Abyss Guide is unlocked.', 4000);
          }
        } else if (result && result.status === 'crisis') {
          showStatus('Crisis resources returned. Abyss Guide was not unlocked.', 4500);
        } else if (result && result.status === 'model_error') {
          showStatus('Analysis was not completed — the model layer is unavailable.');
        }
      }
    } catch (err) {
      setBubble(bubble, 'Analysis failed: ' + String(err));
      showStatus('Analysis error');
    } finally {
      state.busy = false; state.analyzing = false; state.stopping = false; updateUI(); input.focus();
    }
  }

  async function submitText() {
    if (state.busy) return;
    let text = input.value.trim();
    if (!text) { input.focus(); return; }
    if (text === '/analysis') { input.value = ''; autoResize(); await runAnalysis(); return; }
    const researchMatch = text.match(/^\/research(?:\s+([\s\S]+))?$/i);
    if (researchMatch) {
      input.value = ''; autoResize();
      await handleResearch(researchMatch[1] || '');
      return;
    }
    const guideMatch = text.match(/^\/guide(?:\s+([\s\S]+))?$/i);
    if (guideMatch) {
      if (!state.analysisComplete) {
        showStatus('Abyss Guide is locked until Professor Apollyon completes a full psyche analysis.');
        return;
      }
      if (!guideMatch[1]) {
        state.agent = 'guide'; updateUI();
        showStatus('State where you are. One next foothold.', 3000);
        input.focus();
        return;
      }
      text = guideMatch[1];
      input.value = text;
      autoResize();
      state.agent = 'guide'; updateUI();
    }
    if (state.agent === 'whisperer') {
      input.value = ''; autoResize();
      await handleResearch(text);
      return;
    }
    if (state.agent === 'guide' && !state.analysisComplete) {
      showStatus('Abyss Guide is locked until Professor Apollyon completes a full psyche analysis.');
      return;
    }
    const agent = state.agent;
    input.value = '';
    autoResize();
    state.busy = true; state.stopping = false; updateUI();
    const studentEl = addStudent(text);
    const bubble = addBot(agent, `${AGENT_META[agent].name} is reading…`, { thinking: true });
    try {
      const api = window.pywebview.api;
      const reply = await api.consult(text, agent);
      let meta = null;
      try {
        if (typeof api.last_turn === 'function') meta = await api.last_turn();
      } catch (_err) { meta = null; }
      const wasCancelled = meta && meta.status === 'cancelled';
      if (wasCancelled || (!meta && reply === 'Generation stopped.')) {
        studentEl.remove();
        setBubble(bubble, 'Generation stopped.');
        if (!input.value.trim()) { input.value = text; autoResize(); }
        showStatus('Generation stopped. Draft restored.', 4000);
        await refresh();
        return;
      }
      setBubble(bubble, reply, { crisis: /stopping the role-play/i.test(String(reply)) });
      if (meta && meta.analysis_triggered && meta.analysis_complete) {
        unlockGuide({ auto: true });
      }
      await refresh();
    } catch (err) {
      setBubble(bubble, 'The room is silent: ' + String(err));
    } finally {
      state.busy = false; state.stopping = false; updateUI(); input.focus();
    }
  }

  function autoResize() {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 160) + 'px';
  }

  input.addEventListener('input', autoResize);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      submitText();
    }
  });
  form.addEventListener('submit', (e) => { e.preventDefault(); submitText(); });
  analysisBtn.addEventListener('click', runAnalysis);
  stopBtn.addEventListener('click', stopGeneration);
  tabs.forEach((tab) => tab.addEventListener('click', () => { if (!tab.disabled) setAgent(tab.dataset.agent); }));

  uploadBtn.addEventListener('click', async () => {
    if (state.busy || state.uploading) return;
    state.uploading = true; updateUI();
    showStatus('Choose PDFs to upload…', 0);
    try {
      const result = await window.pywebview.api.upload_pdfs();
      const message = result && typeof result === 'object'
        ? (result.message || result.error || 'Upload finished.')
        : String(result);
      showStatus(message, 5500);
      await refresh();
    } catch (err) {
      showStatus('Upload failed: ' + String(err), 4500);
    } finally {
      state.uploading = false; updateUI();
    }
  });

  processBtn.addEventListener('click', async () => {
    if (state.busy || state.uploading) return;
    showStatus('Indexing…', 0);
    try {
      showStatus(await window.pywebview.api.process(), 3000);
      await refresh();
    } catch (err) {
      showStatus(String(err), 4000);
    }
  });

  window.addEventListener('pywebviewready', async () => {
    updateUI();
    try {
      await refresh();
      addBot('apollyon', await window.pywebview.api.unwelcome());
    } catch (err) {
      addBot('apollyon', 'Startup error: ' + String(err));
    }
  });
</script>
</body></html>"""


class Bridge:
    """Python bridge for the desktop webview: three voices, gated Guide."""

    def __init__(self) -> None:
        self.meta, _ = load_prebuilt_index(INDEX_FILE)
        self.history: list[dict] = []          # Professor Apollyon's thread
        self.histories: dict[str, list[dict]] = {
            "apollyon": self.history,
            "whisperer": [],
            "guide": [],
        }
        self.analysis_text = ""
        self.analysis_complete = False
        self.storage = storage_status(ABYSS_ROOT, INDEX_FILE, PDF_ROOT)
        self.live = check_ollama_health()
        self.model_warning = model_guard_reason() if self.live else ""
        self.window = None
        self._control_lock = threading.Lock()
        self._active_control: GenerationControl | None = None
        self._last_turn: dict = {}

    # --- generation control -------------------------------------------------

    def _new_control(self) -> GenerationControl:
        control = GenerationControl()
        with self._control_lock:
            self._active_control = control
        return control

    def _clear_control(self, control: GenerationControl) -> None:
        with self._control_lock:
            if self._active_control is control:
                self._active_control = None

    def cancel(self) -> dict:
        """Stop the active Ollama request and let the waiting call unwind."""
        with self._control_lock:
            control = self._active_control
        if control is None:
            return {"status": "idle", "cancelled": False}
        control.cancel()
        return {"status": "cancelling", "cancelled": True}

    def _set_last(self, **info) -> None:
        self._last_turn = dict(info)

    def last_turn(self) -> dict:
        return dict(self._last_turn)

    # --- status -------------------------------------------------------------

    def stats(self) -> dict:
        n = len(self.meta)
        sources = {m.get("pdf_name") for m in self.meta}
        mode = OLLAMA_MODEL.split("/")[-1] if self.live else "library only"
        filled = sum(1 for v in research_slots.values() if v is not None)
        return {
            "label": f"{len(sources)} folios · {n} passages · {mode}",
            "pdf_root": str(PDF_ROOT),
            "read_only": self.storage["read_only"],
            "writable": self.storage["writable"],
            "storage_warning": self.storage["warning"],
            "model_warning": self.model_warning,
            "research_filled": filled,
            "research_total": RESEARCH_SLOTS,
            "agents": list(AGENTS),
            "analysis_complete": self.analysis_complete,
            "guide_locked": not self.analysis_complete,
            "busy": self._active_control is not None,
        }

    def unwelcome(self) -> str:
        return pick_unwelcome()

    # --- library ------------------------------------------------------------

    def process(self) -> str:
        self.storage = storage_status(ABYSS_ROOT, INDEX_FILE, PDF_ROOT)
        if not self.storage["writable"]:
            return self.storage["warning"]
        try:
            self.meta = process_pdfs(PDF_ROOT, INDEX_FILE)
        except Exception as exc:
            return str(exc)
        return f"Indexed {len(self.meta)} passages."

    def upload_pdfs(self) -> dict:
        """Pick any PDF(s) in a native dialog, save them privately, and index."""
        self.storage = storage_status(ABYSS_ROOT, INDEX_FILE, PDF_ROOT)
        if not self.storage["writable"]:
            return {
                "status": "read_only",
                "error": self.storage["warning"],
                "message": self.storage["warning"],
            }
        window = self.window
        if window is None:
            try:
                window = webview.windows[0] if webview.windows else None
            except Exception:
                window = None
        if window is None:
            message = "Upload dialog is unavailable."
            return {"status": "error", "error": message, "message": message}
        try:
            dialog_enum = getattr(webview, "FileDialog", None)
            dialog_type = dialog_enum.OPEN if dialog_enum is not None else getattr(webview, "OPEN_DIALOG", 10)
            PDF_ROOT.mkdir(parents=True, exist_ok=True)
            selected = window.create_file_dialog(
                dialog_type,
                directory=str(PDF_ROOT),
                allow_multiple=True,
                file_types=("PDF files (*.pdf;*.PDF)",),
            )
        except Exception as exc:
            message = f"Upload dialog failed: {exc}"
            return {"status": "error", "error": message, "message": message}
        if not selected:
            return {"status": "cancelled", "message": "No PDFs selected."}
        if isinstance(selected, (str, Path)):
            selected = [selected]

        uploaded: list[str] = []
        skipped: list[str] = []
        errors: list[dict] = []
        for item in selected:
            try:
                path, created = save_pdf_path(str(item), PDF_ROOT)
                (uploaded if created else skipped).append(path.name)
            except Exception as exc:
                errors.append({
                    "filename": Path(str(item)).name,
                    "error": str(exc),
                })
        if not uploaded and not skipped:
            message = errors[0]["error"] if errors else "No valid PDFs were uploaded."
            return {
                "status": "invalid_pdf",
                "error": message,
                "message": message,
                "errors": errors,
            }
        try:
            self.meta = process_pdfs(PDF_ROOT, INDEX_FILE)
        except Exception as exc:
            message = f"Upload saved, but indexing failed: {exc}"
            return {
                "status": "index_error",
                "error": message,
                "message": message,
                "uploaded": len(uploaded),
                "skipped": len(skipped),
                "uploaded_files": uploaded,
                "skipped_files": skipped,
                "errors": errors,
            }
        pdfs = len({m.get("pdf_name") for m in self.meta})
        parts = [f"Uploaded {len(uploaded)} PDF{'' if len(uploaded) == 1 else 's'}"]
        if skipped:
            parts.append(f"{len(skipped)} already on shelf")
        if errors:
            parts.append(f"{len(errors)} rejected")
        message = f"{', '.join(parts)} · indexed {pdfs} folios · {len(self.meta)} passages."
        return {
            "status": "uploaded",
            "message": message,
            "uploaded": len(uploaded),
            "skipped": len(skipped),
            "uploaded_files": uploaded,
            "skipped_files": skipped,
            "errors": errors,
            "pdfs_processed": pdfs,
            "chunks_created": len(self.meta),
        }

    # --- helpers ------------------------------------------------------------

    def _remember(self, agent: str, user: str, reply: str) -> None:
        history = self.histories.setdefault(agent, [])
        history.extend([
            {"role": "user", "content": user},
            {"role": "assistant", "content": reply},
        ])

    def _library_only(self, query: str, hits: list[dict]) -> str:
        if not hits:
            return (
                f"{OLLAMA_MODEL} is not answering, and the shelves are silent. "
                f"Run: ollama pull {OLLAMA_MODEL} - then Process library."
            )
        body = "\n\n".join(
            f"{i}. {h.get('pdf_name')}\n{h.get('text')}" for i, h in enumerate(hits[:4], 1)
        )
        return (
            f"{OLLAMA_MODEL} is sealed. The private library, at its word.\n\n"
            f"You asked: {query}\n\n{body}"
        )

    def _crisis_text(self) -> str:
        return crisis_reply()

    def _student_prompts(self) -> str:
        """All of the student's own prompts for Abyss Guide (no truncation)."""
        prompts: list[str] = []
        for message in self.history:
            if not isinstance(message, dict) or message.get("role") != "user":
                continue
            text = str(message.get("content") or "").strip()
            if not text or text.startswith("/"):
                continue
            if text in {"Give me a full psyche analysis.", FULL_ANALYSIS_INSTRUCTION}:
                continue
            prompts.append(text)
        return "\n\n---\n\n".join(prompts)

    # --- voices -------------------------------------------------------------

    def consult(self, query: str, agent: str | None = None) -> str:
        """One turn with the selected voice.

        Apollyon and Whisperer keep their own threads. Guide is gated: unless a
        full psyche analysis has been completed, the request is refused with the
        lock message instead of reaching the model.
        """
        query = (query or "").strip()
        agent = (agent or "apollyon").strip().lower()
        if not query:
            return "Ask something."
        if agent not in AGENTS:
            agent = "apollyon"

        crisis = screen_query(query)
        if crisis:
            self._remember(agent, query, crisis)
            self._set_last(
                status="crisis",
                agent=agent,
                response=crisis,
                analysis_complete=self.analysis_complete,
                analysis_triggered=False,
            )
            return crisis

        if agent == "guide":
            return self.guide(query).get("response", "")

        hits = search(self.meta, query, k=5)
        status = "ok"
        if self.live:
            control = self._new_control()
            try:
                reply = query_ollama(
                    query,
                    hits,
                    self.histories.get(agent, []),
                    agent=agent,
                    cancel_control=control,
                )
            except GenerationCancelled:
                self._set_last(
                    status="cancelled",
                    cancelled=True,
                    agent=agent,
                    response="Generation stopped.",
                    analysis_complete=self.analysis_complete,
                    analysis_triggered=False,
                )
                return "Generation stopped."
            except Exception as exc:
                reply = self._library_only(query, hits) + f"\n\n(Model failed: {exc})"
                status = "model_error"
            finally:
                self._clear_control(control)
        else:
            reply = self._library_only(query, hits)

        if status == "ok" and reply == crisis_reply():
            status = "crisis"
        elif (
            status == "ok"
            and agent == "apollyon"
            and analysis_marker_present(reply)
            and analysis_has_crisis_markers(reply)
        ):
            reply = crisis_reply()
            status = "crisis"

        triggered = bool(
            status == "ok"
            and agent == "apollyon"
            and analysis_marker_present(reply)
            and not analysis_has_crisis_markers(reply)
        )
        if triggered:
            self.analysis_text = reply
            self.analysis_complete = True

        self._remember(agent, query, reply)
        self._set_last(
            status=status,
            agent=agent,
            response=reply,
            analysis_complete=self.analysis_complete,
            analysis_triggered=triggered,
        )
        return reply

    def run_analysis(self) -> dict:
        """Professor Apollyon delivers the full psyche analysis; unlocks Guide."""
        user_queries = [
            str(m.get("content") or "")
            for m in self.history
            if m.get("role") == "user"
            and str(m.get("content") or "").strip() != "Give me a full psyche analysis."
        ]
        if not user_queries:
            return {
                "status": "empty",
                "analysis_complete": self.analysis_complete,
                "response": "Speak with Professor Apollyon first; there is nothing to analyze yet.",
            }

        # No cap: the analysis reads every prompt the student has given.
        corpus = "\n\n".join(user_queries)
        hits = search(self.meta, corpus, k=5)

        if analysis_has_crisis_markers(corpus):
            reply = crisis_reply()
            self._remember("apollyon", "Give me a full psyche analysis.", reply)
            self._set_last(
                status="crisis",
                agent="apollyon",
                response=reply,
                analysis_complete=self.analysis_complete,
                analysis_triggered=False,
            )
            return {
                "status": "crisis",
                "analysis_complete": self.analysis_complete,
                "response": reply,
            }

        if not self.live:
            reply = self._library_only(corpus, hits) + "\n\n(Analysis not completed; model offline.)"
            self._set_last(
                status="model_error",
                agent="apollyon",
                response=reply,
                analysis_complete=self.analysis_complete,
                analysis_triggered=False,
            )
            return {
                "status": "model_error",
                "analysis_complete": self.analysis_complete,
                "response": reply,
            }

        control = self._new_control()
        try:
            reply = query_ollama(
                FULL_ANALYSIS_INSTRUCTION,
                hits,
                self.history,
                agent="apollyon",
                cancel_control=control,
            )
        except GenerationCancelled:
            self._set_last(
                status="cancelled",
                cancelled=True,
                agent="apollyon",
                response="Generation stopped.",
                analysis_complete=self.analysis_complete,
                analysis_triggered=False,
            )
            return {
                "status": "cancelled",
                "cancelled": True,
                "analysis_complete": self.analysis_complete,
                "response": "Generation stopped.",
            }
        except Exception as exc:
            reply = self._library_only(corpus, hits) + f"\n\n(Model failed: {exc})"
            self._set_last(
                status="model_error",
                agent="apollyon",
                response=reply,
                analysis_complete=self.analysis_complete,
                analysis_triggered=False,
            )
            return {
                "status": "model_error",
                "analysis_complete": self.analysis_complete,
                "response": reply,
            }
        finally:
            self._clear_control(control)

        if reply == crisis_reply() or analysis_has_crisis_markers(reply):
            # Never unlock Guide from a crisis-marked analysis; deliver fixed
            # local resources instead.
            reply = crisis_reply()
            self._remember("apollyon", "Give me a full psyche analysis.", reply)
            self._set_last(
                status="crisis",
                agent="apollyon",
                response=reply,
                analysis_complete=self.analysis_complete,
                analysis_triggered=False,
            )
            return {
                "status": "crisis",
                "analysis_complete": self.analysis_complete,
                "response": reply,
            }

        if not analysis_marker_present(reply):
            reply = reply.rstrip() + f"\n\n{ANALYSIS_MARKER}"
        self.analysis_text = reply
        self.analysis_complete = True
        self._remember("apollyon", "Give me a full psyche analysis.", reply)
        self._set_last(
            status="ok",
            agent="apollyon",
            response=reply,
            analysis_complete=True,
            analysis_triggered=True,
        )
        return {
            "status": "ok",
            "analysis_complete": True,
            "analysis_triggered": True,
            "response": reply,
        }

    start_analysis = run_analysis

    def guide(self, query: str) -> dict:
        """Abyss Guide: locked until full analysis, crisis always short-circuits."""
        query = (query or "").strip() or "Show me the way out."
        if not self.analysis_complete or not self.analysis_text.strip():
            result = {
                "status": "locked",
                "locked": True,
                "response": (
                    "Abyss Guide appears only after Professor Apollyon has completed "
                    "a full psyche analysis."
                ),
            }
            self._set_last(agent="guide", **result)
            return result
        if screen_query(query) or analysis_has_crisis_markers(self.analysis_text):
            reply = crisis_reply()
            result = {"status": "crisis", "locked": False, "response": reply}
            self._set_last(agent="guide", **result)
            return result
        if not self.live:
            reply = "Abyss Guide is silent: the model layer is unavailable (offline)."
            result = {"status": "model_error", "locked": False, "response": reply}
            self._set_last(agent="guide", **result)
            return result
        control = self._new_control()
        try:
            reply = query_ollama(
                query,
                [],
                [],
                agent="guide",
                analysis=self.analysis_text,
                student_prompts=self._student_prompts(),
                cancel_control=control,
            )
        except GenerationCancelled:
            result = {
                "status": "cancelled",
                "cancelled": True,
                "locked": False,
                "response": "Generation stopped.",
            }
            self._set_last(agent="guide", **result)
            return result
        except Exception as exc:
            result = {
                "status": "model_error",
                "locked": False,
                "response": f"Abyss Guide is silent: the model layer is unavailable ({exc}).",
            }
            self._set_last(agent="guide", **result)
            return result
        finally:
            self._clear_control(control)
        status = "crisis" if reply == crisis_reply() else "ok"
        if status == "ok":
            self._remember("guide", query, reply)
        result = {"status": status, "locked": False, "response": reply}
        self._set_last(agent="guide", **result)
        return result

    # --- /research workflow -------------------------------------------------

    def _assign_research_slot(self, topic: str) -> int | None:
        global research_counter
        for i in range(RESEARCH_SLOTS):
            if research_slots.get(i) is None:
                research_slots[i] = topic
                research_counter = i
                return i
        return None

    def start_research(self, topic: str) -> str:
        """Run /research: Abyss Whisperer gathers sources and returns clean signal."""
        topic = (topic or "").strip()
        if not topic:
            return "Usage: /research <topic>"
        # Crisis messages short-circuit before slots, source fetching, or the model.
        crisis = screen_query(topic)
        if crisis:
            self._remember("whisperer", f"/research {topic}", crisis)
            self._set_last(
                status="crisis", agent="whisperer", response=crisis,
                analysis_complete=self.analysis_complete, analysis_triggered=False,
            )
            return crisis
        self.storage = storage_status(ABYSS_ROOT, INDEX_FILE, PDF_ROOT)
        if not self.storage["writable"]:
            return self.storage["warning"]
        slot = self._assign_research_slot(topic)
        if slot is None:
            return f"All {RESEARCH_SLOTS} research slots are occupied."

        control = self._new_control()
        try:
            # Step 1: gather sources (best effort; failures are non-fatal).
            sources: dict = {}
            try:
                if not control.cancelled:
                    sources = process_info_sources(topic, PDF_ROOT)
            except Exception as exc:
                print(f"Source fetch failed: {exc}")

            if control.cancelled:
                research_slots[slot] = None
                self._set_last(
                    status="cancelled", cancelled=True, agent="whisperer",
                    response="Generation stopped.",
                    analysis_complete=self.analysis_complete,
                    analysis_triggered=False,
                )
                return "Generation stopped."

            # Step 2: index local/fetched PDFs when present.
            try:
                if PDF_ROOT.exists() and any(PDF_ROOT.rglob("*.pdf")):
                    self.meta = process_pdfs(PDF_ROOT, INDEX_FILE)
                else:
                    self.meta, _ = load_prebuilt_index(INDEX_FILE)
            except Exception as exc:
                print(f"PDF indexing failed: {exc}")

            # Step 3: search for relevant passages.
            hits = search(self.meta, topic, k=5)

            # Step 4: Abyss Whisperer answers in its five-section shape.
            if self.live:
                try:
                    reply = query_ollama(
                        topic,
                        hits,
                        self.histories["whisperer"],
                        agent="whisperer",
                        cancel_control=control,
                    )
                except GenerationCancelled:
                    research_slots[slot] = None
                    self._set_last(
                        status="cancelled", cancelled=True, agent="whisperer",
                        response="Generation stopped.",
                        analysis_complete=self.analysis_complete,
                        analysis_triggered=False,
                    )
                    return "Generation stopped."
                except Exception as exc:
                    reply = self._library_only(topic, hits) + f"\n\n(Model failed: {exc})"
            else:
                reply = self._library_only(topic, hits)

            self._remember("whisperer", f"/research {topic}", reply)
            self._set_last(
                status="ok", agent="whisperer", response=reply,
                analysis_complete=self.analysis_complete, analysis_triggered=False,
            )

            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            return (
                f"[Research Slot {slot}] research_{slot} · Abyss Whisperer\n"
                f"Topic: {topic}\n"
                f"Fetched confidential sources: {len(sources)}\n"
                f"Indexed passages: {len(self.meta)}\n"
                f"Timestamp: {timestamp}\n\n{reply}"
            )
        finally:
            self._clear_control(control)

    # Backwards-compatible alias for older cached HTML that calls startResearch.
    startResearch = start_research


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    vault_path = root / "gui" / "public" / "vault.jpg"
    if vault_path.is_file():
        vault = "data:image/jpeg;base64," + base64.b64encode(vault_path.read_bytes()).decode("ascii")
        html = HTML.replace('url("__VAULT__")', f'url("{vault}")')
    else:
        html = HTML.replace('url("__VAULT__")', "none")
    html = html.replace("__SEAL__", SEAL_SVG)
    icon_path = root / "gui" / "public" / "TG_Group_PFP.png"
    icon = str(icon_path) if icon_path.is_file() else None
    bridge = Bridge()
    window = webview.create_window(
        "AbyssAI — Whispers From The Void",
        html=html,
        js_api=bridge,
        width=1180,
        height=760,
        min_size=(720, 560),
        background_color="#05060a",
    )
    bridge.window = window
    webview.start(icon=icon)


if __name__ == "__main__":
    main()
