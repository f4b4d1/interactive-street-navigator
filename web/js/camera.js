// Kamera: folgt dem Auto oder schwebt frei über der Karte.

import { angleDelta, clamp, frustum, invert, lerp, lookAt, multiply, normalize, perspective, project, smooth, sub } from './gl.js';

const FOV = 52 * Math.PI / 180;
const VIEWS = {
  chase: { distance: 11, pitch: 0.2 },
  high: { distance: 42, pitch: 0.5 },
  heli: { distance: 260, pitch: 0.8 },
};

export function makeCamera(focus, yaw, pitch, distance, aspect, city) {
  const forward = [Math.sin(yaw) * Math.cos(pitch), -Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch)];
  const eye = focus.map((v, i) => v - forward[i] * distance);
  eye[1] = Math.max(eye[1], city.height(eye[0], -eye[2]) + 1.6);
  const above = eye[1] - city.height(eye[0], -eye[2]);
  const near = clamp(above * 0.12, 0.4, 200);
  const viewProj = multiply(perspective(FOV, aspect, near, near * 1000 + 45000), lookAt(eye, focus));
  return { focus, yaw, pitch, distance, eye, viewProj, inverse: invert(viewProj), planes: frustum(viewProj), planesOf: frustum };
}

export class CameraRig {
  constructor(canvas, city, { onClick, onModeChange }) {
    this.canvas = canvas; this.city = city;
    this.mode = 'map';
    this.onModeChange = onModeChange;
    const b = city.bounds, center = [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2];
    this.map = { focus: this.ground(...center), yaw: 0, pitch: 1.0, distance: this.fitDistance(b) };
    this.follow = { ...VIEWS.chase, turn: 0, tilt: 0 };
    this.view = 'chase';
    this.followYaw = null;
    this.current = { ...this.map };
    this.flight = null;
    this.listen(onClick);
  }

  ground(x, y) { return [x, this.city.height(x, y), -y]; }

  get aspect() { return this.canvas.clientWidth / Math.max(1, this.canvas.clientHeight); }

  fitDistance({ x0, x1, y0, y1 }, aspect = this.aspect) {
    const half = Math.max((x1 - x0) / 2 / aspect, (y1 - y0) / 2, 120);
    return clamp(half / Math.tan(FOV / 2) * 1.25, 200, 24000);
  }

  setMode(mode, view) {
    if (view) { this.view = view; Object.assign(this.follow, VIEWS[view], { turn: 0, tilt: 0 }); }
    if (mode === this.mode && !view) return;
    if (mode === 'map' && this.mode !== 'map') {
      this.map = { focus: [...this.current.focus], yaw: this.current.yaw, pitch: 0.95, distance: Math.max(this.current.distance, 1500) };
    }
    this.fly(mode === this.mode ? 0.8 : 1.6);
    this.mode = mode;
    this.onModeChange?.(mode, this.view);
  }

  nextView() {
    const names = Object.keys(VIEWS);
    this.setMode('follow', this.mode === 'map' ? this.view : names[(names.indexOf(this.view) + 1) % names.length]);
  }

  /** Weicher Übergang von hier zum neuen Ziel. */
  fly(seconds) {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) seconds = 0.01;
    this.flight = { from: { ...this.current, focus: [...this.current.focus] }, t: 0, seconds };
  }

  /** Zeigt einen Kartenausschnitt. shift verschiebt ihn, damit ein Panel nichts verdeckt. */
  frame(points, { shift = 0, pitch = 1.05, aspect, seconds = 1.8 } = {}) {
    const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
    const box = { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
    const distance = this.fitDistance(box, aspect);
    const wide = distance * Math.tan(FOV / 2) * 2 * this.aspect;
    this.mode = 'map';
    this.onModeChange?.('map', this.view);
    this.map = { focus: this.ground((box.x0 + box.x1) / 2 - shift * wide, (box.y0 + box.y1) / 2), yaw: 0, pitch, distance };
    this.fly(seconds);
  }

  update(dt, car) {
    let wanted = this.map;
    if (this.mode === 'follow') {
      this.followYaw = this.followYaw === null ? car.yaw : this.followYaw + angleDelta(this.followYaw, car.yaw) * (1 - Math.exp(-dt * 3.2));
      if (!this.dragging && car.speed > 2) this.follow.turn *= Math.exp(-dt * 0.9);
      const lift = 1.1 + this.follow.distance * 0.03;
      wanted = {
        focus: [car.position[0], car.position[1] + lift, car.position[2]], yaw: this.followYaw + this.follow.turn,
        pitch: clamp(this.follow.pitch + this.follow.tilt, 0.03, 1.5), distance: this.follow.distance * (1 + clamp(car.speed / 60, 0, 0.5)),
      };
    } else this.followYaw = null;

    if (this.flight) {
      this.flight.t += dt / this.flight.seconds;
      const t = smooth(this.flight.t), a = this.flight.from;
      this.current = {
        focus: a.focus.map((v, i) => lerp(v, wanted.focus[i], t)), yaw: a.yaw + angleDelta(a.yaw, wanted.yaw) * t,
        pitch: lerp(a.pitch, wanted.pitch, t), distance: Math.exp(lerp(Math.log(a.distance), Math.log(wanted.distance), t)),
      };
      if (this.flight.t >= 1) this.flight = null;
    } else {
      const k = this.mode === 'follow' ? 1 : 1 - Math.exp(-dt * 14), c = this.current;
      this.current = {
        focus: c.focus.map((v, i) => lerp(v, wanted.focus[i], k)), yaw: c.yaw + angleDelta(c.yaw, wanted.yaw) * k,
        pitch: lerp(c.pitch, wanted.pitch, k), distance: lerp(c.distance, wanted.distance, this.mode === 'follow' ? 1 - Math.exp(-dt * 6) : k),
      };
    }
    this.camera = this.cameraFor(this.aspect);
    return this.camera;
  }

  cameraFor(aspect) {
    const c = this.current;
    return makeCamera(c.focus, c.yaw, c.pitch, c.distance, aspect, this.city);
  }

  /** Welche Stelle der Karte liegt unter dem Mauszeiger? [x, y] oder null (Himmel) */
  pick(clientX, clientY, camera = this.camera) {
    const r = this.canvas.getBoundingClientRect();
    const far = project(camera.inverse, [(clientX - r.left) / r.width * 2 - 1, 1 - (clientY - r.top) / r.height * 2, 1]);
    const ray = normalize(sub(far, camera.eye)), eye = camera.eye;
    let near = 0, step = 2;
    for (let t = step; t < 60000; t += step, step *= 1.04) {
      const at = (d) => eye.map((v, i) => v + ray[i] * d);
      const p = at(t);
      if (p[1] < this.city.height(p[0], -p[2])) {
        let lo = near, hi = t;
        for (let i = 0; i < 20; i++) {
          const m = (lo + hi) / 2, q = at(m);
          if (q[1] < this.city.height(q[0], -q[2])) hi = m; else lo = m;
        }
        const q = at(hi);
        return [q[0], -q[2]];
      }
      near = t;
    }
    return null;
  }

  listen(onClick) {
    const pointers = new Map();
    let moved = 0, pinch = 0, orbit = false;
    const el = this.canvas;
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    el.addEventListener('pointerdown', (e) => {
      el.setPointerCapture(e.pointerId);
      if (!pointers.size) moved = 0;
      pointers.set(e.pointerId, [e.clientX, e.clientY]);
      orbit = e.button === 2 || e.button === 1 || e.shiftKey || e.ctrlKey;
      this.dragging = true;
      pinch = 0;
    });
    el.addEventListener('pointermove', (e) => {
      const last = pointers.get(e.pointerId);
      if (!last) return;
      const dx = e.clientX - last[0], dy = e.clientY - last[1];
      pointers.set(e.pointerId, [e.clientX, e.clientY]);
      moved += Math.abs(dx) + Math.abs(dy);
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()], gap = Math.hypot(a[0] - b[0], a[1] - b[1]);
        if (pinch) this.zoom(pinch / gap);
        pinch = gap;
        return;
      }
      if (moved < 5) return;
      if (this.mode === 'follow') {
        this.follow.turn += dx * 0.006;
        this.follow.tilt = clamp(this.follow.tilt + dy * 0.005, -0.6, 1.3);
      } else if (orbit) {
        this.map.yaw += dx * 0.006;
        this.map.pitch = clamp(this.map.pitch + dy * 0.005, 0.12, 1.52);
      } else {
        const m = this.map, scale = m.distance * Math.tan(FOV / 2) * 2 / el.clientHeight;
        const right = -dx * scale, ahead = dy * scale / Math.max(Math.sin(m.pitch), 0.35);
        const x = m.focus[0] + Math.cos(m.yaw) * right + Math.sin(m.yaw) * ahead;
        const y = -m.focus[2] - Math.sin(m.yaw) * right + Math.cos(m.yaw) * ahead;
        const b = this.city.bounds;
        m.focus = this.ground(clamp(x, b.x0 - 800, b.x1 + 800), clamp(y, b.y0 - 800, b.y1 + 800));
      }
    });
    const release = (e) => {
      if (!pointers.delete(e.pointerId)) return;
      this.dragging = pointers.size > 0;
      if (e.type === 'pointerup' && moved < 5 && e.button === 0) onClick(e.clientX, e.clientY);
    };
    el.addEventListener('pointerup', release);
    el.addEventListener('pointercancel', release);
    el.addEventListener('wheel', (e) => { e.preventDefault(); this.zoom(Math.exp(clamp(e.deltaY, -240, 240) * 0.0012)); }, { passive: false });
  }

  zoom(factor) {
    if (this.mode === 'follow') this.follow.distance = clamp(this.follow.distance * factor, 6, 900);
    else this.map.distance = clamp(this.map.distance * factor, 60, 24000);
  }
}
