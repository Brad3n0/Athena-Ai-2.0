// Keep independently updating sections mounted during streamed replies. Only the
// changed fragment is parsed again, so source links, images and tool cards do not
// lose focus, reload or reset merely because another token arrived.
export function updateMessageParts(container, parts) {
  const existing = new Map(Array.from(container.children, node => [node.dataset.msgPart, node]));
  const changed = new Set();
  const incoming = new Set(parts.filter(([,html]) => html).map(([key]) => key));
  for (const [key, node] of existing) {
    if (!incoming.has(key)) { node.remove(); existing.delete(key); changed.add(key); }
  }
  let cursor = container.firstElementChild;
  for (const [key, html] of parts) {
    if (!html) continue;
    let node = existing.get(key);
    existing.delete(key);
    if (!node) {
      node = container.ownerDocument.createElement('div');
      node.className = 'msg-part';
      node.dataset.msgPart = key;
    }
    if (node !== cursor) container.insertBefore(node, cursor);
    cursor = node.nextElementSibling;
    if (node._athenaMarkup === html) continue;
    const details = Array.from(node.querySelectorAll('details'));
    const identity = (d, i) => d.dataset.agentId || d.dataset.id || d.className + ':' + i;
    const open = new Map(details.map((d, i) => [identity(d, i), d.open]));
    const focused = container.ownerDocument.activeElement;
    const controls = Array.from(node.querySelectorAll('button, a, summary, input, select, textarea'));
    const controlKey = (c) => [c.tagName, c.getAttribute('data-agent-id'), c.getAttribute('data-agent-action'), c.getAttribute('data-msg-act'), c.getAttribute('href'), c.getAttribute('title'), c.getAttribute('aria-label'), c.textContent].join('|');
    const focusKey = controls.includes(focused) ? controlKey(focused) : null;
    node.innerHTML = html;
    node._athenaMarkup = html;
    Array.from(node.querySelectorAll('details')).forEach((d, i) => {
      const k = identity(d, i);
      if (open.has(k)) d.open = open.get(k);
    });
    if (focusKey !== null) {
      const match = Array.from(node.querySelectorAll('button, a, summary, input, select, textarea')).find(c => controlKey(c) === focusKey);
      match?.focus({preventScroll: true});
    }
    changed.add(key);
  }
  for (const [key, node] of existing) {
    node.remove();
    changed.add(key);
  }
  return changed;
}

// A reply from a tool is not necessarily a successful action.
export function toolOutcome(result) {
  if (result == null) return 'running';
  if (result.denied) return 'denied';
  const status = String(result.status || '').toLowerCase();
  if (result.error || result.timed_out || result.cancelled || result.success === false ||
      (result.exit_code != null && Number(result.exit_code) !== 0) ||
      ['failed', 'error', 'cancelled', 'canceled', 'timeout', 'timed_out'].includes(status)) return 'failed';
  if (['queued', 'pending', 'running', 'processing'].includes(status)) return 'pending';
  return 'returned';
}
