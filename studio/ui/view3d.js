// The 3D picture in the middle. It draws the list of things that studio/scene.py makes, and never calculates places by itself,
// except while something is being dragged.
import * as THREE from 'three';
import { OrbitControls } from './vendor/three/controls/OrbitControls.js';
import { TransformControls } from './vendor/three/controls/TransformControls.js';

const deg = THREE.MathUtils.radToDeg;
const MIRROR = new THREE.Matrix4().makeScale(1, -1, 1);

// 12 numbers from Python -> Matrix4, and back
function matrix(m) { return new THREE.Matrix4().set(...m, 0, 0, 0, 1); }
function numbers(m) { return m.clone().transpose().toArray().slice(0, 12); }

// The reverse of place() in studio/maths.py: [pos, angle] of m seen from frame.
export function unplace(frame, m) {
  const e = new THREE.Matrix4().copy(frame).invert().multiply(m).elements;   // columns: forward, left, up, place
  const flat = Math.hypot(e[0], e[1]);
  const pitch = deg(Math.atan2(-e[2], flat));
  const yaw = flat > 0.001 ? deg(Math.atan2(e[1], e[0])) : deg(Math.atan2(-e[4], e[5]));
  const roll = flat > 0.001 ? deg(Math.atan2(e[6], e[10])) : 0;
  const round = n => Math.round(n * 1000) / 1000 || 0;
  return [[e[12], -e[13], e[14]].map(round), [-pitch, yaw, roll].map(round)];
}

export class View {
  // api(path, query) -> Response. events: pick(thing), and moving(thing, what) and moved(thing, what). what: see result(), or {factor}, or {} if nothing moved
  constructor(canvas, api, events) {
    this.canvas = canvas; this.api = api; this.events = events;
    this.meshes = new Map(); this.textures = new Map(); this.drags = 0;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#a9c7de');
    this.scene.fog = new THREE.Fog('#a9c7de', 600, 5200);
    this.scene.add(new THREE.HemisphereLight('#ffffff', '#7f8a66', 2.4));
    this.sun = new THREE.DirectionalLight('#fff6e0', 1.7);
    this.sun.position.set(-3, 2, 6);
    this.scene.add(this.sun, this.sun.target);
    this.grass = new THREE.Mesh(new THREE.PlaneGeometry(12000, 12000), new THREE.MeshBasicMaterial({ map: grassPicture(), depthWrite: false }));
    this.grass.renderOrder = -1;
    this.scene.add(this.grass);
    this.group = new THREE.Group();
    this.scene.add(this.group);

    this.camera = new THREE.PerspectiveCamera(50, 1, 1, 9000);
    this.camera.up.set(0, 0, 1);
    this.orbit = new OrbitControls(this.camera, canvas);
    this.orbit.addEventListener('change', () => this.draw());
    this.handle = new THREE.Object3D();
    this.scene.add(this.handle);
    this.arrows = new TransformControls(this.camera, canvas);
    this.arrows.setSpace('local');
    this.arrows.setSize(0.8);
    this.scene.add(this.arrows.getHelper());
    this.arrows.addEventListener('change', () => this.draw());
    this.arrows.addEventListener('dragging-changed', e => {
      this.orbit.enabled = !e.value && this.kind !== 'first';
      if (e.value) this.startDrag(); else this.endDrag();
    });
    this.arrows.addEventListener('objectChange', () => this.drag());
    canvas.addEventListener('pointerdown', e => { this.pressed = [e.clientX, e.clientY]; });
    canvas.addEventListener('pointerup', e => {
      if (this.pressed && !this.arrows.dragging && Math.hypot(e.clientX - this.pressed[0], e.clientY - this.pressed[1]) < 4) this.click(e);
      this.pressed = null;
    });
    new ResizeObserver(() => this.resize()).observe(canvas.parentElement);
  }

  get dragging() { return this.arrows.dragging; }

  resize() {
    const { clientWidth: w, clientHeight: h } = this.canvas.parentElement;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.draw();
  }

  draw() {
    if (this.waiting) return;
    this.waiting = true;
    requestAnimationFrame(() => { this.waiting = false; this.renderer.render(this.scene, this.camera); });
  }

  // Show a new list of things. keep = false moves the camera to a good place. drags: how many there were when somebody asked for this list.
  async show(scene, project, selected, keep, drags) {
    const turn = this.turn = (this.turn || 0) + 1;
    const made = await Promise.all(scene.things.filter(t => !t.hidden || t.key === selected).map(t => this.make(t, project).catch(error => {
      scene.notes.push(`${t.key}: ${error.message}`);
      return null;
    })));
    if (turn !== this.turn || this.dragging || drags !== this.drags) return false;    // something newer is on its way
    this.group.clear();
    for (const object of made) if (object) this.group.add(object);
    this.kind = scene.view;
    this.scene.fog.near = 600;
    if (scene.view === 'first') {
      this.orbit.enabled = false;
      this.camera.fov = deg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(scene.fov) / 2) * 0.75));    // the game counts FOV across a 4:3 screen
      this.camera.position.set(0, 0, 0);
      this.camera.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(new THREE.Vector3(0, -1, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(-1, 0, 0)));
      this.grass.position.z = -64;
    } else {
      this.orbit.enabled = true;
      this.camera.fov = 45;
      this.grass.position.z = scene.view === 'third' ? 0 : this.lowest();
      if (!keep) this.frameAll();
    }
    this.camera.updateProjectionMatrix();
    this.select(selected);
    this.draw();
    return true;
  }

  box(objects) {
    const box = new THREE.Box3();
    this.group.updateMatrixWorld(true);
    for (const o of objects) box.expandByObject(o);
    return box;
  }

  lowest() { const b = this.box(this.group.children); return b.isEmpty() ? 0 : b.min.z; }

  frameAll() {
    const front = this.group.children.filter(o => !o.userData.thing.background);
    const box = this.box(front.length ? front : this.group.children);
    const centre = box.isEmpty() ? new THREE.Vector3() : box.getCenter(new THREE.Vector3());
    const size = box.isEmpty() ? 20 : Math.max(8, box.getSize(new THREE.Vector3()).length());
    const from = this.kind === 'third' ? new THREE.Vector3(0.75, -1, 0.35) : new THREE.Vector3(1, 0.75, 0.55);
    this.camera.position.copy(centre).addScaledVector(from.normalize(), size * (this.kind === 'third' ? 2.6 : 1.7));
    this.orbit.target.copy(centre);
    this.orbit.update();
  }

  async make(thing, project) {
    let object;
    if (thing.type === 'sprite') {
      const info = await this.json('material', { project, name: thing.material });
      const map = info.texture ? await this.texture(info.texture, project) : null;
      const [r, g, b, a] = thing.color;
      object = new THREE.Sprite(new THREE.SpriteMaterial({ map, color: new THREE.Color(`rgb(${r},${g},${b})`), opacity: a / 255, transparent: true, depthWrite: false, fog: false,
        blending: info.additive ? THREE.AdditiveBlending : THREE.NormalBlending }));
      object.scale.set(thing.size[0], thing.size[1], 1);
      object = new THREE.Group().add(object);
    } else if (thing.type === 'text') object = new THREE.Group().add(textPlane(thing));
    else if (thing.missing) object = new THREE.Group().add(new THREE.Mesh(new THREE.BoxGeometry(8, 8, 8), new THREE.MeshBasicMaterial({ color: '#d8492c', wireframe: true })));
    else object = await this.model(thing, project);
    if (thing.type === 'model') { object.children.forEach(c => c.scale.set(...thing.size)); }
    object.matrixAutoUpdate = false;
    object.matrix.copy(matrix(thing.matrix));
    object.userData = { thing };
    if (thing.hidden) object.traverse(o => { if (o.material) { o.material.transparent = true; o.material.opacity *= 0.35; } });
    return object;
  }

  async model(thing, project) {
    const query = { project, model: thing.model, pose: thing.pose, skin: thing.skin, bodygroups: JSON.stringify(thing.bodygroups) };
    const key = JSON.stringify(query);
    if (!this.meshes.has(key)) {
      const wanted = this.json('mesh', query).then(data => ({ materials: data.materials, groups: data.groups.map(g => {
        const shape = new THREE.BufferGeometry();
        shape.setAttribute('position', new THREE.BufferAttribute(unpack(g.points, Float32Array), 3));
        shape.setAttribute('normal', new THREE.BufferAttribute(unpack(g.normals, Float32Array), 3));
        shape.setAttribute('uv', new THREE.BufferAttribute(unpack(g.places, Float32Array), 2));
        shape.setIndex(new THREE.BufferAttribute(unpack(g.index, Uint32Array), 1));
        return { shape, material: g.material };
      }) }));
      this.meshes.set(key, wanted);
      wanted.catch(() => this.meshes.delete(key));
    }
    const { groups, materials } = await this.meshes.get(key);
    const other = thing.material ? await this.json('material', { project, name: thing.material }) : null;
    const [r, g, b, a] = thing.color;
    const object = new THREE.Group();
    for (const { shape, material } of groups) {
      const info = other || materials[material] || {};
      const map = info.texture ? await this.texture(info.texture, project).catch(() => null) : null;
      const Kind = thing.bright || info.unlit || info.glow ? THREE.MeshBasicMaterial : THREE.MeshLambertMaterial;
      const paint = new Kind({ map, color: new THREE.Color(`rgb(${r},${g},${b})`), side: info.two_sides ? THREE.DoubleSide : THREE.FrontSide });
      if (info.alpha_test) paint.alphaTest = 0.5;
      if (info.translucent || info.additive || a < 255) { paint.transparent = true; paint.opacity = a / 255; paint.depthWrite = !info.additive; }
      if (info.additive) paint.blending = THREE.AdditiveBlending;
      object.add(new THREE.Mesh(shape, paint));
    }
    return object;
  }

  async json(name, query) {
    const answer = await this.api(name, query);
    return answer.json();
  }

  texture(path, project) {
    const key = `${project} ${path}`;
    if (!this.textures.has(key)) {
      const wanted = this.api('texture', { project, path }).then(a => a.blob()).then(b => createImageBitmap(b, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' })).then(picture => {
        const t = new THREE.Texture(picture);
        t.flipY = false; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true;
        t.anisotropy = 4;
        return t;
      });
      this.textures.set(key, wanted);
      wanted.catch(() => this.textures.delete(key));
    }
    return this.textures.get(key);
  }

  forgetFiles() { this.meshes.clear(); this.textures.clear(); }

  // ---- choosing and dragging

  find(key) { return this.group.children.find(o => o.userData.thing.key === key); }

  select(key) {
    this.selected = key;
    const object = this.find(key), thing = object?.userData.thing;
    const wanted = this.mode || 'translate';
    if (!thing || !thing.frame || (wanted === 'scale' && thing.setting === 'view')) { this.arrows.detach(); this.draw(); return; }
    this.arrows.setMode(wanted);
    this.logical = matrix(thing.handle || thing.matrix);
    this.frame = matrix(thing.frame);
    const start = thing.setting === 'view' && thing.mirrored ? new THREE.Matrix4().multiplyMatrices(MIRROR, this.logical).multiply(MIRROR) : this.logical;
    start.decompose(this.handle.position, this.handle.quaternion, new THREE.Vector3());
    if (thing.setting === 'view') this.handle.position.copy(this.visibleMiddle(object));    // the zero point of a view model is the eye itself
    this.handle.scale.set(1, 1, 1);
    this.arrows.attach(this.handle);
    this.draw();
  }

  // The middle of the points that can be seen, because the arm of a view model reaches far out of the picture.
  visibleMiddle(object) {
    this.camera.updateMatrixWorld(true);
    object.updateMatrixWorld(true);
    const sum = new THREE.Vector3(), p = new THREE.Vector3(), q = new THREE.Vector3();
    let count = 0;
    object.traverse(o => {
      const points = o.geometry?.getAttribute('position');
      for (let i = 0; points && i < points.count; i++) {
        p.fromBufferAttribute(points, i).applyMatrix4(o.matrixWorld);
        q.copy(p).project(this.camera);
        if (Math.abs(q.x) < 0.8 && Math.abs(q.y) < 0.8 && Math.abs(q.z) < 1) { sum.add(p); count++; }
      }
    });
    return count ? sum.divideScalar(count) : sum.set(20, 0, 0);
  }

  setMode(mode) { this.mode = mode; this.select(this.selected); }

  // A part has a new name. The arrows stay at it, because somebody can be moving it right now.
  rename(from, to) {
    const thing = this.find(from)?.userData.thing;
    if (!thing?.part) return;
    if (this.selected === from) this.selected = to;
    thing.key = thing.part = to;
  }

  startDrag() {
    const object = this.find(this.selected);
    this.handle.updateMatrix();
    this.before = { handle: this.handle.matrix.clone(), object: object.matrix.clone(), sizes: object.children.map(c => c.scale.clone()) };
  }

  drag() {
    const object = this.find(this.selected);
    if (!this.before || !object) return;
    if (this.mode === 'scale') {
      const { x, y, z } = this.handle.scale, thing = object.userData.thing;
      const all = thing.type === 'model' && thing.part ? [x, y, z] : Array(3).fill([x, y, z].reduce((a, b) => Math.abs(b - 1) > Math.abs(a - 1) ? b : a));
      this.factor = all.map(n => Math.max(0.02, Math.abs(n)));
      object.children.forEach((c, i) => c.scale.copy(this.before.sizes[i]).multiply(new THREE.Vector3(...this.factor)));
    } else {
      this.handle.updateMatrix();
      const step = this.step = new THREE.Matrix4().multiplyMatrices(this.handle.matrix, this.before.handle.clone().invert());
      object.matrix.multiplyMatrices(step, this.before.object);
      object.matrixWorldNeedsUpdate = true;
      this.events.moving(object.userData.thing, this.result(object.userData.thing));
    }
    this.draw();
  }

  // Where the thing is after the step, as its settings count it.
  place(thing) {
    let step = this.step;
    if (thing.setting === 'view' && thing.mirrored) step = new THREE.Matrix4().multiplyMatrices(MIRROR, step).multiply(MIRROR);
    return new THREE.Matrix4().multiplyMatrices(step, this.logical);
  }

  // What the step has changed, {pos, angle}. Whatever it leaves alone is undefined, because the settings can be newer than the picture.
  result(thing) {
    const [pos, angle] = unplace(this.frame, this.place(thing)), [old] = unplace(this.frame, this.logical), other = (n, k) => Math.abs(n - old[k]) > 0.0015;
    return { pos: pos.some(other) ? pos.map((n, k) => other(n, k) ? n : undefined) : undefined, angle: this.arrows.mode === 'rotate' ? angle : undefined };
  }

  endDrag() {
    const object = this.find(this.selected);
    if (!this.before || !object) return;
    const thing = object.userData.thing;
    this.before = null;
    this.drags++;
    this.events.moved(thing, this.factor ? { factor: this.factor } : this.step ? this.result(thing) : {});
    if (this.step) thing.handle = numbers(this.place(thing));
    this.step = this.factor = null;
    this.select(this.selected);    // the next drag starts from here, and that can be before the new picture has come
  }

  click(e) {
    const { left, top, width, height } = this.canvas.getBoundingClientRect();
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2((e.clientX - left) / width * 2 - 1, 1 - (e.clientY - top) / height * 2), this.camera);
    const hit = ray.intersectObjects(this.group.children.filter(o => !o.userData.thing.background), true)[0];
    if (!hit) return;
    let o = hit.object;
    while (!o.userData.thing) o = o.parent;
    this.events.pick(o.userData.thing);
  }
}

function unpack(text, Kind) {
  const raw = atob(text), bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
  return new Kind(bytes.buffer);
}

// Like cam.Start3D2D with draw.SimpleText: forward is the writing direction, right is down. One picture point = size units.
function textPlane(thing) {
  const canvas = document.createElement('canvas');
  let pen = canvas.getContext('2d');
  const font = '700 42px Arial, "Liberation Sans", sans-serif';
  pen.font = font;
  canvas.width = Math.max(4, Math.ceil(pen.measureText(thing.text).width) + 8);
  canvas.height = 56;
  pen = canvas.getContext('2d');
  pen.font = font; pen.textAlign = 'center'; pen.textBaseline = 'middle';
  const [r, g, b, a] = thing.color;
  pen.fillStyle = `rgba(${r},${g},${b},${a / 255})`;
  pen.fillText(thing.text, canvas.width / 2, canvas.height / 2);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(canvas.width, canvas.height), new THREE.MeshBasicMaterial({ map, transparent: true, side: THREE.DoubleSide, depthWrite: false, fog: false }));
  plane.scale.setScalar(thing.size);
  return plane;
}

// The lawn of gm_flatgrass, drawn here and not taken from the game.
function grassPicture() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 256;
  const pen = canvas.getContext('2d');
  pen.fillStyle = '#7e9a4c';
  pen.fillRect(0, 0, 256, 256);
  let seed = 7;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 5200; i++) {
    pen.fillStyle = `hsl(${74 + random() * 18} ${30 + random() * 14}% ${36 + random() * 16}%)`;
    pen.fillRect(random() * 256, random() * 256, 1.5, 1 + random() * 3);
  }
  const t = new THREE.CanvasTexture(canvas);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(140, 140);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}
