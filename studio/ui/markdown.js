// Turns the reference pages into elements. Text is only ever set as text, never as HTML.

export function el(name, props = {}, ...children) {
  const e = document.createElement(name);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k in e && k !== 'list') e[k] = v;
    else if (v !== undefined && v !== null) e.setAttribute(k, v);
  }
  e.append(...children.flat().filter(c => c !== null && c !== undefined && c !== false));
  return e;
}

function inline(text, open) {
  text = text.replace(/<code>(.*?)<\/code>/g, '`$1`').replace(/&#124;/g, '|').replace(/\\\|/g, '|');
  const out = [];
  let last = 0;
  for (const m of text.matchAll(/`([^`]+)`|\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)\s]+)\)|(https?:\/\/[^\s)|]+)/g)) {
    out.push(text.slice(last, m.index));
    if (m[1]) out.push(el('code', {}, m[1]));
    else if (m[2]) out.push(el('b', {}, inline(m[2], open)));
    else if (m[3] && /^[\w-]+\.md$/.test(m[4])) out.push(el('a', { href: '#', onclick: e => { e.preventDefault(); open(m[4].slice(0, -3)); } }, m[3]));
    else if (m[3] && !/^https?:/.test(m[4])) out.push(m[3]);
    else out.push(el('a', { href: m[4] || m[5], target: '_blank', rel: 'noreferrer' }, m[3] || m[5]));
    last = m.index + m[0].length;
  }
  out.push(text.slice(last));
  return out;
}

export function markdown(text, open) {
  const out = [], lines = text.replace(/\r/g, '').split('\n');
  for (let i = 0; i < lines.length;) {
    const line = lines[i];
    if (line.startsWith('```')) {
      const code = [];
      for (i++; i < lines.length && !lines[i].startsWith('```'); i++) code.push(lines[i]);
      i++;
      out.push(el('pre', {}, el('code', {}, code.join('\n'))));
    } else if (/^#{1,4} /.test(line)) {
      const depth = line.match(/^#+/)[0].length;
      out.push(el('h' + Math.min(3, depth), {}, inline(line.slice(depth + 1), open)));
      i++;
    } else if (line.startsWith('|')) {
      const rows = [];
      for (; i < lines.length && lines[i].startsWith('|'); i++) rows.push(lines[i].trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map(c => c.trim()));
      const body = rows.filter((r, n) => !(n === 1 && r.every(c => /^:?-+:?$/.test(c))));
      out.push(el('table', {}, body.map((r, n) => el('tr', {}, r.map(c => el(n ? 'td' : 'th', {}, inline(c, open)))))));
    } else if (/^(- |\d+\. )/.test(line)) {
      const items = [], numbered = /^\d/.test(line);
      for (; i < lines.length && (/^(- |\d+\. )/.test(lines[i]) || /^\s+\S/.test(lines[i])); i++) {
        if (/^\s/.test(lines[i])) items[items.length - 1] += ' ' + lines[i].trim();
        else items.push(lines[i].replace(/^(- |\d+\. )/, ''));
      }
      out.push(el(numbered ? 'ol' : 'ul', {}, items.map(t => el('li', {}, inline(t, open)))));
    } else if (!line.trim()) i++;
    else {
      const words = [];
      for (; i < lines.length && lines[i].trim() && !/^(```|#{1,4} |\||- |\d+\. )/.test(lines[i]); i++) words.push(lines[i]);
      if (words.length) out.push(el('p', {}, inline(words.join(' '), open))); else i++;
    }
  }
  return out;
}
