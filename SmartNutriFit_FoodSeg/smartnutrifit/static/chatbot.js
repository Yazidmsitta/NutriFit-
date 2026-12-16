(() => {
  'use strict';
  const root = document.getElementById('snf-chat-root');
  if (!root) return;
  const find = id => document.getElementById(id);
  const panel = find('snf-chat-panel'), launch = find('snf-chat-launch');
  const input = find('snf-chat-input'), send = find('snf-chat-send');
  const messages = find('snf-chat-messages'), status = find('snf-chat-status');
  const endpoint = '/photo/' + encodeURIComponent(root.dataset.meal) + '/chat';
  let busy = false;
  const openKey = 'snf-chat-open:' + root.dataset.meal;
  // Restricted Markdown: construct only fixed tags; raw HTML, links and images stay literal.
  function inlineMarkdown(parent, source, depth = 0) {
    const text = String(source);
    const plain = value => { if (value) { const span = document.createElement('span'); span.textContent = value; parent.append(span); } };
    if (depth >= 8) { plain(text); return; }
    let cursor = 0, buffer = '';
    while (cursor < text.length) {
      if (text.charCodeAt(cursor) === 92 && [92, 96, 42, 95].includes(text.charCodeAt(cursor + 1))) {
        buffer += text[cursor + 1]; cursor += 2; continue;
      }
      const marker = text[cursor] === '`' ? '`' :
        text.startsWith('**', cursor) ? '**' : text.startsWith('__', cursor) ? '__' :
        /[*_]/.test(text[cursor]) ? text[cursor] : null;
      let end = -1;
      if (marker) {
        let search = cursor + marker.length;
        while (search < text.length) {
          const found = text.indexOf(marker, search);
          if (found < 0) break;
          if (text.charCodeAt(found - 1) === 92) { search = found + marker.length; continue; }
          let run = 1;
          if (marker !== '`') while (text[found + run] === marker[0]) run++;
          if (marker.length === 1 && marker !== '`' && run === 2) { search = found + run; continue; }
          end = marker === '`' ? found : found + run - marker.length;
          break;
        }
      }
      if (end > cursor + (marker?.length || 0)) {
        plain(buffer); buffer = '';
        const node = document.createElement(marker === '`' ? 'code' : marker.length === 2 ? 'strong' : 'em');
        const value = text.slice(cursor + marker.length, end);
        if (marker === '`') node.textContent = value;
        else inlineMarkdown(node, value, depth + 1);
        parent.append(node); cursor = end + marker.length;
      } else { buffer += text[cursor]; cursor++; }
    }
    plain(buffer);
  }
  function markdownContent(container, value) {
    const lines = String(value ?? '').replace(/\r\n?/g, '\n').split('\n');
    const heading = line => /^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$/.exec(line);
    const listItem = line => /^(\s*)([-+*]|\d+[.)])\s+(.+)$/.exec(line);
    const fence = line => /^\s*```/.test(line);
    const appendLines = (parent, items) => items.forEach((line, i) => {
      if (i) parent.append(document.createElement('br'));
      inlineMarkdown(parent, line);
    });
    function list(start, indent, depth = 0) {
      const first = listItem(lines[start]);
      const ordered = /^\d/.test(first[2]);
      const node = document.createElement(ordered ? 'ol' : 'ul');
      if (ordered) node.start = Math.min(100000, Math.max(1, parseInt(first[2], 10)));
      let i = start, last = null;
      while (i < lines.length && lines[i].trim()) {
        const item = listItem(lines[i]);
        if (item && item[1].length > indent && last && depth < 12) {
          const child = list(i, item[1].length, depth + 1); last.append(child.node); i = child.next; continue;
        }
        if (item && item[1].length === indent && /^\d/.test(item[2]) === ordered) {
          last = document.createElement('li'); inlineMarkdown(last, item[3]); node.append(last); i++; continue;
        }
        if (!item && last && /^\s+/.test(lines[i]) && lines[i].match(/^\s*/)[0].length > indent) {
          last.append(document.createElement('br')); inlineMarkdown(last, lines[i].trim()); i++; continue;
        }
        break;
      }
      return {node, next: i};
    }
    for (let i = 0; i < lines.length;) {
      if (!lines[i].trim()) { i++; continue; }
      if (fence(lines[i])) {
        const codeLines = []; i++;
        while (i < lines.length && !fence(lines[i])) codeLines.push(lines[i++]);
        if (i < lines.length) i++;
        const pre = document.createElement('pre'), code = document.createElement('code');
        code.textContent = codeLines.join('\n'); pre.append(code); container.append(pre); continue;
      }
      const title = heading(lines[i]);
      if (title) { const node = document.createElement('h' + title[1].length); inlineMarkdown(node, title[2]); container.append(node); i++; continue; }
      const item = listItem(lines[i]);
      if (item) { const result = list(i, item[1].length); container.append(result.node); i = result.next; continue; }
      const paragraph = [];
      while (i < lines.length && lines[i].trim() && !heading(lines[i]) && !listItem(lines[i]) && !fence(lines[i])) paragraph.push(lines[i++]);
      const node = document.createElement('p'); appendLines(node, paragraph); container.append(node);
    }
  }
  function render(data) {
    root.dataset.revision = data.revision;
    messages.replaceChildren();
    for (const item of data.messages) {
      const bubble = document.createElement('div');
      bubble.className = 'snf-chat-message';
      bubble.dataset.role = item.role;
      bubble.dataset.obsolete = String(Boolean(item.obsolete));
      const author = document.createElement('span');
      author.className = 'snf-chat-author';
      author.textContent = (item.role === 'user' ? 'Vous' : item.role === 'notice' ? 'Bilan actualisé' : 'Conseiller IA') + (item.obsolete ? ' · avant correction' : '');
      const content = document.createElement('div');
      content.className = 'snf-chat-content';
      if (item.role === 'assistant') markdownContent(content, item.text);
      else content.textContent = item.text; // User messages and notices remain plain text.
      bubble.append(author, content);
      messages.append(bubble);
    }
    messages.scrollTop = messages.scrollHeight;
    status.textContent = data.configured ? '' : 'Gemini non configuré côté serveur. L’analyse nutritionnelle reste disponible.';
  }
  async function request(options) {
    // Leave time for the backend's 10 s connection + 90 s read budget and response delivery.
    // Never retry a POST automatically: that could submit the same question twice.
    const controller = new AbortController();
    const timeoutMs = options?.method === 'POST' ? 120000 : 20000;
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(endpoint, {credentials: 'same-origin', cache: 'no-store', ...options, signal: controller.signal});
      const data = await response.json();
      if (!response.ok) {
        const error = new Error(data.error?.message || 'Le conseiller est indisponible.');
        error.code = data.error?.code;
        throw error;
      }
      return data;
    } catch (error) {
      if (error.name === 'AbortError') {
        const timeout = new Error('Le délai du navigateur est dépassé. Votre question est conservée ; vérifiez la conversation avant de réessayer.');
        timeout.code = 'browser_timeout';
        throw timeout;
      }
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }
  async function load() {
    status.textContent = 'Chargement de la conversation…';
    const data = await request();
    render(data);
  }
  async function open() {
    panel.hidden = false;
    launch.setAttribute('aria-expanded', 'true');
    try { sessionStorage.setItem(openKey, '1'); } catch (_) {}
    // Recheck server configuration and history each time the panel is opened.
    try { await load(); } catch (_) { status.textContent = 'Conversation indisponible. Rechargez les résultats si elle a expiré.'; }
    input.focus();
  }
  function close() {
    panel.hidden = true;
    launch.setAttribute('aria-expanded', 'false');
    try { sessionStorage.removeItem(openKey); } catch (_) {}
    launch.focus();
  }
  launch.addEventListener('click', () => panel.hidden ? open() : close());
  find('snf-chat-close').addEventListener('click', close);
  root.addEventListener('keydown', event => { if (event.key === 'Escape' && !panel.hidden) close(); });
  find('snf-chat-form').addEventListener('submit', async event => {
    event.preventDefault();
    const message = input.value.trim();
    if (!message || busy) return;
    busy = true;
    send.disabled = true;
    status.textContent = 'Le conseiller réfléchit…';
    try {
      const data = await request({method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({message, revision: root.dataset.revision})});
      render(data);
      input.value = '';
    } catch (error) {
      if (error.code === 'stale_context') {
        try { await load(); } catch (_) {}
      }
      status.textContent = error.code ? error.message : 'Connexion au conseiller impossible. Votre question est conservée dans la saisie.';
    } finally {
      busy = false;
      send.disabled = false;
      if (!panel.hidden) input.focus();
    }
  });
  try { if (sessionStorage.getItem(openKey) === '1') open(); } catch (_) {}
})();
