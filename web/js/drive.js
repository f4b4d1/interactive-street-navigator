// Das Auto: fährt auf den echten Straßenverläufen und wählt an Kreuzungen eine Ausfahrt.
// Welche Ausfahrten es gibt und wohin sie zeigen, hat Python berechnet (navigator.py).

import { angleDelta, clamp, normalize, cross } from './gl.js';

const ACCELERATION = 5, BRAKING = 9, COASTING = 1.4;

export class Drive {
  constructor(city, { onEdge, onFinish, onDeadEnd }) {
    Object.assign(this, { city, onEdge, onFinish, onDeadEnd });
    this.mode = 'manual';                 // 'manual' | 'route' | 'explore'
    this.queue = [];                      // geplante Straßen
    this.pace = 1;                        // Zeitraffer beim automatischen Fahren
    this.explored = new Set();
    this.exploredMeters = 0;
    this.meters = 0;
    this.speed = 0;
    this.brake = 0;
    this.yaw = null;
    this.edge = null;
  }

  place(edge, s = edge.length / 2) {
    this.previous = null;
    this.speed = 0;
    this.stop();
    this.yaw = null;
    this.enter(edge, clamp(s, 0, edge.length));
  }

  enter(edge, s = 0) {
    this.edge = edge;
    this.s = s;
    this.options = edge.exits.map(([id, angle, direction]) => ({ edge: this.city.edges[id], angle, direction }));
    const ahead = this.options.filter((o) => o.direction !== 'back');
    this.deadEnd = !ahead.length;
    const best = ahead.reduce((a, b) => (!a || Math.abs(b.angle) < Math.abs(a.angle) ? b : a), null) || this.options[0];
    this.choice = this.options.indexOf(best);
    if (this.mode === 'explore') this.chooseUnexplored(ahead);
    this.onEdge?.(edge);
  }

  /** Im Entdecker-Modus haben unbekannte Straßen Vorrang. */
  chooseUnexplored(ahead) {
    if (!ahead.length) return;
    const fresh = ahead.filter((o) => !this.explored.has(o.edge.street));
    const pool = fresh.length ? fresh : ahead;
    this.choice = this.options.indexOf(pool[Math.floor(Math.random() * pool.length)]);
  }

  /** Nächste Ausfahrt weiter links (-1) oder rechts (+1). */
  steer(step) {
    if (this.mode !== 'manual') return;
    const next = this.options.findIndex((_, i) => i === this.choice + step);
    if (next >= 0 && this.options[next].direction !== 'back') this.choice = next;
    else if (next >= 0) {
      const beyond = this.choice + 2 * step;
      if (this.options[beyond]) this.choice = beyond;
    }
  }

  get next() { return this.queue[0] || (this.mode === 'route' ? null : this.options[this.choice]?.edge) || null; }

  get nextAngle() {
    const next = this.next;
    return next ? this.options.find((o) => o.edge === next)?.angle ?? 0 : 0;
  }

  /** Fährt eine Liste von Straßen automatisch ab. */
  follow(edges) {
    this.queue = [...edges];
    this.mode = 'route';
    if (this.queue[0] && this.queue[0].id === this.edge.reverse) {   // Ziel liegt hinter uns
      this.queue.shift();
      this.turnAround();
    }
  }

  explore() { this.queue = []; this.mode = 'explore'; }
  stop() { this.queue = []; this.mode = 'manual'; }

  turnAround() {
    if (this.edge.reverse < 0) return false;
    const s = this.edge.length - this.s;
    this.previous = null;
    this.speed = 0;
    this.enter(this.city.edges[this.edge.reverse], s);
    return true;
  }

  update(dt, input) {
    const automatic = this.mode !== 'manual';
    const time = automatic ? dt * this.pace : dt;
    const limit = this.edge.speed / 3.6;
    let target = 0, change = COASTING;
    if (automatic) { target = Math.max(limit, 5); change = ACCELERATION * 0.7; }
    else if (input.brake) change = BRAKING;
    else if (input.gas) { target = input.boost ? Math.max(limit * 2.5, 38) : Math.max(limit * 1.15, 8); change = input.boost ? 14 : ACCELERATION; }

    // Vor Abzweigungen rechtzeitig abbremsen
    const turn = Math.abs(this.nextAngle), rest = this.edge.length - this.s;
    let corner = turn > 100 ? 4 : turn > 55 ? 7 : turn > 30 ? 11 : 99;
    if (!this.next) corner = 0;
    if (input.boost) corner *= 1.8;
    const allowed = Math.sqrt(corner * corner + 2 * 7 * Math.max(rest - 1, 0));
    this.brake = +(input.brake && !automatic || this.speed > allowed);
    if (this.speed > allowed) { target = allowed; change = 16; }
    this.speed = this.speed < target ? Math.min(target, this.speed + change * time) : Math.max(target, this.speed - (target ? Math.max(change, 6) : change) * time);
    if (!this.next && rest < 1.5) this.speed = 0;

    this.advance(this.speed * time);
    if (this.mode === 'route' && !this.queue.length && rest < 2) this.arrive();
  }

  advance(distance) {
    let guard = 50;
    while (distance > 0 && guard-- > 0) {
      const rest = this.edge.length - this.s;
      if (distance < rest || !this.next) {
        const step = Math.min(distance, Math.max(rest, 0));
        this.s += step; this.meters += step;
        break;
      }
      distance -= rest; this.meters += rest;
      const next = this.next;
      if (this.deadEnd && this.mode !== 'route') this.onDeadEnd?.();
      if (this.queue.length) this.queue.shift();
      this.discover(this.edge);
      this.previous = this.edge;
      this.enter(next);
    }
    if (this.s > this.edge.length / 2) this.discover(this.edge);
  }

  discover(edge) {
    if (this.explored.has(edge.street)) return;
    this.explored.add(edge.street);
    this.exploredMeters += edge.length;
    this.onDiscover?.(edge);
  }

  arrive() {
    this.stop();
    this.speed = 0;
    this.onFinish?.();
  }

  /** Punkt vor oder hinter dem Auto, auch über Kreuzungen hinweg. */
  pointAhead(offset) {
    const s = this.s + offset;
    if (s < 0) return this.previous ? this.city.pointOn(this.previous, this.previous.length + s) : this.city.pointOn(this.edge, 0);
    if (s > this.edge.length && this.next) return this.city.pointOn(this.next, s - this.edge.length);
    return this.city.pointOn(this.edge, s);
  }

  /** Lage des Autos in der 3D-Welt. */
  pose(dt) {
    const back = this.pointAhead(-3.2), front = this.pointAhead(3.2), middle = this.pointAhead(0);
    // Gemittelt rundet das die Ecken an Kreuzungen ab
    const x = (back[0] + front[0] + middle[0]) / 3, y = (back[1] + front[1] + middle[1]) / 3;
    let dx = front[0] - back[0], dy = front[1] - back[1];
    if (Math.hypot(dx, dy) < 0.5) { const [a, b] = [this.city.pointOn(this.edge, 0), this.city.pointOn(this.edge, 2)]; dx = b[0] - a[0]; dy = b[1] - a[1]; }
    const wanted = Math.atan2(dx, dy);
    this.yaw = this.yaw === null ? wanted : this.yaw + angleDelta(this.yaw, wanted) * (1 - Math.exp(-dt * 9 * (this.mode === 'manual' ? 1 : Math.sqrt(this.pace))));

    const sin = Math.sin(this.yaw), cos = Math.cos(this.yaw);
    const lane = this.edge.reverse >= 0 ? this.edge.half * 0.48 : 0;       // Rechtsverkehr
    this.lane = this.lane === undefined ? lane : this.lane + (lane - this.lane) * (1 - Math.exp(-dt * 3));
    const cx = x + cos * this.lane, cy = y - sin * this.lane;
    const height = (f, r) => this.city.height(cx + sin * f + cos * r, cy + cos * f - sin * r);
    const h = [height(1.5, 0), height(-1.5, 0), height(0, 0.8), height(0, -0.8)];
    const position = [cx, Math.max((h[0] + h[1]) / 2, height(0, 0)) + 0.16, -cy];

    const forward = normalize([sin, (h[0] - h[1]) / 3, -cos]);
    const side = normalize([cos, (h[2] - h[3]) / 1.6, sin]);
    const up = normalize(cross(side, forward));
    const right = cross(forward, up);
    return {
      position, yaw: this.yaw, speed: this.speed, brake: this.brake, forward: normalize([forward[0], forward[1] - 0.05, forward[2]]),
      lamp: position.map((v, i) => v + forward[i] * 2 + up[i] * 0.7), map: [cx, cy],
      matrix: new Float32Array([...forward, 0, ...up, 0, ...right, 0, ...position, 1]),
    };
  }
}
