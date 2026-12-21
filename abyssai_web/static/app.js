/* AbyssAI web room — front-end controller.
 * No external dependencies. All model text is rendered through a small,
 * escape-first markdown formatter; nothing from a reply is ever inserted as HTML.
 */
(() => {
  'use strict';

  const AGENT_META = {
    apollyon: {
      name: 'Professor Apollyon',
      role: 'Analyst of the soul',
      glyph: 'A',
      placeholder: 'Speak plainly. What is actually happening?',
    },
    whisperer: {
      name: 'Abyss Whisperer',
      role: 'Research arm',
      glyph: 'W',
      placeholder: 'What should the research arm dig into?',
    },
    guide: {
      name: 'Abyss Guide',
      role: 'The way out',
      glyph: 'G',
      placeholder: 'State where you are. One next foothold.',
    },
  };
  const STUDENT_META = { name: 'Student', role: 'You', glyph: 'S' };
  const DEFAULT_TITLE = 'New reading';
  const ANALYSIS_MARKER_LINE =
    '^[ \\t]*(?:[>*_`#-]+[ \\t]*)*(?:PSYCHE\\s+)?ANALYSIS\\s+COMPLETE(?:[ \\t]*[*_`]+)?[ \\t]*[.!]?[ \\t]*$';
  const ANALYSIS_MARKER_RE = new RegExp(ANALYSIS_MARKER_LINE, 'gmi');
  const ECHO_BLOCK_RE = /<\s*(?:student_question|student_response)\b[^>]*>[\s\S]*?<\s*\/\s*(?:student_question|student_response)\s*>/gi;
  const WRAPPER_TAG_RE = /<\/?\s*(?:source|private_notes|student_question|student_history|student_response|student_analysis|system|professor_analysis|guide_request)\b[^>]*>/gi;

  // The three voices are instructed to answer in fixed section shapes. Small
  // local models often drop the numbers or Markdown, leaving a bare label on
  // its own line; recognise those exact labels so they still read as headings.
  const SECTION_LABELS = {
    guide: [
      'Current position in the Abyss',
      'The next foothold',
      'Why this step and no other',
      'What the ground feels like after this step',
      'The step that becomes available only after this one is done',
    ],
    whisperer: [
      'What was asked',
      'What the open sources show',
      'What the quieter\\s*/\\s*technical sources show',
      'Contradictions or missing pieces',
      'Current best reading of the situation(?:\\s*\\(with confidence level\\))?',
    ],
    analysis: [
      'The presenting pattern',
      'What the pattern protects(?:\\s*\\([^)]*\\))?',
      'The defense and its cost',
      'The story being repeated',
      'The hidden strength(?:\\s*\\([^)]*\\))?',
      'The workable center(?:\\s*\\([^)]*\\))?',
      'The unfinished question(?:\\s*\\([^)]*\\))?',
    ],
  };

  function normalizeSections(text, key) {
    const labels = SECTION_LABELS[key];
    if (!labels) return text;
    const pattern = new RegExp(
      `^[ \\t]*(?:\\d+[.)][ \\t]*)?(?:\\*\\*)?(${labels.join('|')})(?:\\*\\*)?[ \\t]*:?[ \\t]*$`,
      'gmi',
    );
    return String(text).replace(pattern, (_match, label) => `### ${label.trim()}`);
  }

  const state = {
    token: sessionStorage.getItem('abyssai_token') || '',
    chats: [],
    activeChatId: null,
    activeChat: null,
    agent: 'apollyon',
    retentionDays: 13,
    busy: false,
    stopping: false,
    analyzing: false,
    processing: false,
    uploading: false,
    health: null,
    authenticated: false,
  };

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  // --- Small DOM + format helpers -----------------------------------------

  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === 'class') node.className = value;
      else if (key === 'text') node.textContent = String(value);
      else if (key === 'dataset') Object.assign(node.dataset, value);
      else if (key === 'html') node.innerHTML = value;
      else if (key.startsWith('on') && typeof value === 'function') {
        node.addEventListener(key.slice(2).toLowerCase(), value);
      } else {
        node.setAttribute(key, value === true ? '' : String(value));
      }
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child.nodeType ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  const clockFmt = new Intl.DateTimeFormat(undefined, { hour: '2-digit', minute: '2-digit' });
  const dayFmt = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' });
  const stampFmt = new Intl.DateTimeFormat(undefined, {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
  });

  function parseDate(value) {
    if (!value) return null;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? null : date;
  }
  function fmtClock(value) { const d = parseDate(value); return d ? clockFmt.format(d) : '—'; }
  function fmtDay(value) { const d = parseDate(value); return d ? dayFmt.format(d) : '—'; }
  function fmtStamp(value) { const d = parseDate(value); return d ? stampFmt.format(d) : '—'; }

  // --- Markdown (escape first, then structure) ----------------------------

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[ch]));
  }

  function inlineMarkdown(raw) {
    let text = escapeHtml(raw);
    const codes = [];
    text = text.replace(/`([^`\n]+)`/g, (_m, code) => {
      codes.push(code);
      return `\u0000${codes.length - 1}\u0000`;
    });
    text = text.replace(/\*\*([^*]+?)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__([^_]+?)__/g, '<strong>$1</strong>');
    text = text.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, '$1<em>$2</em>');
    text = text.replace(
      /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>',
    );
    text = text.replace(/\u0000(\d+)\u0000/g, (_m, index) => `<code>${codes[Number(index)]}</code>`);
    return text;
  }

  function renderMarkdown(raw) {
    const lines = String(raw ?? '').replace(/\r\n?/g, '\n').split('\n');
    let html = '';
    let para = [];
    let list = null;
    let quote = [];
    let code = null;

    const flushPara = () => {
      if (!para.length) return;
      html += `<p>${inlineMarkdown(para.join(' '))}</p>`;
      para = [];
    };
    const flushList = () => {
      if (!list) return;
      const tag = list.type;
      const start = tag === 'ol' && list.start !== 1 ? ` start="${list.start}"` : '';
      html += `<${tag}${start}>${list.items.map((item) => `<li>${inlineMarkdown(item)}</li>`).join('')}</${tag}>`;
      list = null;
    };
    const flushQuote = () => {
      if (!quote.length) return;
      html += `<blockquote><p>${inlineMarkdown(quote.join(' '))}</p></blockquote>`;
      quote = [];
    };
    const flushAll = () => { flushPara(); flushList(); flushQuote(); };

    for (const line of lines) {
      const trimmed = line.trim();

      if (code !== null) {
        if (/^```/.test(trimmed)) {
          html += `<pre><code>${escapeHtml(code.join('\n'))}</code></pre>`;
          code = null;
        } else {
          code.push(line);
        }
        continue;
      }
      if (/^```/.test(trimmed)) {
        flushAll();
        code = [];
        continue;
      }
      if (!trimmed) {
        flushAll();
        continue;
      }

      const heading = trimmed.match(/^(#{1,4})\s+(.+)$/);
      if (heading) {
        flushAll();
        const level = heading[1].length;
        html += `<h${level}>${inlineMarkdown(heading[2])}</h${level}>`;
        continue;
      }
      if (/^(?:-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
        flushAll();
        html += '<hr>';
        continue;
      }
      const quoteMatch = trimmed.match(/^>\s?(.*)$/);
      if (quoteMatch) {
        flushPara();
        flushList();
        quote.push(quoteMatch[1]);
        continue;
      }
      const ordered = trimmed.match(/^(\d+)[.)]\s+(.+)$/);
      if (ordered) {
        flushPara();
        flushQuote();
        if (!list || list.type !== 'ol') {
          flushList();
          list = { type: 'ol', start: Number.parseInt(ordered[1], 10) || 1, items: [] };
        }
        list.items.push(ordered[2]);
        continue;
      }
      const bullet = trimmed.match(/^[-*•]\s+(.+)$/);
      if (bullet) {
        flushPara();
        flushQuote();
        if (!list || list.type !== 'ul') {
          flushList();
          list = { type: 'ul', items: [] };
        }
        list.items.push(bullet[1]);
        continue;
      }

      flushList();
      if (quote.length) {
        quote.push(trimmed);
      } else {
        para.push(trimmed);
      }
    }

    if (code !== null) html += `<pre><code>${escapeHtml(code.join('\n'))}</code></pre>`;
    flushAll();
    return html;
  }

  // --- API -----------------------------------------------------------------

  class ApiError extends Error {
    constructor(message, status = 0, data = {}) {
      super(message);
      this.name = 'ApiError';
      this.status = status;
      this.data = data || {};
    }
  }

  async function api(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (state.token) headers.set('X-AbyssAI-Token', state.token);
    let body = options.body;
    if (body !== undefined && body !== null && typeof body !== 'string' && !(body instanceof FormData)) {
      headers.set('Content-Type', 'application/json');
      body = JSON.stringify(body);
    }
    let response;
    try {
      response = await fetch(path, {
        method: options.method || 'GET',
        headers,
        body,
        cache: 'no-store',
      });
    } catch (_err) {
      throw new ApiError('Cannot reach the local AbyssAI server.', 0, {});
    }
    let data = null;
    const type = response.headers.get('Content-Type') || '';
    if (type.includes('application/json')) {
      try { data = await response.json(); } catch (_err) { data = null; }
    }
    if (!response.ok) {
      const message = (data && (data.error || data.message)) || `Request failed (${response.status})`;
      throw new ApiError(message, response.status, data || {});
    }
    return { response, data };
  }

  async function apiRaw(path) {
    const headers = new Headers();
    if (state.token) headers.set('X-AbyssAI-Token', state.token);
    let response;
    try {
      response = await fetch(path, { headers, cache: 'no-store' });
    } catch (_err) {
      throw new ApiError('Cannot reach the local AbyssAI server.', 0, {});
    }
    if (!response.ok) {
      let data = null;
      try { data = await response.json(); } catch (_err) { data = null; }
      throw new ApiError((data && data.error) || `Request failed (${response.status})`, response.status, data || {});
    }
    return response;
  }

  // --- Toasts, auth, sidebar ----------------------------------------------

  function toast(message, kind = '') {
    const stack = $('#toast-stack');
    const node = el('div', {
      class: `toast${kind ? ` is-${kind}` : ''}`,
      role: kind === 'error' ? 'alert' : 'status',
      text: String(message || ''),
    });
    stack.append(node);
    while (stack.children.length > 3) stack.firstElementChild.remove();
    window.setTimeout(() => node.remove(), 4400);
  }

  function showAuth(message = '') {
    $('#auth-msg').textContent = message;
    $('#auth-overlay').hidden = false;
    window.setTimeout(() => $('#promo-input').focus(), 30);
  }

  function hideAuth() {
    $('#auth-overlay').hidden = true;
    $('#auth-msg').textContent = '';
  }

  function handleAuthError(error) {
    if (error && error.status === 401) {
      state.authenticated = false;
      state.token = '';
      sessionStorage.removeItem('abyssai_token');
      showAuth('Your session ended. Enter the promo code again.');
      return true;
    }
    return false;
  }

  function openSidebar() {
    $('#sidebar').classList.add('is-open');
    $('#sidebar-scrim').hidden = false;
    $('#menu-btn').setAttribute('aria-expanded', 'true');
  }

  function closeSidebar() {
    $('#sidebar').classList.remove('is-open');
    $('#sidebar-scrim').hidden = true;
    $('#menu-btn').setAttribute('aria-expanded', 'false');
  }

  // --- Header / sidebar rendering -----------------------------------------

  function updateRetentionLabels() {
    const days = state.retentionDays || 13;
    const chip = $('.retention-chip');
    if (chip) chip.textContent = `${days} days local`;
    const note = $('.history-note');
    if (note) note.textContent = `Every chat stays on this machine, sorted by last activity. Each expires ${days} days after it was created.`;
    const foot = $('.empty-foot');
    if (foot) foot.textContent = `Nothing leaves this machine. Chats are stored locally, expire after ${days} days, and can be exported to Markdown or PDF.`;
  }

  function isGuideUnlocked() {
    const chat = state.activeChat;
    return Boolean(chat && chat.analysis_complete && String(chat.analysis_text || '').trim());
  }

  function hasActiveMessages() {
    return Boolean(state.activeChat && (state.activeChat.messages || []).length);
  }

  function updateExportButtons() {
    const disabled = state.busy || !hasActiveMessages();
    $('#export-md-btn').disabled = disabled;
    $('#export-pdf-btn').disabled = disabled;
  }

  function renderHeader() {
    const chat = state.activeChat;
    const title = chat ? (chat.title || DEFAULT_TITLE) : DEFAULT_TITLE;
    $('#chat-title').textContent = title;
    document.title = chat ? `${title} · ABYSSAI` : 'ABYSSAI — Whispers From The Void';
    let sub = 'Local room · nothing recorded yet';
    if (chat) {
      const count = (chat.messages || []).length;
      sub = [
        `Local · ${count} message${count === 1 ? '' : 's'}`,
        `updated ${fmtStamp(chat.updated_at)}`,
        `expires ${fmtStamp(chat.expires_at)} (${state.retentionDays}-day retention)`,
      ].join(' · ');
    }
    $('#chat-sub').textContent = sub;
    updateExportButtons();
  }

  function renderChatList() {
    const list = $('#chat-list');
    list.replaceChildren();
    if (!state.chats.length) {
      list.hidden = true;
      $('#history-empty').hidden = false;
      return;
    }
    list.hidden = false;
    $('#history-empty').hidden = true;

    for (const chat of state.chats) {
      const active = chat.id === state.activeChatId;
      const title = chat.title || DEFAULT_TITLE;
      const count = Number(chat.message_count || 0);
      const hasMessages = count > 0;

      const openBtn = el('button', {
        class: 'chat-open',
        type: 'button',
        'data-open': chat.id,
        'aria-current': active ? 'true' : null,
        title,
      });
      openBtn.append(el('span', { class: 'chat-open-title', text: title }));

      const meta = el('span', { class: 'chat-open-meta' });
      meta.append(
        el('span', { text: `Updated ${fmtClock(chat.updated_at)}` }),
        el('span', { class: 'dot', text: '·' }),
        el('span', { text: `Expires ${fmtDay(chat.expires_at)}` }),
        el('span', { class: 'dot', text: '·' }),
        el('span', { text: `${count} msg${count === 1 ? '' : 's'}` }),
      );
      openBtn.append(meta);
      openBtn.append(el('span', {
        class: 'chat-open-preview',
        text: chat.preview ? String(chat.preview) : 'Open this chat',
      }));

      const actions = el('div', { class: 'chat-row-actions' });
      actions.append(
        el('button', {
          class: 'row-export', type: 'button', 'data-export': 'md', 'data-id': chat.id,
          title: 'Export Markdown', 'aria-label': `Export ${title} as Markdown`,
          disabled: !hasMessages, text: 'MD',
        }),
        el('button', {
          class: 'row-export', type: 'button', 'data-export': 'pdf', 'data-id': chat.id,
          title: 'Export PDF', 'aria-label': `Export ${title} as PDF`,
          disabled: !hasMessages, text: 'PDF',
        }),
        el('button', {
          class: 'row-export row-delete', type: 'button', 'data-delete': chat.id,
          title: 'Delete chat', 'aria-label': `Delete ${title}`, text: '×',
        }),
      );

      list.append(el('li', {
        class: `chat-row${active ? ' is-active' : ''}`,
        dataset: { id: chat.id },
      }, openBtn, actions));
    }
  }

  // --- Messages ------------------------------------------------------------

  function cleanDisplayText(raw) {
    return String(raw ?? '')
      .replace(ECHO_BLOCK_RE, '')
      .replace(WRAPPER_TAG_RE, '')
      .trim();
  }

  function isAnalysisMessage(message) {
    // The server marks a completed analysis only when it was safe to unlock
    // Guide (never for crisis-marked output); legacy chats are backfilled with
    // the same kind on load.
    return Boolean(message && message.role !== 'user' && message.kind === 'analysis');
  }

  function renderBodyHtml(message) {
    let text = cleanDisplayText(message.content);
    const analysis = isAnalysisMessage(message);
    if (analysis) text = text.replace(ANALYSIS_MARKER_RE, '').trim();
    let sectionKey = null;
    if (analysis) sectionKey = 'analysis';
    else if (message.agent === 'guide' || message.agent === 'whisperer') sectionKey = message.agent;
    if (sectionKey) text = normalizeSections(text, sectionKey);
    if (!text.trim()) return '<p><em>(empty)</em></p>';
    return renderMarkdown(text);
  }

  function buildMessageEl(message) {
    const isUser = message.role === 'user';
    if (isUser) {
      const body = el('div', { class: 'msg-body' });
      body.innerHTML = renderBodyHtml(message);
      return el('div', { class: 'msg msg-user' }, body);
    }

    const agentKey = AGENT_META[message.agent] ? message.agent : 'apollyon';
    const meta = AGENT_META[agentKey];
    const metaRow = el('div', { class: 'msg-meta' });
    metaRow.append(
      el('span', { class: 'msg-agent', text: meta.name }),
      el('span', { class: 'msg-role', text: `· ${meta.role}` }),
    );
    if (message.slot_name) metaRow.append(el('span', { class: 'msg-slot', text: message.slot_name }));
    metaRow.append(el('span', { class: 'msg-time', text: fmtStamp(message.ts) }));

    const content = el('div', { class: 'msg-content' });
    content.innerHTML = renderBodyHtml(message);

    const body = el('div', { class: 'msg-body' }, metaRow, content);
    if (isAnalysisMessage(message)) {
      body.append(el('div', {
        class: 'analysis-seal',
        text: 'Psyche analysis complete — Abyss Guide unlocked',
      }));
    }

    return el('div', {
      class: `msg msg-assistant agent-${agentKey}${message.kind === 'crisis' ? ' msg-crisis' : ''}`,
    }, el('div', { class: 'msg-avatar', 'aria-hidden': 'true', text: meta.glyph }), body);
  }

  function buildUnlockBanner() {
    const copy = el('p');
    copy.append(
      'The analysis is sealed. ',
      el('strong', { text: 'Abyss Guide' }),
      ' can now name the next foothold.',
    );
    const button = el('button', {
      class: 'btn-guide', type: 'button', 'data-action': 'focus-guide', text: 'Ask Abyss Guide',
    });
    return el('div', { class: 'guide-unlock' }, copy, button);
  }

  function buildPendingUser(text) {
    const body = el('div', { class: 'msg-body' });
    body.innerHTML = renderMarkdown(text);
    return el('div', { class: 'msg msg-user' }, body);
  }

  function buildThinking(agent, label) {
    const meta = AGENT_META[agent] || AGENT_META.apollyon;
    const dots = el('span', { class: 'thinking-dots', 'aria-hidden': 'true' },
      el('span'), el('span'), el('span'));
    const content = el('div', { class: 'msg-content' },
      dots, el('span', { text: label || `${meta.name} is reading…` }));
    return el('div', {
      class: `msg msg-assistant agent-${agent} msg-thinking`, role: 'status',
    },
    el('div', { class: 'msg-avatar', 'aria-hidden': 'true', text: meta.glyph }),
    el('div', { class: 'msg-body' }, content));
  }

  function scrollToBottom() {
    const scroller = $('#chat-scroll');
    window.requestAnimationFrame(() => { scroller.scrollTop = scroller.scrollHeight; });
  }

  function renderMessages(chat) {
    const wrap = $('#messages');
    wrap.replaceChildren();
    const messages = chat.messages || [];
    let lastAnalysis = -1;
    messages.forEach((message, index) => {
      if (isAnalysisMessage(message)) lastAnalysis = index;
    });
    messages.forEach((message, index) => {
      wrap.append(buildMessageEl(message));
      if (index === lastAnalysis && chat.analysis_complete) wrap.append(buildUnlockBanner());
    });
  }

  function renderActiveChat() {
    renderHeader();
    const chat = state.activeChat;
    const hasMessages = Boolean(chat && (chat.messages || []).length);
    $('#empty-state').hidden = hasMessages;
    $('#messages').hidden = !hasMessages;
    if (hasMessages) {
      renderMessages(chat);
      scrollToBottom();
    } else {
      $('#messages').replaceChildren();
    }
    updateAgentUI();
  }

  // --- Composer state ------------------------------------------------------

  function updateAgentUI() {
    const unlocked = isGuideUnlocked();
    if (state.agent === 'guide' && !unlocked) state.agent = 'apollyon';

    for (const tab of $$('.agent-tab')) {
      const agent = tab.dataset.agent;
      const active = agent === state.agent;
      tab.classList.toggle('is-active', active);
      tab.setAttribute('aria-selected', active ? 'true' : 'false');
      if (agent === 'guide') {
        tab.disabled = !unlocked || state.busy;
        tab.classList.toggle('is-unlocked', unlocked);
        tab.title = unlocked
          ? 'Abyss Guide — one foothold at a time'
          : 'Abyss Guide appears only after a full psyche analysis is complete';
      } else {
        tab.disabled = state.busy;
      }
    }

    const meta = AGENT_META[state.agent] || AGENT_META.apollyon;
    const input = $('#composer-input');
    input.placeholder = meta.placeholder;
    input.setAttribute('aria-busy', state.busy ? 'true' : 'false');

    const guideStatus = $('#guide-card-status');
    if (guideStatus) {
      guideStatus.classList.toggle('is-unlocked', unlocked);
      guideStatus.textContent = unlocked
        ? 'Unlocked · ask for the next foothold'
        : 'Locked · full analysis required';
    }
    const guideCardBtn = $('#guide-card-btn');
    if (guideCardBtn) guideCardBtn.hidden = !unlocked;

    const analysisBtn = $('#analysis-btn');
    analysisBtn.textContent = state.analyzing ? 'Analyzing…' : 'Full analysis';
    analysisBtn.disabled = state.busy;
    analysisBtn.setAttribute('aria-busy', state.analyzing ? 'true' : 'false');

    $('#send-btn').disabled = state.busy;
    const stopBtn = $('#stop-btn');
    if (stopBtn) {
      stopBtn.hidden = !state.busy;
      stopBtn.disabled = state.stopping;
      stopBtn.textContent = state.stopping ? 'Stopping…' : 'Stop';
      stopBtn.setAttribute('aria-busy', state.stopping ? 'true' : 'false');
    }
    $('#new-chat-btn').disabled = state.busy;
    updateExportButtons();
    updateLibraryButton();
  }

  function updateLibraryButton() {
    const readOnly = Boolean(state.health && (state.health.read_only || state.health.writable === false));
    const disabled = state.processing || state.uploading || state.busy || readOnly;
    const button = $('#process-btn');
    if (button) {
      button.disabled = disabled;
      const title = button.querySelector('.lib-title');
      const sub = button.querySelector('.lib-sub');
      if (title) title.textContent = state.processing ? 'Processing…' : 'Process library';
      if (sub) sub.textContent = state.processing ? 'Reading and indexing PDFs' : 'Index the PDF shelf';
    }
    const uploadBtn = $('#upload-btn');
    if (uploadBtn) {
      uploadBtn.disabled = disabled;
      const title = uploadBtn.querySelector('.lib-title');
      const sub = uploadBtn.querySelector('.lib-sub');
      if (title) title.textContent = state.uploading ? 'Uploading…' : 'Upload PDFs';
      if (sub) sub.textContent = state.uploading ? 'Saving and indexing PDFs' : 'Add any PDF to the shelf';
    }
  }

  function setBusy(busy) {
    state.busy = busy;
    if (!busy) state.stopping = false;
    updateAgentUI();
  }

  async function stopGeneration() {
    if (!state.busy || state.stopping) return;
    state.stopping = true;
    updateAgentUI();
    try {
      // The request may still be creating its chat or reaching the model
      // handler on the server, so retry while idle until it is truly stopped.
      for (let attempt = 0; attempt < 50 && state.busy && state.stopping; attempt += 1) {
        const { data } = await api('/cancel', { method: 'POST', body: {} });
        if (data && data.cancelled) return;
        await new Promise((resolve) => window.setTimeout(resolve, 100));
      }
      if (state.busy) {
        state.stopping = false;
        updateAgentUI();
      }
    } catch (error) {
      if (!handleAuthError(error)) {
        toast(error.message || 'Could not stop the generation.', 'error');
      }
      state.stopping = false;
      updateAgentUI();
    }
  }

  function setAgent(agent) {
    if (!AGENT_META[agent]) return;
    if (agent === 'guide' && !isGuideUnlocked()) {
      toast('Abyss Guide appears only after Professor Apollyon completes a full psyche analysis.', 'error');
      return;
    }
    state.agent = agent;
    updateAgentUI();
  }

  function autoResize() {
    const input = $('#composer-input');
    input.style.height = 'auto';
    input.style.height = `${Math.min(input.scrollHeight, 170)}px`;
  }

  function focusComposer() {
    const input = $('#composer-input');
    input.focus();
    input.setSelectionRange(input.value.length, input.value.length);
  }

  // --- Health / library ----------------------------------------------------

  function renderHealth() {
    const health = state.health;
    const dot = $('#status-dot');
    const label = $('#foot-status-text');
    const banner = $('#warning-banner');
    if (!health) {
      dot.dataset.state = 'blocked';
      label.textContent = 'Local server unreachable';
      banner.hidden = true;
      banner.textContent = '';
      updateLibraryButton();
      return;
    }

    const warnings = [];
    let dotState = 'ok';
    let text;
    if (health.model_blocked) {
      dotState = 'warn';
      text = `Model blocked · ${health.model}`;
      warnings.push('Model blocked by the memory guard. Close other heavy apps, then retry.');
    } else if (!health.ollama) {
      dotState = 'warn';
      text = `Model offline · ${health.model}`;
      warnings.push('Ollama is offline. Start it and make sure the active model is pulled.');
    } else {
      text = `Model online · ${health.model}`;
    }
    if (health.read_only || health.writable === false) {
      dotState = 'readonly';
      text = `Read-only · ${text}`;
      warnings.push('Read-only mode: library processing and research are disabled.');
    }
    dot.dataset.state = dotState;
    label.textContent = text;
    dot.title = text;

    if (warnings.length) {
      banner.textContent = warnings.join(' ');
      banner.hidden = false;
    } else {
      banner.textContent = '';
      banner.hidden = true;
    }
    updateLibraryButton();
  }

  async function refreshHealth() {
    try {
      const response = await fetch('/health', { cache: 'no-store' });
      if (!response.ok) throw new Error('health failed');
      state.health = await response.json();
    } catch (_err) {
      state.health = null;
    }
    renderHealth();
  }

  function setLibraryStatus(text, className = '') {
    const node = $('#library-status');
    node.textContent = text || '';
    node.classList.toggle('is-ok', className === 'is-ok');
    node.classList.toggle('is-error', className === 'is-error');
  }

  async function processLibrary() {
    if (state.processing || state.uploading || state.busy) return;
    if (state.health && (state.health.read_only || state.health.writable === false)) {
      toast('Read-only mode: the library cannot be modified.', 'error');
      return;
    }
    state.processing = true;
    updateLibraryButton();
    setLibraryStatus('Reading PDFs and rebuilding the index…');
    try {
      const { data } = await api('/process-pdf', { method: 'POST' });
      const pdfs = Number(data.pdfs_processed || 0);
      const chunks = Number(data.chunks_created || 0);
      setLibraryStatus(
        `Indexed ${pdfs} PDF${pdfs === 1 ? '' : 's'} · ${chunks} chunk${chunks === 1 ? '' : 's'}`,
        'is-ok',
      );
      toast('Library processed.', 'ok');
      await refreshHealth();
    } catch (error) {
      if (handleAuthError(error)) return;
      setLibraryStatus(error.message || 'Library processing failed.', 'is-error');
      if (error.status === 503) refreshHealth();
    } finally {
      state.processing = false;
      updateLibraryButton();
    }
  }

  async function uploadPdfs(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length || state.processing || state.uploading || state.busy) return;
    if (state.health && (state.health.read_only || state.health.writable === false)) {
      toast('Read-only mode: the library cannot be modified.', 'error');
      return;
    }
    state.uploading = true;
    updateLibraryButton();
    setLibraryStatus(`Uploading ${files.length} PDF${files.length === 1 ? '' : 's'}…`);
    const form = new FormData();
    for (const file of files) form.append('files', file, file.name);
    try {
      const { data } = await api('/upload-pdf', { method: 'POST', body: form });
      const uploaded = Number(data.uploaded || 0);
      const skipped = Number(data.skipped || 0);
      const pdfs = Number(data.pdfs_processed || 0);
      const chunks = Number(data.chunks_created || 0);
      const errors = Array.isArray(data.errors) ? data.errors : [];
      const parts = [];
      if (uploaded) parts.push(`${uploaded} uploaded`);
      if (skipped) parts.push(`${skipped} already on shelf`);
      if (errors.length) parts.push(`${errors.length} rejected`);
      parts.push(`indexed ${pdfs} PDF${pdfs === 1 ? '' : 's'} · ${chunks} chunk${chunks === 1 ? '' : 's'}`);
      setLibraryStatus(parts.join(' · '), 'is-ok');
      toast(errors.length ? `Uploaded with ${errors.length} rejected file${errors.length === 1 ? '' : 's'}.` : 'PDF upload complete.', errors.length ? '' : 'ok');
      await refreshHealth();
    } catch (error) {
      if (handleAuthError(error)) return;
      setLibraryStatus(error.message || 'PDF upload failed.', 'is-error');
      toast(error.message || 'PDF upload failed.', 'error');
      if (error.status === 503) refreshHealth();
    } finally {
      state.uploading = false;
      updateLibraryButton();
    }
  }

  // --- Chat lifecycle ------------------------------------------------------

  async function refreshChats() {
    const { data } = await api('/chats');
    state.chats = Array.isArray(data.chats) ? data.chats : [];
    if (data.retention_days) {
      state.retentionDays = Number(data.retention_days) || state.retentionDays;
      updateRetentionLabels();
    }
    renderChatList();
  }

  function resetActiveChat() {
    state.activeChatId = null;
    state.activeChat = null;
    if (state.agent === 'guide') state.agent = 'apollyon';
    renderActiveChat();
  }

  function startNewChat({ focus = true } = {}) {
    if (state.busy) {
      toast('Wait for the current reply to finish.', 'error');
      return;
    }
    state.activeChatId = null;
    state.activeChat = null;
    state.agent = 'apollyon';
    renderChatList();
    renderActiveChat();
    closeSidebar();
    if (focus) focusComposer();
  }

  async function openChat(chatId, { autoGuide = false } = {}) {
    if (state.busy) {
      toast('Wait for the current reply to finish.', 'error');
      return;
    }
    try {
      const { data } = await api(`/chats/${encodeURIComponent(chatId)}`);
      state.activeChatId = data.chat.id;
      state.activeChat = data.chat;
      if (data.retention_days) {
        state.retentionDays = Number(data.retention_days) || state.retentionDays;
        updateRetentionLabels();
      }
      if (autoGuide && isGuideUnlocked()) state.agent = 'guide';
      renderChatList();
      renderActiveChat();
      closeSidebar();
    } catch (error) {
      if (handleAuthError(error)) return;
      if (error.status === 404) {
        toast('That chat expired or was removed.', 'error');
        if (state.activeChatId === chatId) resetActiveChat();
        refreshChats().catch(() => {});
      } else {
        toast(error.message || 'Could not open chat.', 'error');
      }
    }
  }

  function restoreInput(text) {
    const input = $('#composer-input');
    input.value = text;
    autoResize();
    input.focus();
  }

  async function sendMessage() {
    if (state.busy) return;
    if (!state.authenticated) {
      showAuth();
      return;
    }
    const input = $('#composer-input');
    const text = input.value.trim();
    if (!text) {
      input.focus();
      return;
    }
    const agent = state.agent;
    if (agent === 'guide' && !isGuideUnlocked()) {
      setAgent('apollyon');
      toast('Abyss Guide is locked until Professor Apollyon completes a full analysis.', 'error');
      return;
    }

    input.value = '';
    autoResize();
    state.stopping = false;
    setBusy(true);

    try {
      let chat = state.activeChat;
      if (!chat) {
        const { data } = await api('/chats', { method: 'POST', body: {} });
        state.activeChatId = data.chat.id;
        state.activeChat = data.chat;
        if (data.retention_days) {
          state.retentionDays = Number(data.retention_days) || state.retentionDays;
          updateRetentionLabels();
        }
        chat = data.chat;
        renderHeader();
        renderChatList();
      }

      const wasUnlocked = Boolean(chat.analysis_complete && String(chat.analysis_text || '').trim());
      const chatId = chat.id;
      $('#empty-state').hidden = true;
      $('#messages').hidden = false;
      renderMessages(chat);
      $('#messages').append(buildPendingUser(text), buildThinking(agent));
      scrollToBottom();

      let path;
      let payload;
      if (agent === 'apollyon') {
        path = '/query';
        payload = { chat_id: chatId, topic: text };
      } else if (agent === 'whisperer') {
        path = '/research';
        payload = { chat_id: chatId, topic: text };
      } else {
        path = '/guide';
        payload = { chat_id: chatId, topic: text };
      }

      const { data } = await api(path, { method: 'POST', body: payload });
      if (data.chat) {
        state.activeChat = data.chat;
      } else {
        const fresh = await api(`/chats/${encodeURIComponent(chatId)}`);
        state.activeChat = fresh.data.chat;
      }
      state.activeChatId = state.activeChat.id;

      if (data.cancelled || data.status === 'cancelled') {
        renderActiveChat();
        restoreInput(text);
        toast('Generation stopped. Draft restored.', 'ok');
        await refreshChats().catch(() => {});
        return;
      }

      const justUnlocked = !wasUnlocked && isGuideUnlocked();
      const analysisTriggered = Boolean(data.analysis_triggered) || justUnlocked;
      renderActiveChat();
      await refreshChats().catch(() => {});

      if (analysisTriggered && data.agent !== 'guide') {
        setAgent('guide');
        focusComposer();
        toast('Analysis complete. Switched to Abyss Guide.', 'ok');
      } else if (data.status === 'model_error') {
        toast('The model layer did not answer. Check the local model and try again.', 'error');
      } else if (data.status === 'crisis') {
        toast('Crisis resources returned. If you are in danger, contact local emergency services now.', 'ok');
      }
    } catch (error) {
      if (state.stopping) {
        restoreInput(text);
        if (state.activeChat) renderActiveChat();
        toast('Generation stopped. Draft restored.', 'ok');
        refreshChats().catch(() => {});
        return;
      }
      restoreInput(text);
      if (handleAuthError(error)) {
        // Keep the draft; the overlay is open.
      } else if (error.status === 404) {
        toast('That chat expired or was removed. Your message was put back in the box.', 'error');
        resetActiveChat();
        refreshChats().catch(() => {});
      } else if (error.status === 409) {
        toast(error.message || 'Abyss Guide is locked until a full analysis is complete.', 'error');
        renderActiveChat();
      } else {
        toast(error.message || 'Something went wrong.', 'error');
        if (state.activeChat) renderActiveChat();
        refreshChats().catch(() => {});
      }
    } finally {
      setBusy(false);
      focusComposer();
    }
  }

  async function runAnalysis() {
    if (state.busy) return;
    if (!state.authenticated) {
      showAuth();
      return;
    }
    const chat = state.activeChat;
    const hasUserTurn = Boolean(chat && (chat.messages || []).some((m) => m.role === 'user'));
    if (!chat || !hasUserTurn) {
      setAgent('apollyon');
      toast('Speak with Professor Apollyon first — there is nothing to analyze yet.', 'error');
      focusComposer();
      return;
    }

    state.stopping = false;
    state.analyzing = true;
    setBusy(true);
    const chatId = chat.id;
    try {
      $('#empty-state').hidden = true;
      $('#messages').hidden = false;
      renderMessages(chat);
      $('#messages').append(buildThinking('apollyon', 'Professor Apollyon is writing the full analysis…'));
      scrollToBottom();

      const { data } = await api('/analysis', { method: 'POST', body: { chat_id: chatId } });
      if (data.chat) {
        state.activeChat = data.chat;
      } else {
        const fresh = await api(`/chats/${encodeURIComponent(chatId)}`);
        state.activeChat = fresh.data.chat;
      }
      state.activeChatId = state.activeChat.id;

      if (data.cancelled || data.status === 'cancelled') {
        renderActiveChat();
        toast('Analysis stopped.', 'ok');
        await refreshChats().catch(() => {});
        return;
      }

      renderActiveChat();
      await refreshChats().catch(() => {});

      if (data.analysis_triggered) {
        setAgent('guide');
        focusComposer();
        toast('Analysis complete. Switched to Abyss Guide.', 'ok');
      } else if (data.status === 'model_error') {
        toast('The analysis was not completed — the model layer is unavailable.', 'error');
      } else if (data.status === 'crisis') {
        toast('Crisis resources returned. Abyss Guide was not unlocked.', 'ok');
      }
    } catch (error) {
      if (state.stopping) {
        if (state.activeChat) renderActiveChat();
        toast('Analysis stopped.', 'ok');
        refreshChats().catch(() => {});
        return;
      }
      if (handleAuthError(error)) {
        // Overlay is open.
      } else if (error.status === 404) {
        toast('That chat expired or was removed.', 'error');
        resetActiveChat();
        refreshChats().catch(() => {});
      } else {
        toast(error.message || 'Analysis failed.', 'error');
        if (state.activeChat) renderActiveChat();
      }
    } finally {
      state.analyzing = false;
      setBusy(false);
      focusComposer();
    }
  }

  async function deleteChatById(chatId) {
    if (state.busy) {
      toast('Wait for the current reply to finish.', 'error');
      return;
    }
    const found = state.chats.find((c) => c.id === chatId);
    const title = found ? found.title : 'this chat';
    if (!window.confirm(`Delete “${title}”? This cannot be undone.`)) return;
    try {
      await api(`/chats/${encodeURIComponent(chatId)}`, { method: 'DELETE' });
      if (state.activeChatId === chatId) resetActiveChat();
      toast('Chat deleted.', 'ok');
      await refreshChats().catch(() => {});
    } catch (error) {
      if (handleAuthError(error)) return;
      if (error.status === 404) {
        toast('That chat had already expired.', 'error');
        if (state.activeChatId === chatId) resetActiveChat();
        refreshChats().catch(() => {});
      } else {
        toast(error.message || 'Could not delete chat.', 'error');
      }
    }
  }

  async function exportChat(chatId, extension) {
    if (extension !== 'md' && extension !== 'pdf') return;
    if (!chatId) return;
    if (state.busy) {
      toast('Wait for the current reply to finish.', 'error');
      return;
    }
    try {
      const response = await apiRaw(`/chats/${encodeURIComponent(chatId)}/export.${extension}`);
      const blob = await response.blob();
      const disposition = response.headers.get('Content-Disposition') || '';
      const match = /filename="([^"]+)"/i.exec(disposition);
      const filename = match ? match[1] : `abyssai-${chatId}.${extension}`;
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = filename;
      anchor.rel = 'noopener';
      anchor.style.display = 'none';
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 4000);
      toast(`Exported ${filename}`, 'ok');
    } catch (error) {
      if (handleAuthError(error)) return;
      if (error.status === 404) {
        toast('That chat expired or was removed.', 'error');
        if (state.activeChatId === chatId) resetActiveChat();
        refreshChats().catch(() => {});
      } else {
        toast(error.message || 'Export failed.', 'error');
      }
    }
  }

  // --- Auth flow -----------------------------------------------------------

  async function unlockWithToken(token) {
    state.token = token;
    try {
      const { data } = await api('/chats');
      state.authenticated = true;
      sessionStorage.setItem('abyssai_token', token);
      hideAuth();
      $('#promo-input').value = '';
      state.chats = Array.isArray(data.chats) ? data.chats : [];
      state.retentionDays = Number(data.retention_days) || state.retentionDays;
      updateRetentionLabels();
      renderChatList();
      if (state.chats.length) {
        await openChat(state.chats[0].id, { autoGuide: true });
      } else {
        startNewChat({ focus: false });
      }
      refreshHealth();
      return true;
    } catch (error) {
      if (error.status === 401) {
        state.token = '';
        sessionStorage.removeItem('abyssai_token');
        showAuth('Your session ended. Enter the promo code again.');
      } else {
        state.token = '';
        showAuth(error.message || 'Could not reach the local server.');
      }
      return false;
    }
  }

  async function unlockWithPromo(code) {
    let data;
    try {
      ({ data } = await api('/unlock', { method: 'POST', body: { code } }));
    } catch (error) {
      if (error.status === 401) {
        showAuth('That promo code was not accepted. Try again.');
      } else if (error.status === 429) {
        showAuth('Too many tries. Wait a few minutes, then try again.');
      } else {
        showAuth(error.message || 'Could not reach the local server.');
      }
      return false;
    }
    if (!data || !data.token) {
      showAuth('The server did not return a session. Try again.');
      return false;
    }
    return unlockWithToken(String(data.token));
  }

  // --- Events + init -------------------------------------------------------

  function bindEvents() {
    $('#auth-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const input = $('#promo-input');
      const code = input.value.trim();
      if (!code) {
        $('#auth-msg').textContent = 'Enter the promo code first.';
        input.focus();
        return;
      }
      const button = $('#auth-submit');
      button.disabled = true;
      button.textContent = 'Unlocking…';
      try {
        await unlockWithPromo(code);
      } finally {
        button.disabled = false;
        button.textContent = 'Unlock the room';
      }
    });

    $('#composer').addEventListener('submit', (event) => {
      event.preventDefault();
      sendMessage();
    });

    const input = $('#composer-input');
    input.addEventListener('input', autoResize);
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        sendMessage();
      }
    });

    $('#new-chat-btn').addEventListener('click', () => startNewChat());
    $('#process-btn').addEventListener('click', processLibrary);
    $('#analysis-btn').addEventListener('click', runAnalysis);
    const stopBtn = $('#stop-btn');
    if (stopBtn) stopBtn.addEventListener('click', stopGeneration);
    const uploadBtn = $('#upload-btn');
    const uploadInput = $('#upload-input');
    if (uploadBtn && uploadInput) {
      uploadBtn.addEventListener('click', () => {
        if (uploadBtn.disabled) return;
        uploadInput.value = '';
        uploadInput.click();
      });
      uploadInput.addEventListener('change', () => {
        const files = Array.from(uploadInput.files || []);
        uploadInput.value = '';
        if (files.length) uploadPdfs(files);
      });
    }

    for (const tab of $$('.agent-tab')) {
      tab.addEventListener('click', () => {
        if (!tab.disabled) setAgent(tab.dataset.agent);
      });
    }

    $('#empty-state').addEventListener('click', (event) => {
      const button = event.target instanceof Element ? event.target.closest('[data-pick-agent]') : null;
      if (!button) return;
      setAgent(button.dataset.pickAgent);
      if (state.agent === button.dataset.pickAgent) focusComposer();
    });

    $('#messages').addEventListener('click', (event) => {
      const button = event.target instanceof Element ? event.target.closest('[data-action="focus-guide"]') : null;
      if (!button) return;
      setAgent('guide');
      if (state.agent === 'guide') focusComposer();
    });

    $('#chat-list').addEventListener('click', (event) => {
      if (!(event.target instanceof Element)) return;
      const openBtn = event.target.closest('[data-open]');
      if (openBtn) {
        openChat(openBtn.dataset.open);
        return;
      }
      const exportBtn = event.target.closest('[data-export]');
      if (exportBtn) {
        exportChat(exportBtn.dataset.id, exportBtn.dataset.export);
        return;
      }
      const deleteBtn = event.target.closest('[data-delete]');
      if (deleteBtn) deleteChatById(deleteBtn.dataset.delete);
    });

    $('#export-md-btn').addEventListener('click', () => {
      if (state.activeChatId) exportChat(state.activeChatId, 'md');
    });
    $('#export-pdf-btn').addEventListener('click', () => {
      if (state.activeChatId) exportChat(state.activeChatId, 'pdf');
    });

    $('#menu-btn').addEventListener('click', openSidebar);
    $('#sidebar-close').addEventListener('click', closeSidebar);
    $('#sidebar-scrim').addEventListener('click', closeSidebar);
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') closeSidebar();
    });
    window.addEventListener('resize', () => {
      if (window.innerWidth > 900) closeSidebar();
    });
  }

  async function init() {
    bindEvents();
    updateRetentionLabels();
    renderActiveChat();
    refreshHealth();
    window.setInterval(() => {
      if (!document.hidden) refreshHealth();
    }, 30000);

    if (state.token) {
      await unlockWithToken(state.token);
    } else {
      showAuth();
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
