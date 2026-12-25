// The window: list on the left, 3D picture in the middle, numbers on the right. Everything it does is one of the actions in studio/actions.py.
import { View } from './view3d.js';
import { el, markdown } from './markdown.js';

let secret = location.hash.slice(1);    // kept for this tab, so that reloading the page works
try { if (secret) sessionStorage.secret = secret; else secret = sessionStorage.secret || ''; } catch { /* a private window */ }
history.replaceState(null, '', location.pathname + location.search);
const $ = id => document.getElementById(id);
const GAMES = { gmod10: 'GMod 10', gmod12: 'GMod 12', gmod13: 'GMod 13' };
const VIEWS = { first: 'In your hands', third: 'Held by a player', entity: 'The entity' };
const WHERE = { first: 'view', third: 'world', entity: 'entity' };
const PART_NAMES = { model: 'Model', sprite: 'Glow', text: 'Text' };
const THINGS = { weapon: ['Weapons', 'weapons'], entity: ['Entities', 'entities'], tool: ['Tools', 'tools'] };    // in an imported add-on
const TEXTS = /\.(lua|txt|vmt|properties|json|xml|csv|fgd)$/i;    // READABLE in studio/project.py

const state = { project: null, item: '', row: 'settings', view: 'first', tab: 'first', fields: {}, bones: {}, file: '', dirty: false, saved: '' };    // saved: the open file as it was on the disk

// ---------------------------------------------------------------- talking to the program

let closing = false;    // then what is still sent must outlive the page
async function request(path, options = {}) {
  let answer;
  try { answer = await fetch(path, { ...options, keepalive: closing, headers: { 'X-Studio-Secret': secret } }); } catch { throw new Error('The program is not running any more. Close this window and start it again.'); }
  if (answer.status === 403) throw new Error('This page belongs to an earlier start of the program. Close it and start the program again.');
  return answer;
}

async function api(path, query = {}) {
  const answer = await request(`/api/${path}?${new URLSearchParams(query)}`);
  if (!answer.ok) throw new Error((await answer.json().catch(() => ({}))).error || `problem ${answer.status}`);
  return answer;
}

async function call(action, args = {}) {
  const answer = await request('/api/call', { method: 'POST', body: JSON.stringify({ action, arguments: args }) });
  if (answer.headers.get('Content-Type') === 'image/png') return answer.blob();
  const data = await answer.json();
  if (!answer.ok) throw new Error(data.error);
  return data.result;
}

let toastTimer;
function toast(text, problem = false, seconds = problem ? 7 : 3) {
  // The program and the agent say view_fov and pos, the window says View FOV and Move.
  const label = word => [state.fields[part()?.type || item()?.kind], ...Object.values(state.fields)].find(f => f?.[word])?.[word].label?.replace(/ \(.*\)$/, '') || word;
  $('toast').textContent = text.replace(/\b[a-z]+(_[a-z]+)+\b|^[a-z]+(?= must )/g, label);
  $('toast').className = 'shown' + (problem ? ' problem' : '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $('toast').className = ''; }, seconds * 1000);
}
const guard = job => async (...a) => { try { return await job(...a); } catch (e) { toast(e.message, true); refresh(true).catch(() => {}); } };

// Put new rows in the place of the old ones. An old row that looks the same stays and only gets the new values, so that the field in which somebody is typing,
// a list that is open and a button that is being pressed are still there afterwards. What a button does must therefore be visible in its row.
let unsent;    // the field on the right with something in it that is not finished: its change event comes when somebody leaves it
function renew(box, rows) {
  const old = [...box.children], active = box.contains(document.activeElement) ? document.activeElement : null, typing = active?.id && active.matches('input') ? `#${CSS.escape(active.id)}` : '';
  const fields = row => [row, ...row.querySelectorAll('*')].filter(x => x.matches('input, select'));
  let from = 0;
  const all = rows.map(row => {
    const at = old.findIndex((o, k) => k >= from && (typing && o.contains(active) ? row.querySelector(typing) : k < from + 20 && o.isEqualNode(row)));
    if (at < 0) return row;
    from = at + 1;
    const fresh = fields(row);
    fields(old[at]).forEach((f, k) => {
      f.disabled = fresh[k].disabled;
      if (f.type === 'checkbox') f.checked = fresh[k].checked;
      else if (f !== unsent && f.value !== fresh[k].value) f.value = fresh[k].value;
    });
    return old[at];
  }), stay = new Set(all);
  if (active && !all.some(row => row.contains(active))) active.blur();    // sends what was typed there
  for (const row of [...box.children]) if (!stay.has(row)) row.remove();
  all.forEach((row, k) => { if (box.children[k] !== row) box.insertBefore(row, box.children[k] || null); });
  if (active?.id && !active.isConnected) $(active.id)?.focus({ preventScroll: true });
}

// For a button that adds or removes something. When the second click of a double click comes, another button can be in its place.
const single = job => guard(e => e.detail > 1 ? undefined : job(e));

// For a button whose job can take a while with a large add-on. Without a text it only stops working for that time.
const working = (text, job) => guard(async e => {
  const button = e.currentTarget, old = button.textContent;
  button.disabled = true;
  if (text) button.textContent = text;
  try { await job(); } finally { button.disabled = false; if (text) button.textContent = old; }
});

// ---------------------------------------------------------------- what is open

const item = () => state.project?.items.find(i => i.class === state.item);
const where = () => WHERE[state.view];
const part = () => item()?.parts[where()]?.find(p => 'part:' + p.name === state.row);
const common = () => ({ project: state.project.project, item: state.item });
const itemOf = to => state.project?.project === to.project ? state.project.items.find(i => i.class === to.item) : undefined;
const settingsOf = to => (to.where ? itemOf(to)?.parts[to.where]?.find(p => p.name === to.name) : itemOf(to))?.settings;
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const isOpen = to => state.project?.project === to.project && state.item === to.item && (!to.where || where() === to.where && state.row === 'part:' + to.name);

const forgetFiles = () => { view.forgetFiles(); state.bones = {}; };    // there can be another model in the same place now

let opening = 0;
async function openProject(name, itemName) {
  const turn = ++opening, showName = () => { $('projects').value = state.project?.project || ''; };
  if (!await leaveCode()) return showName();
  const project = name ? await call('get_project', { project: name }) : null;
  if (turn !== opening) return;    // a large one takes a moment, and in the meantime somebody chose another one
  const left = await leaveCode();    // or typed something
  if (turn !== opening) return;
  if (!left) return showName();
  adopt(project);
  state.gone = false;
  showName();
  try { localStorage.project = name || ''; } catch { /* a private window */ }
  state.file = $('search').value = '';
  $('hits').hidden = true;
  searchTurn++;    // what is still being searched belongs to the other one
  forgetFiles();
  await openItem(itemName || state.project?.items[0]?.class || '');
}

function openItem(name) {
  state.item = name;
  state.row = 'settings';
  state.bones = {};
  state.view = item()?.kind === 'entity' ? 'entity' : 'first';
  if (state.tab !== 'code' || !state.project) state.tab = state.view;
  if (!item() && state.project?.imported) state.tab = 'code';
  return draw(false);
}

async function openFile(file, line = 0) {
  if (file !== state.file && !await leaveCode()) return;
  state.file = file;
  state.tab = 'code';
  await draw();
  if (line && state.file === file) showLine(line);
}

async function openRow(row, v = state.view) {
  if (state.tab !== v && !await leaveCode()) return;
  const moved = v !== state.view;
  state.row = row;
  state.view = state.tab = v;
  return draw(!moved);
}

// Load the project again. Returns false if another one is open by then. An answer that comes after a newer one does not count.
let loads = 0, loaded = 0, changes = 0, upTo = 0;    // upTo: how many of the changes in this window are in what was loaded
const adopt = project => { loaded = ++loads; upTo = changes; state.project = project; };
async function reload() {
  const stored = flush(), sent = changes;    // what somebody does while this waits is not in the answer
  await stored;
  const name = state.project?.project, turn = ++loads, project = name && await call('get_project', { project: name });
  if (!name || state.project?.project !== name) return false;
  if (turn > loaded && sent === changes) { loaded = turn; upTo = sent; state.project = project; }    // after every change comes a newer one
  return true;
}

// Load the project again and draw everything that changed.
async function refresh(keep = true, stage = drawStage) {
  if (await reload()) await show(keep, stage);
}
async function show(keep = true, stage = drawStage) {
  if (!item()) return openItem(state.project.items[0]?.class || '');
  if (state.row.startsWith('part:') && !part()) {
    if (upTo !== changes) return;    // it has just got a new name. The next answer knows that name
    state.row = 'settings';
  }
  await draw(keep, stage);
}

async function draw(keep = true, stage = drawStage) {
  drawTop(); drawList(); drawTabs(); drawForm();
  await stage(keep);
}

function drawTop() {
  const p = state.project;
  renew($('game'), p ? Object.entries(GAMES).map(([k, n]) => el('button', { 'aria-pressed': p.game === k, onclick: guard(() => switchGame(k)) }, n)) : []);
  $('installed').hidden = !p;
  $('installed').textContent = !p?.target ? 'Choose your game' : p.target.problem ? 'Game not found' : p.target.build === null ? 'Your game' : `Your game: ${p.target.version.replace(/^.*?, /, '')}`;
  $('installed').title = !p?.target ? 'Find the games on this computer, check for one exact version and put add-ons into the game' : p.target.problem || `${p.target.version} in ${p.target.folder}`;
  $('installed').className = p?.target?.problem ? 'problem' : '';
  $('undo').disabled = !p?.last_change;
  $('undo').title = p?.last_change ? `Last change: ${p.last_change.label}` : '';
  $('make').disabled = !p?.items.length && !p?.imported;
  drawStatus();
}

function drawStatus() {
  const c = state.project?.last_change;
  $('status').textContent = !state.project ? 'No add-on open' : state.gone ? 'The folder of this add-on is not there any more. Copy your text before you open another one.' : !c ? `Made for ${state.project.target?.version || GAMES[state.project.game]}` :
    `Last change by ${c.by === 'agent' ? 'the AI agent' : 'you'}, ${ago(c.time)}: ${c.label}`;
}
function ago(time) {
  const s = Date.now() / 1000 - time;
  return s < 60 ? 'just now' : s < 3600 ? `${Math.floor(s / 60)} min ago` : new Date(time * 1000).toLocaleString();
}

async function switchGame(game) {
  const { project, imported } = state.project;
  if (game === state.project.game) return;
  const files = imported ? 'The imported files stay as they are. Code for one version often does not run in another, and "Make add-on" shows what has to change.' :
    'Starter code that nobody changed is switched too. Lua files that you or an agent changed stay as they are, so "Make add-on" may show new errors in them.';
  const ok = await ask('Change the game version?', [el('p', {}, `The add-on is then made and checked for ${GAMES[game]}. ${files}`)], `Change to ${GAMES[game]}`);
  if (ok) { await call('change_project', { project, game }); await refresh(); }
}

// The games on this computer: which exact version each one is, and which one the add-on is for.
async function chooseGame() {
  const p = state.project, list = el('ul', { className: 'games' }), found = el('div');
  let inside = [];    // what this program has put into the games
  const title = i => $('projects').querySelector(`option[value="${CSS.escape(i.project)}"]`)?.textContent || i.project;
  const use = guard(async folder => { const made = await call('choose_game', { project: p.project, folder }); if (list.isConnected) shut(); await refresh(); toast(folder ? `This add-on is now for ${made.target.version}` : `This add-on is now for every build of ${GAMES[made.game]}`); });
  const entry = g => el('li', { className: p.target?.folder === g.folder ? 'now' : '' }, el('b', {}, g.missing ? 'Not found' : g.version), g.sure && g.sure !== 'sure' ? ` (${g.sure === 'unknown' ? 'version not recognised' : g.sure})` : '', el('span', {}, g.folder), el('small', {}, g.why.join('; ')),
    inside.filter(i => i.game_folder.toLowerCase() === g.folder.toLowerCase()).map(i => el('div', { className: 'line' }, `This program put in: ${title(i)}`, el('button', { type: 'button', onclick: working('Taking it out', () => inGame('take_out_of_game', i)) }, 'Take it out'))),
    el('div', { className: 'buttons' }, g.can_make && p.target?.folder !== g.folder ? el('button', { type: 'button', onclick: () => use(g.folder) }, 'Make the add-on for this game') : null,
      !g.can_make && !g.missing && g.game ? el('small', {}, `This program does not make add-ons for ${g.version.split(',')[0]}.`) : null,
      g.remembered && p.target?.folder !== g.folder ? el('button', { type: 'button', onclick: guard(async () => { await call('forget_game', { folder: g.folder }); await show(); }) }, 'Take out of this list') : null));
  const show = async () => { const all = await call('list_games'); inside = await call('list_installed'); list.replaceChildren(...(all.length ? all.map(entry) : [el('li', {}, 'No Garry\'s Mod was found by itself. Give its folder below.')])); };
  const path = el('input', { placeholder: 'C:\\Games\\GarrysMod\\garrysmod', 'aria-label': 'Folder of the game' });
  const look = guard(async () => { found.replaceChildren(); found.replaceChildren(el('ul', { className: 'games' }, entry({ ...await call('look_at_game', { folder: path.value }), remembered: false }))); });
  path.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); look(); } };
  const choose = window.pywebview?.api?.choose_folder && el('button', { type: 'button', onclick: async () => { const f = await window.pywebview.api.choose_folder(); if (f) { path.value = f; look(); } } }, 'Choose');
  await show();
  if (state.project?.project !== p.project) return;    // looking for the games takes a moment, and in the meantime somebody chose another add-on
  await ask('Your games', [el('p', {}, 'Choose the game you want to play the add-on in. It is then checked for exactly that version. Choosing changes nothing in the game itself.'),
    p.target?.problem ? el('p', { className: 'problem' }, `The chosen game cannot be used: ${p.target.problem}.`) : null, list,
    field('Another folder', el('div', { className: 'line' }, path, choose || null, el('button', { type: 'button', onclick: look }, 'Look')), 'The folder named garrysmod, or the one around it.'), found],
  '', { cancel: 'Close', type: false, extra: p.target ? [el('button', { onclick: () => use('') }, `Make it for every build of ${GAMES[p.game]}`)] : [] });
}

// ---------------------------------------------------------------- left: list of parts

function drawList() {
  const p = state.project, i = item(), rows = [];
  if (!p) { $('list').replaceChildren(); return; }
  const row = (key, text, v = '', extra = '') => el('button', { className: `row ${extra}`, 'data-view': v, 'aria-current': state.row === key && (!v || state.view === v), onclick: guard(() => openRow(key, v || undefined)), title: text }, text);
  if (p.imported) {
    const file = (path, text) => el('button', { className: 'row', title: path, 'aria-current': state.tab === 'code' && state.file === path, onclick: guard(() => openFile(path)) }, text);
    for (const [kind, [title]] of Object.entries(THINGS)) {
      const mine = p.things.filter(t => t.kind === kind);
      if (mine.length) rows.push(el('h2', {}, title), ...mine.map(t => file(t.files[0], t.name || t.class)));
    }
    if (p.changed.length) rows.push(el('h2', {}, 'Changed files'), ...p.changed.slice(0, 50).map(f => file(f, f.split('/').slice(-2).join('/'))));
  }
  rows.push(el('h2', {}, p.imported ? 'New weapons and entities' : 'Weapons and entities'));
  if (p.items.length > 1) rows.push(el('select', { 'aria-label': 'Weapon or entity', onchange: guard(e => openItem(e.target.value)) }, p.items.map(x => el('option', { value: x.class, selected: x === i }, x.settings.print_name || x.class))));
  if (i) rows.push(row('settings', p.items.length > 1 ? 'Settings' : `${i.settings.print_name || i.class}`));
  rows.push(el('div', { className: 'add' }, el('button', { onclick: guard(() => newItem('weapon')) }, '+ Weapon'), el('button', { onclick: guard(() => newItem('entity')) }, '+ Entity')));
  const section = (v, title, main, shown) => {
    rows.push(el('h2', {}, title), row('main', main, v, shown ? '' : 'off'));
    for (const x of i.parts[WHERE[v]]) rows.push(row('part:' + x.name, x.name, v, `child ${x.settings.hide ? 'off' : ''}`));
    rows.push(el('div', { className: 'add' }, Object.entries(PART_NAMES).map(([type, name]) => el('button', { title: `Attach a ${name.toLowerCase()}`, 'data-view': v, onclick: single(() => addPart(type, v)) }, `+ ${name}`))));
  };
  if (i?.kind === 'weapon') {
    section('first', 'In your hands', 'View model', i.settings.view_show);
    section('third', 'Held by a player', 'World model', i.settings.world_show);
  } else if (i) section('entity', 'How it looks', 'Model', i.settings.show);
  renew($('list'), rows);
}

async function newItem(kind) {
  const { project } = state.project, name = el('input', { value: '', required: true }), cls = el('input', { placeholder: 'made from the name' });
  const ok = await ask(kind === 'weapon' ? 'Add a weapon' : 'Add an entity', [
    el('p', {}, kind === 'weapon' ? 'It starts as a working gun: left click shoots, right click throws a melon.' : 'It starts as a working crate that counts how often somebody uses it.'),
    field('Name in the game', name), field('Internal name', cls, 'Small letters, numbers and _. Leave it empty if you are not sure.')], 'Add');
  if (!ok) return;
  await flush();
  const p = await call('add_item', { project, kind, name: name.value, class_name: cls.value });
  if (state.project?.project !== project) return;    // somebody chose another add-on in the meantime
  adopt(p);
  await openItem(p.items.at(-1).class);
}

async function addPart(type, v) {
  const to = common(), i = item(), settings = {};
  let wanted = PART_NAMES[type];
  if (type === 'model') {
    const model = await pick('model', '');
    if (!model) return;
    settings.model = model;
    wanted = model.split('/').pop().replace('.mdl', '').replace(/[^\w -]+/g, '_').slice(0, 30);    // as check_part_name in studio/project.py wants it
    const { size } = await call('describe_model', { project: to.project, model });
    const fit = Math.max(0.05, Math.floor(Math.min(1, (v === 'entity' ? 30 : 9) / Math.max(size.forward, size.sideways, size.up, 1)) * 20) / 20);
    settings.size = [fit, fit, fit];    // small enough to see the weapon next to it
  }
  const names = (isOpen(to) ? item() : i).parts[WHERE[v]].map(x => x.name.toLowerCase());
  let name = wanted, n = 2;
  while (names.includes(name.toLowerCase())) name = `${wanted} ${n++}`;
  const { part: made } = await call('add_part', { ...to, type, where: WHERE[v], name, settings });
  if (!await reload()) return;    // first, because an older answer that is still on its way does not have the new part
  if (isOpen(to)) { state.row = 'part:' + made.name; state.view = state.tab = v; }
  await show();
}

// ---------------------------------------------------------------- middle: picture or code

function drawTabs() {
  const i = item(), tabs = !i ? [] : i.kind === 'weapon' ? ['first', 'third'] : ['entity'];
  renew($('views'), state.project ? [...tabs.map(v => [v, VIEWS[v]]), ['code', 'Lua files']].map(([v, text]) =>
    el('button', { role: 'tab', 'aria-selected': state.tab === v, onclick: guard(() => openTab(v)) }, text)) : []);
  $('stage').hidden = !i || state.tab === 'code';
  $('code').hidden = !state.project || state.tab !== 'code';
  $('welcome').hidden = !!i || state.tab === 'code';
  $('crosshair').hidden = state.tab !== 'first';
  $('tools').hidden = !i || view.flat;
  const mode = view.mode || 'translate';
  renew($('tools'), [['translate', 'Move'], ['rotate', 'Turn'], ['scale', 'Resize']].map(([m, text]) => el('button', { 'aria-pressed': m === mode, onclick: () => { view.setMode(m); drawTabs(); } }, text)));
  $('hint').textContent = view.flat || state.tab === 'first' ? '' : 'Drag to look around, wheel to get closer';
  if (!i) renew($('welcome'), welcome());
}

function welcome() {
  const start = el('div', { className: 'buttons' }, el('button', { className: 'main', onclick: working('', newProject) }, 'New add-on'), el('button', { onclick: guard(importAddon) }, 'Import an add-on'));
  return state.project ? [el('h1', {}, state.project.name), el('p', {}, 'This add-on is still empty. Add a weapon or an entity on the left. It works from the start, then you change it step by step.')]
    : [el('h1', {}, 'Make add-ons for Garry\'s Mod'), el('p', {}, 'Choose GMod 10, 12 or 13, start with a working weapon or entity, and change how it looks and what it does. An AI agent can work on the same add-on with you.'),
      el('p', {}, 'Or import a finished add-on, for example one of yours from the Workshop, to repair or change it.'), start];
}

async function openTab(tab) {
  if (tab !== 'code' && !await leaveCode()) return;
  state.tab = tab;
  if (tab !== 'code' && tab !== state.view) { state.view = tab; if (state.row !== 'settings') state.row = 'main'; }
  await draw(false);
}

const selectedKey = () => state.row.startsWith('part:') ? state.row.slice(5) : state.row === 'main' ? { first: 'view model', third: 'world model', entity: '' }[state.view] : '';

let pictures = 0;
async function drawStage(keep) {
  const turn = ++pictures;    // a slow one must not take the place of a newer one, and nobody wants to know what went wrong with it
  if (state.tab === 'code') return drawCode();
  if (!item()) return;
  const wanted = { ...common(), where: where() }, shown = same(state.shown, wanted), key = shown ? selectedKey() : '';
  if (!view.dragging && view.selected !== key) view.select(key);    // the arrows do not wait for the new picture, or somebody moves the wrong thing with them
  keep = keep && shown;
  const { drags } = view;
  let scene;
  try {
    scene = await (await api('scene', { ...common(), view: state.view })).json();
    if (turn !== pictures) return;
    if (await view.show(scene, state.project.project, selectedKey(), keep, drags)) state.shown = wanted;
  } catch (e) { if (turn === pictures) throw e; }
  if (turn !== pictures) return;
  const flat = view.flat ? ['This computer cannot show the 3D preview, so this is a still picture. Move things with the numbers on the right.'] : [];
  $('notes').replaceChildren(...[...new Set([...flat, ...scene.notes])].map(n => el('li', {}, n)));
}

// Some computers cannot draw in 3D, for example over a remote desktop. They get a still picture that the program draws, and everything else works.
function stillPicture() {
  const picture = el('img', { id: 'still', alt: 'Preview' });
  $('canvas').replaceWith(picture);
  let timer, turn = 0;
  addEventListener('resize', () => { clearTimeout(timer); timer = setTimeout(() => drawStage(true).catch(() => {}), 300); });
  return {
    dragging: false, mode: '', setMode() {}, forgetFiles() {}, select() {}, rename() {},
    async show() {
      const { clientWidth: w, clientHeight: h } = $('stage'), side = (n, most) => Math.max(64, Math.min(most, Math.round(n)));
      const mine = ++turn, drawn = await call('preview', { ...common(), view: state.view, width: side(w, 1600), height: side(h, 1200) }), old = picture.src;
      if (mine !== turn) return false;
      picture.src = URL.createObjectURL(drawn);
      if (old) URL.revokeObjectURL(old);
      return true;
    },
  };
}

function makeView(...a) {
  try { return new View(...a); } catch (e) { console.error(e); return { ...stillPicture(), flat: true }; }
}

export const view = makeView($('canvas'), api, {
  pick: guard(thing => openRow(thing.part ? 'part:' + thing.part : 'main')),
  moving: (thing, what) => { const to = whose(thing); if (isOpen(to)) showNumbers(thing, { ...settingsOf(to), ...dragged(thing, what) }); },
  moved: (thing, what) => {
    const to = whose(thing), settings = dragged(thing, what);
    if (!Object.keys(settings).length) return guard(refresh)();    // it stands where it was, and a picture that came in the meantime was not shown
    flush();
    note(to, settings);
    inTurn(() => (thing.part ? changePart : changeItem)(settings, to));
  },
});
// The part or the weapon that this thing in the picture is. Something else can be open by the time somebody lets go of it.
function whose(thing) {
  const { where, ...to } = state.shown, found = thing.part ? { ...to, where, name: thing.part } : to;
  return same(found, formOf.to) ? formOf.to : found;    // this one also gets a new name that is still on its way
}

const nameOf = (thing, what) => thing.part ? what : `${thing.setting}_${what}`;
const tidy = n => Math.max(0.001, Math.round(n * 1000) / 1000);
// The settings that a drag changes. What it leaves alone comes from the loaded add-on, because somebody can have typed a number since the picture was drawn.
function dragged(thing, { pos, angle, factor }) {
  const now = settingsOf(whose(thing)) || {}, old = what => now[nameOf(thing, what)], size = old('size'), out = {};
  if (pos) out[nameOf(thing, 'pos')] = pos.map((n, k) => n ?? old('pos')?.[k]);
  if (angle) out[nameOf(thing, 'angle')] = angle;
  if (factor && size) out[nameOf(thing, 'size')] = Array.isArray(size) ? size.map((n, k) => tidy(n * factor[k])) : tidy(size * factor[0]);
  return out;
}

function showNumbers(thing, settings) {
  for (const name of [nameOf(thing, 'pos'), nameOf(thing, 'angle')]) settings[name]?.forEach((v, k) => { const box = $(`f-${name}-${k}`); if (box) fill(box, Math.round(v * 100) / 100); });
}

// ---- Lua files

function setDirty(yes) {
  if (yes !== state.dirty) window.pywebview?.api?.unsaved?.(yes);    // then the program's own window asks before it closes
  state.dirty = yes;
}
addEventListener('beforeunload', e => {
  if (state.dirty) e.preventDefault();    // and so does a web browser
  closing = true;
  setTimeout(() => { closing = false; });    // they can still stay here
  for (const go of waiting) go();
  leaveHeld();
  document.activeElement?.blur();    // sends what was typed there
  flush();
});

async function leaveCode() {
  await saving;    // somebody can press Ctrl+S and then go on at once
  if (!state.dirty) return true;
  if (!confirm('Your changes in this file are not saved yet. Leave without saving?')) return false;
  setDirty(false);
  $('editor').value = state.saved;    // whoever cancels the next question is still here, and must see what is in the file
  $('code-state').textContent = '';
  return true;
}

async function drawCode() {
  const p = state.project, all = p.files.filter(f => TEXTS.test(f)), box = $('editor');
  const gone = state.dirty && !all.includes(state.file);    // the agent deleted it. What somebody typed stays, and saving makes the file again
  if (!gone && !all.includes(state.file)) state.file = all.find(f => f.includes(`/${state.item}/shared.lua`)) || p.things?.[0]?.files[0] || all[0] || '';
  // An imported add-on can have thousands of materials. The search finds those.
  const texts = all.length > 1000 ? all.filter(f => !/\.vmt$/i.test(f) || f === state.file) : all, rest = all.length - texts.length;
  $('files').replaceChildren(...(gone ? [el('option', { value: state.file, selected: true }, `${state.file} (deleted)`)] : []), ...texts.map(f => el('option', { value: f, selected: f === state.file }, f)), ...(rest ? [el('option', { disabled: true }, `and ${rest} materials, use the search`)] : []));
  box.disabled = $('save-file').disabled = !state.file;
  if (state.dirty) { $('code-state').textContent = 'Not saved yet'; return; }
  const file = state.file, place = `${p.project}/${file}`, text = file ? await call('read_file', { project: p.project, path: file }).catch(e => { box.disabled = $('save-file').disabled = true; return e.message; }) : '';
  if (p.project !== state.project?.project || file !== state.file || state.dirty && box.dataset.place === place) return;    // in the meantime another one was chosen, or somebody typed something in this one
  setDirty(false);
  state.saved = text;
  const [top, left] = box.dataset.place === place ? [box.scrollTop, box.scrollLeft] : [0, 0];
  if (box.value !== text || box.dataset.place !== place) { box.value = text; box.setSelectionRange(0, 0); }
  [box.scrollTop, box.scrollLeft, box.dataset.place] = [top, left, place];
  $('code-state').textContent = '';
  showNumber();
}
$('files').onchange = guard(async e => { const file = e.target.value; await openFile(file); if (state.file !== file) e.target.value = state.file; });

const showNumber = () => { $('line').textContent = state.file ? `Line ${$('editor').value.slice(0, $('editor').selectionStart).split('\n').length}` : ''; };
document.addEventListener('selectionchange', () => { if (document.activeElement === $('editor')) showNumber(); });

let jumped = 0;
function showLine(line) {
  jumped = Date.now();
  const box = $('editor'), lines = box.value.split('\n'), n = Math.min(line, lines.length) - 1, from = lines.slice(0, n).reduce((sum, l) => sum + l.length + 1, 0);
  box.focus();
  box.setSelectionRange(from, from + lines[n].length);
  box.scrollTop = (box.scrollHeight - 20) / lines.length * n - box.clientHeight / 3;    // 20: the free space above and below the text
  box.scrollLeft = 0;
  showNumber();
}

// ---- search in all files. An error message of the game names the file and the line. Enter opens that place, but nothing opens by itself:
// whoever pastes a message and then presses Enter would replace the line that is marked by then.

let searchTimer, searchTurn = 0;
const search = guard(async enter => {
  clearTimeout(searchTimer);
  if (!state.project) return;
  const typed = $('search').value.trim().toLowerCase().slice(0, 5000), turn = ++searchTurn, { project, files } = state.project;
  const show = rows => { $('hits').hidden = !rows.length; $('hits').replaceChildren(...rows); $('hits').scrollTop = 0; };
  if (!typed) return show([]);
  const row = (file, line, text) => el('li', {}, el('button', { type: 'button', onclick: guard(() => openFile(file, line)) }, line ? `${file}, line ${line}` : file, text ? el('small', {}, text) : null));
  const isIn = (text, file, before) => text.endsWith(file) && before.test(text.slice(0, -file.length));
  const named = text => files.find(f => isIn(text, f.toLowerCase(), /^$|[\s/[("'@]$/)) ||
    files.find(f => /^(lua|gamemodes)\//.test(f) && isIn(text, f.toLowerCase().replace(/^\w+\//, ''), /^$|[\s[("'@]$/));    // some games leave the first folder out. Then nothing stands before it, or it is a file of another add-on
  const places = [...typed.replace(/\\/g, '/').matchAll(/([^:"\]]*\.lua):(\d+)/g)].slice(0, 50).map(m => ({ text: m[1], file: named(m[1]), line: Number(m[2]) })), here = places.filter(p => p.file);
  if (here.length && enter === true) { show([]); return openFile(here[0].file, here[0].line); }
  if (here.length) return show([el('p', {}, 'This message names a place in this add-on. Press Enter to open it.'), ...new Map(here.map(p => [`${p.file}:${p.line}`, row(p.file, p.line)])).values()]);
  if (places.length) return show([el('p', {}, `The mistake is in ${places[0].text.trim().replace(/^\[+/, '')}, line ${places[0].line}. This add-on has no such file, so it is in another one.`)]);
  const words = typed.split(/\s+/), names = files.filter(f => TEXTS.test(f) && words.every(w => f.toLowerCase().includes(w)));
  const found = await call('search_files', { project, text: typed, limit: 200 });
  if (turn !== searchTurn) return;
  show([el('p', {}, found.total > found.found.length ? `${found.found.length} of ${found.total} places shown. More words make the list shorter.` : `Found in ${found.total} ${found.total === 1 ? 'line' : 'lines'}${names.length ? ` and ${names.length} file name${names.length === 1 ? '' : 's'}` : ''}`),
    ...names.slice(0, 20).map(f => row(f, 0)), ...found.found.map(h => row(h.file, h.line, h.text))]);
});
$('search').oninput = () => { clearTimeout(searchTimer); searchTimer = setTimeout(search, 300); };
$('search').onkeydown = e => {
  if (e.key !== 'Enter') return;
  e.preventDefault();    // or this Enter replaces the line that the search marks in the file
  if (!e.repeat) search(true);
};

$('editor').oninput = () => { setDirty(true); $('code-state').textContent = 'Not saved yet'; };
$('editor').onkeydown = e => {
  if (e.key === 'Tab' && !e.shiftKey && !e.ctrlKey) { e.preventDefault(); document.execCommand('insertText', false, '\t'); }
  if (e.key === 'Enter' && Date.now() - jumped < 1000) { e.preventDefault(); if (e.repeat) jumped = Date.now(); }    // still meant for the search field
};
let saving = Promise.resolve();    // one after the other
const saveCode = () => saving = saving.then(guard(async () => {
  if (!state.file || !state.dirty) return;
  const place = { project: state.project.project, path: state.file }, text = $('editor').value, old = state.saved, now = await call('read_file', place).catch(() => old);
  if (now !== old && !confirm('Somebody else has changed this file since you opened it, for example the AI agent. Save your text over it? "Undo" brings the other version back.')) return;
  await call('write_file', { ...place, text });
  if (state.project?.project === place.project && state.file === place.path) {    // somebody can type or choose another file while this one is being saved
    state.saved = text;
    setDirty($('editor').value !== text);
  }
  toast(`Saved ${place.path}`);
  guard(refresh)();    // whoever waits for the saving does not have to wait for this
}));
$('save-file').onclick = saveCode;
$('new-file').onclick = guard(async () => {
  const { project } = state.project, box = el('input', { value: `lua/autorun/${project}.lua`, required: true }), here = () => state.project?.project === project;
  if (!await leaveCode() || !await ask('New file', [field('Place in the add-on', box, 'For example lua/autorun/my_addon.lua, which runs by itself on server and players.')], 'Create')) return;
  const path = box.value.replace(/\\/g, '/').trim().replace(/^\/+|\/+$/g, ''), { files } = await call('get_project', { project });    // as Project.path in studio/project.py reads it
  if (files.some(f => f.toLowerCase() === path.toLowerCase())) throw new Error('This file is already there.');
  const { written } = await call('write_file', { project, path, text: '' });
  if (here() && await leaveCode() && here()) state.file = written;    // somebody can type on in the old one until the new one is there
  await refresh();
});
$('import-file').onclick = guard(async () => {
  const from = el('input', { required: true, placeholder: 'C:\\models\\w_my_gun.mdl' }), to = el('input', { required: true, placeholder: 'models/weapons/w_my_gun.mdl' });
  const choose = window.pywebview?.api?.choose_file && el('button', { type: 'button', onclick: async () => { const f = await window.pywebview.api.choose_file(); if (f) { from.value = f; to.value = suggest(f); } } }, 'Choose');
  const file = () => from.value.trim().replace(/^"|"$/g, '');    // "Copy as path" of Windows puts these around it
  let own = false;    // somebody has typed the place themselves
  from.oninput = () => { if (!own) to.value = file() && suggest(file()); };
  to.oninput = () => { own = !!to.value; };
  const { project } = state.project;
  if (!await ask('Add a file from this computer', [field('File', el('div', { className: 'line' }, from, choose || null)), field('Place in the add-on', to, 'A model needs its .mdl, .vvd, .vtx and .phy files, all in the same place.')], 'Add')) return;
  await call('import_file', { project, source: file(), path: to.value });
  forgetFiles();
  await refresh();
  toast(`Added ${to.value}`);
});
function suggest(file) {
  const name = file.split(/[\\/]/).pop().toLowerCase(), folder = { mdl: 'models', vvd: 'models', vtx: 'models', phy: 'models', vtf: 'materials', vmt: 'materials', wav: 'sound', mp3: 'sound', lua: 'lua/autorun' }[name.split('.').pop()] || 'models';
  const inside = file.replace(/\\/g, '/').toLowerCase().match(/(?:^|\/)((?:models|materials|sound|lua)\/.+)$/);
  return inside ? inside[1] : `${folder}/${name}`;
}

// ---------------------------------------------------------------- right: settings

const field = (label, input, help) => el('div', { className: 'field' }, el('label', {}, label, input), help ? el('small', {}, help) : null);
let queue = {}, queueTimer, sending = Promise.resolve(), refused = 0;    // refused: when the program last said no to a change

// Collect quick changes, so that moving a slider does not send a hundred requests. send belongs to one form, see drawForm.
function later(send, values, pause = 120) {
  if (queue.send && queue.send !== send) flush();
  queue = { send, values: { ...queue.values, ...values } };
  changes++;
  clearTimeout(queueTimer);
  queueTimer = setTimeout(flush, pause);
}

// Send what still waits. Whatever needs the newest settings waits for this first.
function flush() {
  clearTimeout(queueTimer);
  const { send, values } = queue;
  queue = {};
  if (send && Object.keys(values).length) inTurn(() => send(values));
  else if (send) afterChange();    // what was typed is not finished yet, but reload() can have left out an answer because of it
  return sending;
}
// What the program may refuse is sent alone, because it refuses everything that comes with it.
function alone(send, values) {
  flush();
  later(send, values);
  return flush();
}
// Nothing overtakes a change that is still on its way. waiting: what has not begun yet. Whoever closes the window does not wait for it, see beforeunload.
const waiting = new Set();
function inTurn(job) {
  changes++;
  let begun;
  const go = () => { waiting.delete(go); return begun ??= guard(async () => { try { await job(); } catch (e) { refused = Date.now(); throw e; } })(); };
  waiting.add(go);
  return sending = closing ? go() : sending.then(go);
}
// The same for a button that goes on with the add-on. False: a setting that somebody typed just before was refused. They must be able to read why.
async function settled() {
  const since = Date.now() - 1000;
  await flush();
  return refused < since;
}

const thisPart = () => ({ ...common(), where: where(), name: state.row.slice(5) });
// Write it into the loaded add-on as well, so that the next change starts from there. If the program refuses it, the next answer puts it right.
const note = (to, settings) => { Object.assign(settingsOf(to) || {}, settings); };
async function changeItem(settings, to) { await call('change_item', { ...to, settings }); afterChange(); }
async function changePart(settings, to) { await call('change_part', { ...to, settings }); afterChange(); }
// Never two at a time, and of many quick ones only the first and the newest.
const newest = job => {
  let busy = false, again = false;
  return async () => {
    again = busy;
    if (busy) return;
    busy = true;
    try { do { again = false; await job(); } while (again); } finally { busy = false; }
  };
};
// Show what came out of a change. The lists and numbers do not wait for the picture, which can take seconds, and the next change waits for neither.
const nextPicture = guard(newest(() => drawStage(true)));
const afterChange = guard(newest(() => refresh(true, () => { nextPicture(); })));

async function boneList() {
  const key = `${where()} ${state.view === 'third' ? '' : item().settings[state.view === 'first' ? 'view_model' : 'model']}`;
  const known = state.bones;    // a new one takes its place when another thing is opened
  return known[key] ??= await call('list_bones', { ...common(), where: where() }).catch(() => []);
}

let formOf = {};    // what the settings on the right belong to
const sameForm = (key, to) => formOf.key === key && JSON.stringify(formOf.to) === JSON.stringify(to);
function putForm(rows, key, to) {
  const form = $('form');
  if (!sameForm(key, to)) {
    if (form.contains(document.activeElement)) document.activeElement.blur();    // sends what was typed there, and it belongs to the other one
    form.replaceChildren();
    formOf = { key, to };
  } else if (upTo !== changes) return;    // something newer was typed. When that is stored, this is drawn again
  renew(form, rows);
}

async function drawForm() {
  const i = item(), p = part(), turn = state.formTurn = (state.formTurn || 0) + 1;
  if (!i) return putForm(state.project ? projectForm() : [], 'project', state.project?.project);
  // Somebody types and then clicks on another part or opens another add-on: the change arrives when that one is open already, but it belongs to this one.
  const key = p ? `part ${p.type}` : `${state.row} ${state.view}`, now = p ? thisPart() : common(), to = sameForm(key, now) ? formOf.to : now;    // old rows stay, so the new ones need the same to
  const kind = p ? p.type : i.kind, send = settings => p ? changePart(settings, to) : changeItem(settings, to), place = () => settingsOf(to);
  state.fields[kind] ??= await call('describe_settings', { kind });
  const fields = state.fields[kind], out = [];
  if (p) {
    out.push(el('h2', {}, p.name), field('Name', el('input', { id: 'f-new-name', value: p.name, onchange: e => {
      const new_name = e.target.value;
      flush();
      inTurn(async () => {
        const { part: made } = await call('change_part', { ...to, new_name }), old = to.name;
        for (const x of itemOf(to)?.parts[to.where] || []) {
          if (x.name === old) x.name = made.name;
          if (x.settings.rel === old) x.settings.rel = made.name;
        }
        if (same(state.shown, { ...to, name: undefined })) view.rename(old, made.name);
        if (isOpen(to)) state.row = 'part:' + made.name;
        to.name = made.name;    // the form stays open, and what somebody types into it next belongs to the new name
        afterChange();
      });
    } })));
    out.push(...await inputs(fields, p.settings, Object.keys(fields).filter(k => k !== 'rel'), send, place, p));
    const buttons = [el('button', { onclick: single(() => copyPart(to)) }, i.kind === 'weapon' ? (state.view === 'first' ? 'Copy to the held weapon' : 'Copy to your hands') : 'Copy'),
      el('button', { onclick: single(async () => { await flush(); await call('remove_part', to); if (isOpen(to)) state.row = 'main'; await refresh(); toast(`Removed ${to.name}. "Undo" brings it back.`); }) }, 'Remove')];
    out.push(el('div', { className: 'buttons' }, buttons));
  } else {
    const groups = state.row === 'settings' ? ['General', 'Handling', 'Left click', 'Right click'] : i.kind === 'entity' ? ['Look'] : [state.view === 'first' ? 'View model' : 'World model'];
    out.push(el('h2', {}, state.row === 'settings' ? i.settings.print_name || i.class : i.kind === 'entity' ? 'Model' : groups[0]));
    for (const g of groups) {
      const names = Object.keys(fields).filter(k => fields[k].group === g);
      if (!names.length) continue;
      if (groups.length > 1) out.push(el('h3', {}, g));
      out.push(...await inputs(fields, i.settings, names, send, place));
    }
    if (state.row === 'main' && state.view === 'first') out.push(el('p', { className: 'field' }, el('small', {}, 'Bigger or smaller? Use View FOV, or move the model forward or back.')));
    if (state.row === 'settings') {
      out.push(el('div', { className: 'buttons' }, el('button', { onclick: single(removeItem) }, `Remove this ${i.kind}`)), el('h3', {}, 'Whole add-on'), ...projectForm());
    }
  }
  if (turn === state.formTurn) putForm(out, key, to);
}

function projectForm() {
  const p = state.project;
  const send = async values => { await call('change_project', { project: p.project, ...values }); afterChange(); guard(loadProjects)(); };
  const row = (label, name, value, help) => {
    const { on } = typing(send, name, v => name !== 'name' || !!v.trim(), () => state.project?.project !== p.project ? undefined : name === 'name' ? state.project : state.project.info);
    const box = el('input', { id: `f-project-${name}`, value, maxLength: 5000, ...on(() => box.value) });
    return field(label, box, help);
  };
  const from = p.imported && el('p', { className: 'field' }, el('small', {}, p.imported.id ? `Imported from the Workshop, number ${p.imported.id}` : `Imported from ${p.imported.from}`));
  return [row('Add-on name', 'name', p.name), row('Author', 'author', p.info.author), row('Version', 'version', p.info.version), row('Description', 'description', p.info.description), from].filter(Boolean);
}

async function removeItem() {
  const to = common(), i = item();
  await flush();
  await call('remove_item', to);
  await refresh();
  toast(`Removed ${i.settings.print_name || i.class}. "Undo" brings it back.`);
}

async function copyPart(from) {
  const to = { view: 'world', world: 'view', entity: 'entity' }[from.where];
  await flush();
  const { part: made } = await call('copy_part', { ...from, to });
  await refresh();
  if (isOpen({ project: from.project, item: from.item })) await openRow('part:' + made.name, { view: 'first', world: 'third', entity: 'entity' }[to]);
}

const fill = (box, value) => { if (box === unsent) unsent = undefined; box.value = value; };
// Does the program take this? As in studio/fields.py
const takes = (f, v) => f.kind === 'text' || [v].flat().every(n => Number.isFinite(n) && (!f.options || n >= f.options[0] && n <= f.options[1]) && (f.kind !== 'integer' || Number.isInteger(n)));

// What somebody types into one field is sent after a short pause, so that the picture follows. But who types 0.5 begins with 0, and 150 begins with 15.
// What the program does not take is only sent when they leave the field: then it says what is wrong, and what was there before comes back. place: where it stands in the loaded add-on.
function typing(send, name, good, place) {
  let before, waits = false;
  const now = () => place()?.[name];
  const change = (v, pause) => { later(send, { [name]: v }, pause); Object.assign(place() || {}, { [name]: v }); };    // as note() does it
  const typed = v => {
    before ??= { value: now(), begun: false };
    waits = !good(v);
    if (waits && queue.send !== send) return;
    before.begun = true;
    if (waits) delete queue.values[name];    // it was only the beginning of this
    else change(v, 300);
  };
  const left = v => {
    const old = before;
    before = undefined;
    if (!waits) return;
    waits = false;
    if (!closing && (typeof v === 'string' || [v].flat().every(Number.isFinite))) alone(send, { [name]: v });
    if (old?.begun) change(old.value); else guard(refresh)();
  };
  return { change, now, on: read => ({ oninput: () => typed(read()), onchange: () => left(read()), onblur: () => { before = undefined; } }) };
}

async function inputs(fields, values, names, send, place, p) {
  const out = [];
  for (const name of names) {
    const f = fields[name], value = values[name], id = `f-${name}`, { change, now, on } = typing(send, name, v => takes(f, v), place);
    if (name === 'bone') { out.push(await attachedTo(values, send, p)); continue; }
    const numbers = (labels, step, axes = '') => el('div', { className: 'three' }, labels.map((text, k) => {
      const box = el('input', { type: 'number', id: `${id}-${k}`, step, value: Math.round(value[k] * 1000) / 1000, ...on(() => (now() || value).map((n, j) => j === k ? box.valueAsNumber : n)) });
      return el('label', { className: axes ? `axis-${axes[k]}` : '' }, text, box);
    }));
    let input, plain = false;
    if (f.kind === 'bool') input = el('label', { className: 'check' }, el('input', { type: 'checkbox', checked: value, onchange: e => change(e.target.checked) }), f.label);
    else if (f.kind === 'choice') input = el('select', { id, onchange: e => change(e.target.value) }, f.options.map(o => el('option', { value: o, selected: o === value }, name === 'spawn' ? { everyone: 'Everyone', admins: 'Only admins', nobody: 'Nobody, hidden' }[o] : o)));
    else if (f.kind === 'number' || f.kind === 'integer') {
      const step = f.kind === 'integer' ? 1 : { view_fov: 1, spread: 0.005, size: 0.05, world_size: 0.05, delay: 0.05, throw_delay: 0.05, throw_force: 50 }[name] || 1;
      const box = el('input', { type: 'number', id, step: f.kind === 'integer' ? 1 : 'any', min: f.options?.[0], max: f.options?.[1], value, ...on(() => { if (slider && Number.isFinite(box.valueAsNumber)) slider.value = box.value; return box.valueAsNumber; }) });
      const range = { view_fov: [10, 140], world_size: [0.1, 4], size: name === 'size' && p?.type === 'text' ? [0.01, 0.5] : [0.1, 4] }[name];
      const slider = range && el('input', { type: 'range', id: `${id}-slider`, min: range[0], max: range[1], step: p?.type === 'text' ? 0.005 : step, value, 'aria-label': f.label, oninput: e => { box.value = e.target.value; change(e.target.valueAsNumber); } });
      if (slider) { box.style.width = '80px'; slider.style.flex = '1'; }
      input = slider ? el('div', { className: 'line' }, slider, box) : box;
    } else if (f.kind === 'vector' && name === 'size') {
      const same = value[0] === value[1] && value[1] === value[2];
      input = el('div', {}, numbers(['Forward', 'Sideways', 'Up'], 0.05, 'xyz'), el('div', { className: 'line' }, el('input', { type: 'range', id: `${id}-slider`, min: 0.05, max: 4, step: 0.05, value: value[0], disabled: !same, 'aria-label': 'All sizes together', style: 'width:100%',
        oninput: e => { const n = e.target.valueAsNumber; [0, 1, 2].forEach(k => { $(`${id}-${k}`).value = n; }); change([n, n, n]); } })));
      plain = true;
    } else if (f.kind === 'vector') { input = numbers(['Forward', 'Right', 'Up'], 0.5, 'xyz'); plain = true; }
    else if (f.kind === 'angle') { input = numbers(['Up/down', 'Left/right', 'Roll'], 5, 'yzx'); plain = true; }
    else if (f.kind === 'pair') { input = numbers(['Width', 'Height'], 1); plain = true; }
    else if (f.kind === 'color') {
      const hex = '#' + value.slice(0, 3).map(n => n.toString(16).padStart(2, '0')).join('');
      const colour = el('input', { type: 'color', id: `${id}-colour`, value: hex, 'aria-label': 'Colour' }), strength = el('input', { type: 'range', id: `${id}-strength`, min: 0, max: 255, value: value[3], 'aria-label': 'Strength', style: 'flex:1' });
      colour.oninput = strength.oninput = () => change([1, 3, 5].map(n => parseInt(colour.value.slice(n, n + 2), 16)).concat(strength.valueAsNumber));
      input = el('div', { className: 'line' }, colour, strength, el('span', {}, 'strength'));
      plain = true;
    } else if (f.kind === 'bodygroups') {
      const m = await call('describe_model', { project: state.project.project, model: values.model }).catch(() => ({ bodygroups: [] }));
      const groups = m.bodygroups.filter(g => g.choices > 1);
      if (!groups.length) continue;
      const chosen = () => {    // as the fields show it, because the choice before this one can still be on its way
        const old = now() || {};
        return { ...old, ...Object.fromEntries(boxes.map(b => [b.dataset.group, Number(b.value)]).filter(([g, n]) => n || g in old)) };
      };
      const boxes = groups.map(g => el('select', { 'data-group': g.number, onchange: () => change(chosen()) }, Array.from({ length: g.choices }, (_, n) => el('option', { value: n, selected: (value[g.number] || 0) === n }, `Choice ${n + 1}`))));
      input = el('div', {}, groups.map((g, k) => field(g.name, boxes[k])));
      plain = true;
    } else {
      const path = f.kind !== 'text' || name === 'throw_model';    // half a path is a mistake
      const box = el('input', { id, value, maxLength: 300, spellcheck: false, ...(path ? { 'data-path': '', onchange: e => alone(send, { [name]: e.target.value }) } : on(() => box.value)) });
      const pickable = ['model', 'material', 'sound'].includes(f.kind) ? f.kind : name === 'throw_model' ? 'model' : '';
      input = pickable ? el('div', { className: 'line' }, box, el('button', { onclick: guard(async e => { e.preventDefault(); const v = await pick(pickable, box.value, name); if (v) { fill(box, v); change(v); flush(); } }) }, 'Choose')) : box;
    }
    out.push(el('div', { className: 'field' }, f.kind === 'bool' ? input : plain ? [el('span', { className: 'label' }, f.label.replace(/ \(.*\)$/, '')), input] : el('label', {}, f.label, input), f.help && f.kind !== 'color' ? el('small', {}, f.help) : null));
  }
  return out;
}

async function attachedTo(values, send, p) {
  const all = item().parts[where()], follows = x => { for (let n = 0; x && n <= all.length; n++) { if (x.name === p.name) return true; x = all.find(y => y.name === x.settings.rel); } return false; };
  const others = all.filter(x => !follows(x)), now = values.rel ? 'rel:' + values.rel : 'bone:' + values.bone, bones = await boneList();
  const option = (v, text) => el('option', { value: v, selected: v === now }, text);
  const known = !values.bone || values.rel || bones.some(b => b.toLowerCase() === values.bone.toLowerCase());
  return field('Attached to', el('select', { id: 'f-bone', onchange: e => { const [k, ...v] = e.target.value.split(':'); alone(send, { bone: k === 'bone' ? v.join(':') : '', rel: k === 'rel' ? v.join(':') : '' }); } },
    option('bone:', state.view === 'entity' ? 'The model itself' : 'The model itself (no bone)'), known ? null : option(now, `${values.bone} (missing here)`),
    others.length ? el('optgroup', { label: 'Other parts' }, others.map(x => option('rel:' + x.name, x.name))) : null,
    el('optgroup', { label: state.view === 'third' ? 'Bones of the player' : 'Bones of the model' }, bones.map(b => option('bone:' + (values.bone.toLowerCase() === b.toLowerCase() ? values.bone : b), b.replace(/^ValveBiped\./, ''))))),
    'The part moves together with it.');
}

// ---------------------------------------------------------------- dialogs

// Show a dialog and wait. Resolves to true for the main button.
let closed = () => {};
const shut = () => { $('dialog').close(); closed(); };    // the browser itself says it only when it draws the next picture. By then the next dialog may be open.
function ask(title, body, ok, { wide = false, extra = [], cancel = 'Cancel', type = true } = {}) {
  const d = $('dialog');
  if (d.open) return Promise.resolve(false);    // this one comes late, and somebody has opened another one in the meantime. Who goes from one to the next shuts the first
  closed();
  return new Promise(done => {
    let result = false;
    closed = () => done(result);
    const form = el('form', { method: 'dialog', className: 'body', onsubmit: e => { e.preventDefault(); result = true; shut(); } }, body, el('button', { hidden: true }));
    const submit = ok && el('button', { className: 'main', onclick: () => form.requestSubmit() }, ok);
    d.className = wide ? 'wide' : '';
    d.replaceChildren(el('h2', {}, title), form, el('div', { className: 'end' }, extra, el('button', { onclick: shut }, cancel), submit || null));
    d.onclose = () => { if (!d.open) closed(); };
    d.showModal();
    const first = form.querySelector('input:not([type=hidden]), select');
    if (type) { first?.focus(); first?.select?.(); }
  });
}

// Choose a model, material or sound from the installed games.
async function pick(kind, now, purpose = '') {
  const start = { view_model: 'weapons/v_', world_model: 'weapons/w_' }[purpose] || (kind === 'material' && where() && part()?.type === 'sprite' ? 'sprites/' : '');
  const search = el('input', { type: 'search', value: start, placeholder: 'Words from the name, for example: weapons shotgun' });
  const results = el('div', { className: 'results' }), picture = el('img', { alt: '' }), about = el('p', {}, 'Choose something on the left to see it.');
  const count = el('small', {});
  let chosen = '', turn = 0;
  const choose = guard(async (file, button) => {
    chosen = file.path;
    results.querySelector('[aria-current=true]')?.setAttribute('aria-current', 'false');
    button.setAttribute('aria-current', 'true');
    about.replaceChildren(file.path, el('br'), `From ${file.from}${file.note ? ': ' + file.note : ''}.`);
    if (kind === 'sound') return;
    const mine = ++turn;
    let blob = null;
    if (kind === 'model') blob = await call('show_model', { model: file.path, project: state.project.project });
    else { const m = await (await api('material', { project: state.project.project, name: file.path })).json(); if (m.texture) blob = await (await api('texture', { project: state.project.project, path: m.texture })).blob(); }
    if (mine === turn && blob) { URL.revokeObjectURL(picture.src); picture.src = URL.createObjectURL(blob); }
  });
  const list = guard(async () => {
    const mine = ++turn, found = await call('find_game_files', { kind, search: search.value, project: state.project.project, limit: 200 });
    if (mine !== turn) return;
    count.textContent = found.total > found.files.length ? `${found.files.length} of ${found.total} shown. More words make the list shorter.` : `${found.total} found`;
    if (!found.total) results.replaceChildren(el('p', {}, 'Nothing has this in its name. Try another or a shorter word, in English.'));
    else results.replaceChildren(...found.files.map(f => el('button', { type: 'button', onclick: e => choose(f, e.currentTarget), ondblclick: () => $('dialog').querySelector('form').requestSubmit() }, f.path.replace(/^(models|materials|sound)\//, ''), el('small', {}, f.from))));
  });
  let timer;
  search.oninput = () => { clearTimeout(timer); timer = setTimeout(list, 200); };
  search.onkeydown = e => { if (e.key === 'Enter') e.preventDefault(); };
  list();
  const ok = await ask(`Choose a ${kind}`, [el('div', { className: 'field' }, search), el('div', { className: 'picker' }, el('div', {}, results, count), el('div', {}, kind === 'sound' ? null : picture, about))], 'Use it', { wide: true });
  if (!ok || !chosen) return '';
  return kind === 'sound' ? chosen.replace(/^sound\//, '') : kind === 'material' ? chosen.replace(/^materials\/|\.vmt$/g, '') : chosen;
}

async function newProject() {
  if (!await leaveCode()) return;
  const status = await call('program_status');
  const mine = (await call('list_games')).filter(g => g.can_make);
  const name = el('input', { required: true, placeholder: 'Melon Cannon' }), game = el('select', {},
    mine.length ? el('optgroup', { label: 'Games on this computer' }, mine.map(g => el('option', { value: g.folder }, g.version))) : null,
    el('optgroup', { label: 'Every build of a version' }, Object.entries(GAMES).map(([v, t]) => el('option', { value: v }, t))));
  const kind = el('select', {}, el('option', { value: 'weapon' }, 'A weapon'), el('option', { value: 'entity' }, 'An entity (a thing you can spawn)')), author = el('input', { value: status.settings.author, placeholder: 'Your name' });
  if (!await ask('New add-on', [field('Name', name), field('Game', game, 'Each version needs its own code. An add-on for one does not run in the others.'), field('Start with', kind), field('Author', author, 'Shown to players.')], 'Create')) return;
  if (author.value !== status.settings.author) await call('change_program_settings', { settings: { author: author.value } });
  const made = await call('create_project', { name: name.value, author: author.value, ...(GAMES[game.value] ? { game: game.value } : { game_folder: game.value }) });
  await call('add_item', { project: made.project, kind: kind.value, name: name.value });
  await loadProjects(made.project);
  await openProject(made.project);
}

async function makeAddon() {
  const { project, name, target, imported: old } = state.project;
  if (!await settled()) return;
  if (state.dirty) await saveCode();
  if (state.dirty) return;    // it could not be saved, and the add-on would be made without the last changes
  toast('Making the add-on', false, 600);
  const r = await call('make_addon', { project }), there = target && !target.problem ? (await call('list_installed', { project })).find(i => i.there && i.game_folder.toLowerCase() === target.folder.toLowerCase()) : null;
  $('toast').className = '';
  const here = state.project?.project === project;
  if (!here || $('dialog').open) return toast(`${name} is made. ${here ? 'Press' : 'Open it and press'} "Make add-on" once more to see what the check says.`, false, 7);
  const problems = new Map();    // the same one in many lines of a file is one entry
  for (const p of r.problems) {
    const key = JSON.stringify([p.level, p.file, p.builds, p.text]);
    if (problems.has(key)) problems.get(key).lines.push(p.line); else problems.set(key, { ...p, lines: [p.line] });
  }
  const inLines = ({ lines }) => !lines[0] ? '' : lines.length === 1 ? `, line ${lines[0]}` : `, lines ${lines.slice(0, 5).join(', ')}${lines.length > 5 ? ` and ${lines.length - 5} more` : ''}`;
  const open = p => state.project.files.includes(p.file) && TEXTS.test(p.file) ? el('button', { type: 'button', onclick: next(() => openFile(p.file, p.line)) }, 'Open') : null;
  const line = p => el('li', { className: p.level }, open(p), el('b', {}, [p.level === 'error' ? 'Error' : 'Warning', p.file && ` in ${p.file}`, inLines(p), p.builds !== 'all' ? ` (only in build ${p.builds})` : ''].filter(Boolean).join('')), p.text);
  const put = () => inGame('put_into_game', { project }, !r.ok), copying = 'Copying the files';
  await ask(r.ok ? 'The add-on is ready' : 'The add-on has errors', [
    el('p', {}, r.ok ? `Checked for ${r.checked_for}. ${!r.warnings ? 'Nothing wrong was found.' : old ? 'Please read the warnings. A function that the program does not know can come from another add-on that this one needs, such as a weapon base.' : 'Please read the warnings.'}` : `Checked for ${r.checked_for}. ${old ? 'Fix the errors, or let an AI agent do it. But the check can be wrong about an add-on that was made somewhere else. If this one has always worked, you can put it into the game anyway.' : 'It will probably not work until the errors are fixed. An AI agent can do that.'}`),
    el('ul', { className: 'problems' }, [...problems.values()].slice(0, 200).map(line)), problems.size > 200 ? el('p', {}, `And ${problems.size - 200} more.`) : null,
    el('p', {}, there ? `It is already in your game, ${target.version}. You can put the new version there.` : target && !target.problem && !r.ok && !old ? `When the errors are fixed, the program can put it into your game, ${target.version}.` : target && !target.problem ? `The program can put it into your game, ${target.version}. It uses its own folder there and does not touch other add-ons.` :
      'Copy this folder into garrysmod/addons of the game. Or press "Choose your game" at the top, then the program does it for you.'), el('div', { className: 'copy' }, r.folder),
    el('p', {}, 'The check reads the files. Only the game itself can show if everything works.'),
    r.upload.length ? el('details', {}, el('summary', {}, 'Is it your own add-on? How to update it in the Workshop'),
      el('p', {}, 'This program uploads nothing. The tools of the game do that: start Steam, open Windows PowerShell and paste the first line. It packs the add-on. Then paste the second one, with your own words about what is new.'),
      r.upload.map(text => [el('div', { className: 'copy' }, text), copyButton(text)]).flat(), el('p', {}, 'If somebody else made the add-on, ask them first. The Workshop does not allow changed copies without the permission of the author.')) : null], '',
  { cancel: 'Close', extra: [there ? el('button', { onclick: working('Taking it out', () => inGame('take_out_of_game', there)) }, 'Take it out of the game') : null, el('button', { className: target ? '' : 'main', onclick: guard(() => api('open_folder', { folder: r.folder })) }, 'Open the folder'),
    (r.ok || old) && target && !target.problem ? el('button', { className: 'main', onclick: working(copying, put) }, `${there ? 'Update it in the game' : 'Put it into the game'}${r.ok ? '' : ' anyway'}`) : null].filter(Boolean) });
}

// Only ever starts with a click of the person at the window.
async function inGame(action, { project, game_folder }, anyway = false) {
  const asked = $('dialog').firstChild, put = action === 'put_into_game', r = await call(action, put ? { project, even_with_errors: anyway } : { project, game_folder });
  if (asked.isConnected) shut();
  if ($('dialog').open) return toast(`${put ? 'The add-on is now in' : 'The add-on was taken out of'} ${r.game}.`, false, 7);    // somebody has opened another one since then
  await ask(put ? (r.new ? 'It is in the game' : 'Updated in the game') : 'Taken out of the game', [
    el('p', {}, put ? (r.new ? `The add-on is now in ${r.game}.` : r.written.length || r.removed.length ? `${fileCount(r.written.length + r.removed.length)} changed in ${r.game}.` : `Nothing had changed since the last time in ${r.game}.`) : `${fileCount(r.removed.length)} ${r.removed.length === 1 ? 'was' : 'were'} removed from ${r.game}.`),
    r.note ? el('p', {}, r.note) : null, r.left_alone.length ? el('div', { className: 'copy' }, r.left_alone.join('\n')) : null, el('p', {}, r.next), el('div', { className: 'copy' }, r.folder)].filter(Boolean), '', { cancel: 'Close' });
}

// ---- finished add-ons, from the Workshop or from a folder

async function importAddon() {
  if (!await leaveCode()) return;
  const words = el('input', { type: 'search', placeholder: 'Words from the name, for example: ak47' }), list = el('ul', { className: 'found steady' }, el('p', {}, 'Looking for your add-ons'));
  const from = el('input', { placeholder: 'Number or address of its Workshop page, or a .gma file or folder', 'aria-label': 'The add-on' }), waiting = el('p', {}), start = el('button', { className: 'main' }, 'Import');
  const say = (text, problem = false) => { waiting.textContent = text; waiting.className = problem ? 'problem' : ''; };
  let all = null;
  const show = () => {
    const wanted = words.value.toLowerCase().split(/\s+/), found = (all || []).filter(a => wanted.every(w => `${a.id} ${a.title} ${a.type}`.toLowerCase().includes(w)));
    const row = a => el('li', {}, el('button', { type: 'button', disabled: !!a.problem, 'aria-current': from.value === a.id, onclick: () => { from.value = a.id; say(''); show(); } },
      a.title || `Number ${a.id}`, el('small', {}, a.problem ? `Cannot be used: ${a.problem}` : [a.type, a.day, `${a.megabytes || 'less than 0.1'} MB`].filter(Boolean).join(', '))));
    if (all) list.replaceChildren(...(found.length ? found.map(row) : [el('p', {}, all.length ? 'Nothing has these words in its name.' : 'There are no add-ons from the Workshop on this computer. Press Subscribe on the page of one, then start Garry\'s Mod once, so that Steam downloads it.')]));
  };
  words.oninput = show;
  words.onkeydown = e => { if (e.key === 'Enter') e.preventDefault(); };
  from.oninput = show;
  const bring = async () => {
    if (start.disabled) return;
    if (!from.value.trim()) return say('Choose an add-on first.', true);
    start.disabled = true;
    say('Copying the files. With a large add-on this takes a while.');
    try {
      const r = await call('import_addon', { source: from.value }), here = () => waiting.isConnected && $('dialog').open;
      await loadProjects(here() ? r.project : undefined);
      if (here()) await openProject(r.project);
      if (here()) next(() => showImported(r))();
      else toast(`${r.name} is imported.${state.project?.project === r.project ? '' : ' Choose it at the top.'}`);
    } catch (e) { say(e.message, true); } finally { start.disabled = false; }    // a toast would be behind the dialog
  };
  start.onclick = bring;
  from.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); bring(); } };
  const choose = kind => window.pywebview?.api?.[`choose_${kind}`] && el('button', { type: 'button', onclick: async () => { const f = await window.pywebview.api[`choose_${kind}`](); if (f) { from.value = f; show(); } } }, kind === 'file' ? 'Choose a file' : 'Choose a folder');
  ask('Import an add-on', [
    el('p', {}, 'The program makes a copy that you can repair or change. The add-on itself stays as it is. These are your add-ons from the Workshop:'),
    el('div', { className: 'field' }, words), list, field('Or another one', el('div', { className: 'line' }, from, choose('file') || null, choose('folder') || null), 'For example an add-on for GMod 10 or 12 from its folder.'), waiting],
  '', { cancel: 'Close', extra: [start] });
  try { all = await call('list_workshop_addons'); show(); } catch (e) { list.replaceChildren(el('p', { className: 'problem' }, e.message)); }
}

function showImported(r) {
  const inside = Object.entries(THINGS).map(([kind, [, many]]) => [r.things.filter(t => t.kind === kind).length, kind, many]).filter(([n]) => n).map(([n, one, many]) => `${n} ${n === 1 ? one : many}`);
  const signs = r.warning_signs?.points >= 4 ? r.warning_signs : null, names = rows => el('ul', { className: 'problems' }, rows.map(x => el('li', {}, x)));
  return ask(`Imported: ${r.name}`, [
    el('p', {}, `This copy has ${fileCount(r.files_in_all)}, ${r.megabytes} MB${inside.length ? `. In it: ${inside.join(', ')}` : ''}. The add-on itself stays as it is.`),
    signs ? el('p', { className: 'problem' }, `The program found warning signs in it. ${signs.advice}`) : null,
    r.damaged.length ? [el('p', { className: 'problem' }, 'These files are damaged. Unsubscribe and subscribe again, so that Steam downloads the add-on anew:'), names(r.damaged)] : null,
    r.left_out_in_all ? el('details', {}, el('summary', {}, `${r.left_out_in_all} ${r.left_out_in_all === 1 ? 'file was' : 'files were'} left out`), names(r.left_out.map(x => `${x.file}: ${x.why}`)),
      r.left_out_in_all > r.left_out.length ? el('p', {}, `And ${r.left_out_in_all - r.left_out.length} more.`) : null) : null,
    el('h3', {}, 'What now?'),
    el('p', {}, 'Does the game show an error message about this add-on? Paste it into the search field above the file and press Enter, then the program opens the right line. Or tell your AI agent what is wrong, it can work on this copy too. Then press "Make add-on".'),
    r.next ? el('p', {}, r.next) : null,
    el('p', {}, 'You can change it for yourself. If somebody else made it, ask them before you publish a changed copy.')].flat(), '',
  { cancel: 'Close', type: false, extra: signs ? [el('button', { className: 'main', onclick: next(async () => showSigns(await call('find_warning_signs', { folder: signs.folder }))) }, 'Show the warning signs')] : [] });
}

// ---- add-ons of other people. Their names, lines and hidden texts come from strangers, so they are only ever shown as text and never as a link.

async function checkAddon() {
  const list = el('ul', { className: 'found' }, el('p', {}, 'Looking for your games')), game = el('select', {}), path = el('input', { placeholder: 'C:\\Downloads\\some_addon', 'aria-label': 'Folder of the add-on' });
  const waiting = el('p', {}), place = el('small', {}), where = el('div', { className: 'field' }, el('label', {}, 'In the game', game), place);
  where.hidden = true;
  const say = (text, problem = false) => { waiting.textContent = text; waiting.className = problem ? 'problem' : ''; };
  const check = async folder => {
    if (!folder.trim()) return say('Give the folder of the add-on first.', true);
    say('Reading the add-on');
    try {
      const found = await call('find_warning_signs', { folder });
      if (waiting.isConnected && $('dialog').open) next(() => showSigns(found))();    // closed in the meantime: nobody wants to know any more
    } catch (e) { say(e.message, true); }    // a toast would be behind the dialog
  };
  const show = guard(async () => {
    place.textContent = game.value;
    say('');
    const all = await call('list_addons', { folder: game.value });
    list.replaceChildren(...(all.length ? all.map(a => el('li', {}, el('button', { type: 'button', onclick: () => check(a.folder) }, a.name))) : [el('p', {}, 'There are no add-ons in this game.')]));
  });
  game.onchange = show;
  path.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); check(path.value); } };
  const choose = window.pywebview?.api?.choose_folder && el('button', { type: 'button', onclick: async () => { const f = await window.pywebview.api.choose_folder(); if (f) { path.value = f; check(f); } } }, 'Choose');
  ask('Check an add-on', [
    el('p', {}, 'Is an add-on from somebody else harmless? The program reads its files and looks for what harmful add-ons do, such as backdoors and hidden code. It never runs them.'),
    where, list, field('Another folder', el('div', { className: 'line' }, path, choose || null, el('button', { type: 'button', onclick: () => check(path.value) }, 'Check')), 'The folder of one add-on. Unpack a ZIP file first, unpacking does not start anything.'), waiting],
  '', { cancel: 'Close', type: false });
  const mine = (await call('list_games')).filter(g => !g.missing);
  where.hidden = !mine.length;
  game.replaceChildren(...mine.map(g => el('option', { value: g.folder, title: g.folder }, g.version)));
  if (mine.length) await show(); else list.replaceChildren(el('p', {}, 'No Garry\'s Mod was found by itself. Give the folder of the add-on below.'));
}

const next = job => guard(async () => { shut(); await job(); });    // from one dialog to the next
const points = n => `${n} point${n === 1 ? '' : 's'}`;
const fileCount = n => `${n} file${n === 1 ? '' : 's'}`;

function showSigns(r) {
  const sign = (file, s) => {
    const lines = el('pre', { className: 'lines', hidden: true });
    const button = el('button', { type: 'button', onclick: guard(async () => {
      if (!lines.childNodes.length) {
        const text = await call('read_addon_lines', { folder: r.folder, file, line: s.line, around: 4 });
        lines.append(...text.split('\n').map(t => el('div', { className: parseInt(t, 10) === s.line ? 'here' : '' }, t)));
      }
      lines.hidden = !lines.hidden;
      button.textContent = lines.hidden ? 'Show' : 'Hide';
    }) }, 'Show');
    const isText = /\.(lua|txt|vmt|cfg|dat|ini|properties|res|vdf)$/i.test(file);
    return el('li', {}, `${isText ? `Line ${s.line}: ` : ''}${s.reason} (${points(s.points)})`, isText ? button : null, lines);
  };
  const entry = f => el('li', { className: f.points >= 8 ? 'error' : 'warning' }, el('b', {}, `${f.file}, ${points(f.points)}`), el('ul', { className: 'signs' }, f.signs.filter(s => s.points > 0).map(s => sign(f.file, s))),
    f.hidden_text ? el('div', {}, `Its hidden text says: "${f.hidden_text}"`) : null);
  return ask(`Warning signs in ${r.name}`, [
    el('p', { className: `verdict ${r.points >= 8 ? 'problem' : ''}` }, r.advice, r.points >= 4 ? ` The worst file has ${points(r.points)}.` : ''),
    r.points >= 4 ? el('p', {}, 'From 4 points on a file is worth a look, from 8 on the advice is to take the add-on out. A sign can have a harmless reason: a radio needs its website, and an admin tool may throw players out.') : null,
    r.points >= 8 ? el('p', {}, 'To take it out, close the game and delete this folder, or move it out of the game:') : null, r.points >= 8 ? el('div', { className: 'copy' }, r.folder) : null,
    r.files.length ? el('ul', { className: 'problems' }, r.files.map(entry)) : null,
    r.more_files ? el('p', {}, `And ${r.more_files} more files with signs.`) : null,
    r.not_read.length ? [el('h3', {}, 'Not checked'), el('ul', { className: 'problems' }, r.not_read.map(x => el('li', {}, `${x.file}: ${x.why}`))), r.not_read_in_all > r.not_read.length ? el('p', {}, `And ${r.not_read_in_all - r.not_read.length} more.`) : null] : null,
    el('p', {}, `${r.files_read} of ${r.files_in_all} files were read: the scripts and texts. Of models, pictures and sounds only the names count.`),
    r.notes.map(n => el('p', {}, n))].flat(2), '',
  { cancel: 'Close', type: false, extra: [el('button', { onclick: next(checkAddon) }, 'Check another'), el('button', { className: 'main', onclick: next(() => letAiExplain(r)) }, 'Let the AI explain it')] });
}

// The agent asks this program for the add-on, so nothing leaves the computer before the person speaks to the agent.
async function letAiExplain(r) {
  await api('let_ai_explain', { folder: r.folder });
  const text = 'Please explain the add-on that I checked in GMod Studio Plus. What does it do, what do the warning signs mean, and what should I do?';
  const copied = await navigator.clipboard.writeText(text).then(() => true, () => false);
  await ask('Let the AI explain it', [
    el('p', {}, copied ? 'This sentence is copied. Paste it into the chat with your AI agent, or say it in your own words:' : 'Say this to your AI agent, or something like it:'), el('div', { className: 'copy' }, text),
    el('p', {}, 'The agent then reads the warning signs and the lines around them with this program. So parts of the add-on go to the company that runs your AI. Nothing is sent before you ask it.'),
    el('p', {}, 'The points come from fixed rules and not from the AI. What the AI says is an opinion and can be wrong.')], '',
  { cancel: 'Close', extra: [el('button', { onclick: next(agentHelp) }, 'Connect an AI agent'), el('button', { onclick: next(() => showSigns(r)) }, 'Back to the signs')] });
}

async function helpPages() {
  const project = state.project?.project, pages = await call('list_help', project ? { project } : {}), list = el('nav', {}), page = el('div', { className: 'page', tabIndex: 0 });
  const search = el('input', { type: 'search', placeholder: 'Search, or a function name' });
  const game = state.project?.game || 'gmod12', first = game === 'gmod13' ? 'gmod13' : 'weapons-entities-tools';
  const open = guard(async name => {
    for (const b of list.children) b.setAttribute('aria-current', b.dataset.page === name);
    page.replaceChildren(...markdown(await call('read_help', { page: name }), open));
    page.scrollTop = 0;
  });
  list.replaceChildren(...pages.map(p => { const b = el('button', { type: 'button', className: 'row', title: p.about, onclick: () => open(p.page) }, p.title); b.dataset.page = p.page; return b; }));
  const look = guard(async () => {
    const words = search.value.trim();
    if (!words) return open(first);
    for (const b of list.children) b.setAttribute('aria-current', 'false');
    const out = [el('h1', {}, words)];
    if (/^[\w.:()]+$/.test(words)) {
      for (const [g, title] of Object.entries(GAMES)) {
        const r = await call('find_function', { name: words, game: g, ...(project ? { project } : {}) });
        if (r.found.length) out.push(el('h2', {}, title), el('ul', {}, r.found.map(f => el('li', {}, el('code', {}, f.name), ' ', f.about))));
        if (r.advice.length && g === game) out.push(...r.advice.map(a => el('p', {}, a)));
        if (!r.found.length && r.similar_names.length && g === game) out.push(el('p', {}, `Similar names: ${r.similar_names.join(', ')}`));
      }
    }
    const hits = await call('search_help', { words, ...(project ? { game } : {}) });
    out.push(el('h2', {}, hits.length ? 'In the pages' : 'Nothing in the pages'), el('ul', {}, hits.map(h => el('li', {}, h.page.startsWith('template') ? h.page : el('a', { href: '#', onclick: e => { e.preventDefault(); open(h.page); } }, pages.find(p => p.page === h.page)?.title || h.page), ': ', h.line.replace(/^\|\s*|\s*\|$/g, '').replace(/ \| /g, ', ').replace(/`/g, '')))));
    page.replaceChildren(...out);
  });
  let timer;
  search.oninput = () => { clearTimeout(timer); timer = setTimeout(look, 250); };
  search.onkeydown = e => { if (e.key === 'Enter') e.preventDefault(); };
  open(first);
  await ask('Help pages', [el('div', { className: 'book' }, el('div', { style: 'display:flex;flex-direction:column;gap:8px;min-height:0' }, search, list), page)], '', { wide: true, cancel: 'Close' });
}

const copyButton = text => el('button', { type: 'button', onclick: async e => { const b = e.currentTarget; await navigator.clipboard.writeText(text); b.textContent = 'Copied'; } }, 'Copy');

async function agentHelp() {
  const setup = await (await api('agent_setup')).json(), copy = copyButton;
  await ask('Connect an AI agent', [
    el('p', {}, 'An AI agent can do everything this window does. You see its changes here at once, and "Undo" takes them back.'),
    el('h3', {}, 'Claude desktop app'),
    el('p', {}, 'Open the Code tab, start a new session and choose this folder. Allow the tools "gmod-studio-plus" when Claude asks. Then say what you want to have made.'),
    el('div', { className: 'copy' }, setup.folder), copy(setup.folder),
    el('details', {}, el('summary', {}, 'Use it from every folder, or with another program'),
      el('p', {}, 'In the Claude app open Settings, Developer, Edit config and add the part inside "mcpServers". Other programs with MCP support take the same text.'), el('div', { className: 'copy' }, setup.json), copy(setup.json),
      el('p', {}, 'Claude Code in a terminal takes this command:'), el('div', { className: 'copy' }, setup.command), copy(setup.command))], '', { cancel: 'Close' });
}

// ---------------------------------------------------------------- start

async function loadProjects(selected = state.project?.project) {
  const all = await call('list_projects'), box = $('projects'), rows = all.map(p => [p.project, p.problem ? `${p.name} (damaged)` : p.name]), open = state.project;
  if (open && !all.some(p => p.project === open.project)) rows.push([open.project, state.gone ? `${open.name} (not there any more)` : open.name]);
  if (!rows.length) rows.push(['', 'None yet']);
  if (JSON.stringify(rows) !== JSON.stringify([...box.options].map(o => [o.value, o.textContent]))) box.replaceChildren(...rows.map(([value, text]) => el('option', { value, selected: value === selected }, text)));
  return all;
}

$('projects').onchange = guard(async e => {
  try { await openProject(e.target.value); } finally { if (state.project) $('projects').value = state.project.project; }  // a damaged one does not open
});
$('new-project').onclick = working('', newProject);
$('import').onclick = guard(importAddon);
$('undo').onclick = guard(async () => { const { project } = state.project; if (!await leaveCode() || !await settled()) return; const r = await call('undo', { project }); forgetFiles(); await refresh(); toast(`Undone: ${r.undone}`); });
$('check').onclick = guard(checkAddon);
$('help').onclick = guard(helpPages);
$('make').onclick = working('Make add-on', makeAddon);
$('installed').onclick = working('', chooseGame);
$('agent').textContent = 'Connect an AI agent';
$('agent').onclick = guard(agentHelp);
$('stop').hidden = location.search !== '?browser';    // the program's own window ends it when it closes
$('stop').onclick = guard(async () => {
  if (!await leaveCode() || !await ask('Stop the program?', [el('p', {}, 'Your add-ons are saved. To go on later, start GMod Studio Plus again.')], 'Stop')) return;
  await request('/api/stop', { method: 'POST' });
  over = true;
  document.body.replaceChildren(el('p', { className: 'over' }, 'GMod Studio Plus has stopped. You can close this page.'));
});
addEventListener('keydown', e => {
  if (!(e.ctrlKey || e.metaKey) || $('dialog').open) return;
  if (e.key === 's') { e.preventDefault(); saveCode(); }
  if (e.key === 'z' && !/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName) && !$('undo').disabled) { e.preventDefault(); $('undo').click(); }
});

// Notice changes that an AI agent makes to the same add-on, but never pull a field away from somebody who is typing.
let lastTyped = 0, over = false, missing = 0;
addEventListener('input', e => { lastTyped = Date.now(); if ($('form').contains(e.target)) unsent = e.target; });
// Whoever leaves a field sees what is stored: the agent can have changed the same thing in the meantime. No change event comes when the old text stands there again.
const finished = async e => { if (e.target === unsent) { unsent = undefined; await null; await drawForm(); } };
addEventListener('change', e => finished(e).catch(() => {}));
addEventListener('focusout', e => {
  if (document.activeElement === e.target) return;    // somebody only went to another program
  if (e.target === held) leaveHeld();
  finished(e).catch(() => {});
});
// The browser sends a change event in that moment too. But whoever looks up the rest of a path there has not finished it, so it waits until they really leave the field.
let held;
addEventListener('change', e => {
  held = undefined;
  if (e.isTrusted && e.target.matches('[data-path]') && e.target === document.activeElement && !document.hasFocus()) { held = e.target; e.stopImmediatePropagation(); }
}, true);
const leaveHeld = () => held?.dispatchEvent(new Event('change', { bubbles: true }));
addEventListener('keydown', e => { if (e.key === 'Enter' && e.target === held) leaveHeld(); });
async function watch() {
  if (over) return;
  try {
    const p = state.project, all = await loadProjects(), same = () => p && state.project?.project === p.project;
    const first = all.find(x => !x.problem)?.project || '';
    missing = p && !all.some(x => x.project === p.project) ? missing + 1 : 0;
    if (!p && !state.project && first) await openProject(first);    // the agent made the first one
    if (same()) state.gone = missing > 1;    // somebody moved or deleted its folder
    if (state.gone && !state.dirty) {
      await openProject(first);
      await loadProjects();
      toast(`${p.name} is not there any more, so it was closed.`, true);
    } else if (!missing && same() && !queue.send && !view.dragging && Date.now() - lastTyped > 2000) {
      const now = await (await api('revision', { project: p.project })).json();
      if (same() && now.revision !== state.project.revision && now.last_change?.by === 'agent') { forgetFiles(); await refresh(); }
    }
    drawStatus();
  } catch { /* the next round tries again */ }
  setTimeout(watch, 1000);
}

async function start() {
  const all = await loadProjects();
  let last = '';
  try { last = localStorage.project; } catch { /* a private window */ }
  const good = all.filter(p => !p.problem);
  const first = good.find(p => p.project === last) || good.sort((a, b) => (b.last_change?.time || 0) - (a.last_change?.time || 0))[0];
  if (first) { $('projects').value = first.project; await openProject(first.project); } else await draw();
}
start().catch(e => { $('status').textContent = `Something went wrong at the start: ${e.message}`; toast(e.message, true); }).finally(() => setTimeout(watch, 1000));
