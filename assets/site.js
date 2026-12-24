/* AbyssAI public landing — promo entrance, mobile sidebar, copy button.
 * The static promo gate is a ceremonial door, not server-side security:
 * the full three-voice Oracle and its real /unlock throttle run locally.
 */
(() => {
  'use strict';

  // SHA-256 of "WHISPERS13" (normalized: trimmed, uppercased).
  const PROMO_SHA256 = '27c485959d0530eaa5697b59a83d7927b814fef18bfb0caf2d2a1900a6e2b458';
  const STORAGE_KEY = 'abyssai_site_unlocked';

  const $ = (selector) => document.querySelector(selector);

  function toast(message, kind = 'ok') {
    const stack = $('#toast-stack');
    if (!stack) return;
    const node = document.createElement('div');
    node.className = `toast${kind ? ` is-${kind}` : ''}`;
    node.textContent = message;
    stack.appendChild(node);
    window.setTimeout(() => {
      node.style.opacity = '0';
      node.style.transition = 'opacity 0.2s ease';
      window.setTimeout(() => node.remove(), 220);
    }, 2400);
  }

  async function sha256Hex(text) {
    if (!window.crypto || !window.crypto.subtle) {
      throw new Error('crypto');
    }
    const bytes = new TextEncoder().encode(text);
    const digest = await window.crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(digest))
      .map((byte) => byte.toString(16).padStart(2, '0'))
      .join('');
  }

  // --- Promo entrance -----------------------------------------------------

  const overlay = $('#auth-overlay');
  const form = $('#auth-form');
  const card = overlay ? overlay.querySelector('.auth-card') : null;
  const input = $('#promo-input');
  const message = $('#auth-msg');

  function unlockRoom(remember) {
    if (remember) {
      try { sessionStorage.setItem(STORAGE_KEY, '1'); } catch (e) {}
    }
    document.documentElement.classList.add('unlocked');
    if (overlay) overlay.hidden = true;
    if (message) message.textContent = '';
  }

  let alreadyUnlocked = false;
  try { alreadyUnlocked = sessionStorage.getItem(STORAGE_KEY) === '1'; } catch (e) {}
  if (alreadyUnlocked) {
    unlockRoom(false);
  } else if (input) {
    window.setTimeout(() => input.focus(), 40);
  }

  if (form && input) {
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const code = input.value.trim().toUpperCase();
      if (!code) {
        if (message) message.textContent = 'Enter the promo code.';
        input.focus();
        return;
      }
      let digest;
      try {
        digest = await sha256Hex(code);
      } catch (e) {
        if (message) message.textContent = 'This browser cannot verify the code here. Open the page over HTTPS.';
        return;
      }
      if (digest === PROMO_SHA256) {
        unlockRoom(true);
        toast('The room is open. The full Oracle runs locally — install below.', 'ok');
        const voices = $('#voices');
        if (voices) voices.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } else {
        if (message) message.textContent = 'That code does not open the room.';
        input.select();
        if (card) {
          card.classList.remove('is-shaking');
          void card.offsetWidth;
          card.classList.add('is-shaking');
          window.setTimeout(() => card.classList.remove('is-shaking'), 300);
        }
      }
    });
  }

  // --- Mobile sidebar -----------------------------------------------------

  const sidebar = $('#sidebar');
  const scrim = $('#sidebar-scrim');
  const menuBtn = $('#menu-btn');
  const closeBtn = $('#sidebar-close');

  function setSidebar(open) {
    if (!sidebar || !menuBtn) return;
    sidebar.classList.toggle('is-open', open);
    menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (scrim) scrim.hidden = !open;
  }

  if (menuBtn) menuBtn.addEventListener('click', () => setSidebar(true));
  if (closeBtn) closeBtn.addEventListener('click', () => setSidebar(false));
  if (scrim) scrim.addEventListener('click', () => setSidebar(false));
  if (sidebar) {
    sidebar.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', () => setSidebar(false));
    });
  }
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && sidebar && sidebar.classList.contains('is-open')) {
      setSidebar(false);
      if (menuBtn) menuBtn.focus();
    }
  });

  // --- Copy install command ----------------------------------------------

  async function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return;
      } catch (e) {
        // Permission denied or headless browser — try the selection fallback.
      }
    }
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    area.remove();
    if (!ok) throw new Error('copy');
  }

  document.querySelectorAll('[data-copy]').forEach((button) => {
    button.addEventListener('click', async () => {
      const target = document.getElementById(button.dataset.copy);
      if (!target) return;
      try {
        await copyText(target.textContent);
        const original = button.textContent;
        button.textContent = 'Copied';
        toast('Install commands copied.', 'ok');
        window.setTimeout(() => { button.textContent = original; }, 1600);
      } catch (e) {
        toast('Could not copy — select the commands manually.', 'error');
      }
    });
  });
})();
