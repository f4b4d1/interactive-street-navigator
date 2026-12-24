// Baut die 3D-Modelle: Gelände, Straßen, Gebäude, Bäume, Laternen und das Auto.
// Karten-Koordinaten (x = Osten, y = Norden) werden zu Welt-Koordinaten (x, Höhe, -y).

import { vertexArray, buffer, cross, normalize, sub } from './gl.js';

const CHUNK = 1000;                      // Kantenlänge eines Stadtteils in Metern
const random = (seed) => { const v = Math.sin(seed * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };

// ---------------------------------------------------------------- Gelände

export function buildTerrain(gl, city) {
  const { rows, cols, cell, x0, y0 } = city.grid, h = city.heights;
  const data = new Float32Array(rows * cols * 6);
  for (let r = 0, o = 0; r < rows; r++) for (let c = 0; c < cols; c++, o += 6) {
    const i = r * cols + c;
    const dx = (h[r * cols + Math.min(c + 1, cols - 1)] - h[r * cols + Math.max(c - 1, 0)]) / (2 * cell);
    const dy = (h[Math.min(r + 1, rows - 1) * cols + c] - h[Math.max(r - 1, 0) * cols + c]) / (2 * cell);
    data.set([x0 + c * cell, h[i], -(y0 + r * cell), ...normalize([-dx, 1, dy])], o);
  }
  // Kacheln aus 32 x 32 Feldern, damit nur sichtbares Gelände gezeichnet wird
  const index = new Uint32Array((rows - 1) * (cols - 1) * 6), chunks = [], size = 32;
  let o = 0;
  for (let r0 = 0; r0 < rows - 1; r0 += size) for (let c0 = 0; c0 < cols - 1; c0 += size) {
    const r1 = Math.min(r0 + size, rows - 1), c1 = Math.min(c0 + size, cols - 1), start = o;
    let low = Infinity, high = -Infinity;
    for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) {
      const i = r * cols + c;
      low = Math.min(low, h[i]); high = Math.max(high, h[i]);
      if (r < r1 && c < c1) { index.set([i, i + 1, i + cols, i + 1, i + cols + 1, i + cols], o); o += 6; }
    }
    chunks.push({ start, count: o - start, lo: [x0 + c0 * cell, low, -(y0 + r1 * cell)], hi: [x0 + c1 * cell, high, -(y0 + r0 * cell)] });
  }
  return {
    vao: vertexArray(gl, [{ data, stride: 24, attributes: [[0, 3, gl.FLOAT], [1, 3, gl.FLOAT, 12]] }], index), chunks,
    rect: [x0, -(y0 + city.depth), city.width, city.depth],
  };
}

// ---------------------------------------------------------------- Straßen

const ROAD_FLOATS = 11;

/** Tastet eine Linie alle `spacing` Meter ab, die Eckpunkte bleiben erhalten. */
function resample(coords, spacing) {
  const out = [];
  let along = 0;
  for (let i = 0; i + 3 < coords.length; i += 2) {
    const dx = coords[i + 2] - coords[i], dy = coords[i + 3] - coords[i + 1], length = Math.hypot(dx, dy);
    if (length < 0.05) continue;
    const parts = Math.ceil(length / spacing);
    for (let k = 0; k < parts; k++) out.push([coords[i] + dx * k / parts, coords[i + 1] + dy * k / parts, along + length * k / parts]);
    along += length;
  }
  out.push([coords.at(-2), coords.at(-1), along]);
  return out;
}

/** Hängt ein Band entlang einer Linie an. Liefert Meter ab Anfang pro Eckpunkt. */
function addRibbon(city, coords, half, rank, vertices, indices, offset = 0) {
  const points = resample(coords, 11);
  if (points.length < 2) return [];
  const length = points.at(-1)[2], alongs = [];
  let base = vertices.length / ROAD_FLOATS;
  points.forEach(([x, y, along], i) => {
    const [ax, ay] = points[Math.max(i - 1, 0)], [bx, by] = points[Math.min(i + 1, points.length - 1)];
    const inLength = Math.hypot(x - ax, y - ay) || 1, outLength = Math.hypot(bx - x, by - y) || 1;
    let nx = 0, ny = 0;
    if (i > 0) { nx += (y - ay) / inLength; ny -= (x - ax) / inLength; }
    if (i < points.length - 1) { nx += (by - y) / outLength; ny -= (bx - x) / outLength; }
    const size = Math.hypot(nx, ny) || 1;
    nx /= size; ny /= size;                          // zeigt nach rechts
    // In Kurven außen etwas breiter, damit das Band nicht einschnürt
    const miter = i > 0 && i < points.length - 1 ? Math.min(2 / size, 1.5) : 1;
    const px = x + nx * offset, py = y + ny * offset, here = city.height(px, py);
    for (const side of [-1, 1]) {
      const slope = (city.height(px + nx * side * half, py + ny * side * half) - here) / half;
      vertices.push(px, here + 0.12, -py, nx * side * miter, slope, -ny * side * miter, side, along, length, rank, half);
      alongs.push(along);
    }
    if (i) { indices.push(base, base + 1, base + 2, base + 1, base + 3, base + 2); base += 2; }
  });
  return alongs;
}

export function buildRoads(gl, city) {
  const vertices = [], indices = [];
  const owner = [];                                   // pro Eckpunkt: [Straße, Anteil 0..1]
  // Nach Stadtteilen sortiert, damit nur sichtbare Straßen gezeichnet werden
  const cellOf = (edge) => `${Math.floor(edge.coords[0] / CHUNK)},${Math.floor(edge.coords[1] / CHUNK)}`;
  const cells = new Map();
  for (const edge of city.streets) {
    const key = cellOf(edge);
    if (!cells.has(key)) cells.set(key, []);
    cells.get(key).push(edge);
  }
  const chunks = [];
  for (const edges of cells.values()) {
    const start = indices.length, first = vertices.length, lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    for (const edge of edges) {
      for (const along of addRibbon(city, edge.coords, edge.half, edge.rank, vertices, indices)) owner.push(edge.id, along / edge.length);
    }
    for (let i = first; i < vertices.length; i += ROAD_FLOATS) for (let k = 0; k < 3; k++) {
      lo[k] = Math.min(lo[k], vertices[i + k] - 30); hi[k] = Math.max(hi[k], vertices[i + k] + 30);
    }
    chunks.push({ start, count: indices.length - start, lo, hi });
  }
  const ribbonCount = indices.length;

  // Runde Flächen schließen die Lücken an Kreuzungen
  const widest = new Map();
  for (const edge of city.streets) for (const node of [edge.u, edge.v]) {
    const [half, rank] = widest.get(node) || [0, 0];
    widest.set(node, [Math.max(half, edge.half), Math.max(rank, edge.rank)]);
  }
  for (const [node, [half, rank]] of widest) {
    const [x, y] = city.nodes[node], here = city.height(x, y), base = vertices.length / ROAD_FLOATS;
    const mark = -Math.max(rank, 0.01);
    vertices.push(x, here + 0.12, -y, 0, 0, 0, 0, 0, 0, mark, half);
    for (let i = 0; i < 12; i++) {
      const a = i / 12 * Math.PI * 2, c = Math.cos(a), s = Math.sin(a);
      vertices.push(x, here + 0.12, -y, c, (city.height(x + c * half, y + s * half) - here) / half, -s, 0, 0, 0, mark, half);
      indices.push(base, base + 1 + i, base + 1 + (i + 1) % 12);
    }
  }

  const shared = buffer(gl, new Float32Array(vertices));
  const index = new Uint32Array(indices), F = gl.FLOAT, stride = ROAD_FLOATS * 4;
  const vertexCount = vertices.length / ROAD_FLOATS;
  return {
    vao: vertexArray(gl, [{ buffer: shared, stride, attributes: [[0, 3, F], [1, 3, F, 12], [2, 4, F, 24], [3, 1, F, 40]] }], index),
    chunks, caps: { start: ribbonCount, count: index.length - ribbonCount },
    /** Leuchtschicht mit einem eigenen, änderbaren Wert pro Straße. */
    createGlow() {
      const values = new Float32Array(vertexCount).fill(-1);
      const valueBuffer = buffer(gl, values, gl.ARRAY_BUFFER, gl.DYNAMIC_DRAW);
      const vao = vertexArray(gl, [
        { buffer: shared, stride, attributes: [[0, 3, F], [1, 3, F, 12], [2, 2, F, 24]] },
        { buffer: valueBuffer, stride: 4, attributes: [[3, 1, F]] },
      ], index);
      return {
        vao, count: ribbonCount, chunks,
        /** spans: Map Straße -> [Wert am Anfang, Wert am Ende] */
        fill(spans) {
          values.fill(-1);
          for (let i = 0; i < owner.length; i += 2) {
            const span = spans.get(owner[i]);
            if (span) values[i / 2] = span[0] + (span[1] - span[0]) * owner[i + 1];
          }
          gl.bindBuffer(gl.ARRAY_BUFFER, valueBuffer);
          gl.bufferSubData(gl.ARRAY_BUFFER, 0, values);
        },
      };
    },
  };
}

/** Ein freies Leuchtband (Route oder Abbiegepfeil). lines: Listen flacher Koordinaten. */
export function buildBand(gl, city, lines, half, offset = 0) {
  const vertices = [], indices = [];
  let start = 0;
  for (const line of lines) {
    const first = vertices.length;
    const alongs = addRibbon(city, line, half, 0, vertices, indices, offset);
    // Strecke über alle Teilstücke fortlaufend zählen
    for (let i = first; i < vertices.length; i += ROAD_FLOATS) vertices[i + 7] += start;
    start += alongs.at(-1) || 0;
  }
  const F = gl.FLOAT, handle = buffer(gl, new Float32Array(vertices));
  const vao = vertexArray(gl, [{ buffer: handle, stride: ROAD_FLOATS * 4, attributes: [[0, 3, F], [1, 3, F, 12], [2, 2, F, 24]] }],
    new Uint32Array(indices));
  return {
    vao, count: indices.length, length: start,
    free() { gl.deleteVertexArray(vao); gl.deleteBuffer(handle); },
  };
}

// ---------------------------------------------------------------- Gebäude

const WALLS = [[238, 234, 224], [246, 244, 238], [226, 214, 190], [214, 206, 196], [196, 190, 184],
  [232, 220, 198], [210, 176, 150], [120, 124, 132], [92, 98, 108], [168, 92, 74]];
const ROOFS = [[150, 78, 58], [132, 66, 52], [112, 62, 52], [84, 80, 84], [70, 72, 80], [96, 84, 78], [142, 92, 70]];
const STRIDE = 24;

/** Wachsender Speicher für Gebäude-Eckpunkte: Position, Normale, Fensterzelle, Farbe. */
class MeshWriter {
  constructor() { this.grow(1 << 12); this.vertices = 0; this.indices = []; }

  grow(capacity) {
    const bytes = new Uint8Array(capacity * STRIDE);
    if (this.bytes) bytes.set(this.bytes);
    this.bytes = bytes; this.capacity = capacity; this.view = new DataView(bytes.buffer);
  }

  vertex(p, n, u, v, color, seed) {
    if (this.vertices === this.capacity) this.grow(this.capacity * 2);
    const o = this.vertices * STRIDE, view = this.view;
    for (let i = 0; i < 3; i++) { view.setFloat32(o + i * 4, p[i], true); view.setInt8(o + 12 + i, n[i] * 127); }
    view.setUint16(o + 16, Math.min(u * 256, 65535), true);
    view.setUint16(o + 18, Math.min(v * 256, 65535), true);
    this.bytes.set([color[0], color[1], color[2], seed * 255], o + 20);
    return this.vertices++;
  }

  /** Ebene Fläche aus 3 oder 4 Punkten. cells: Fensterzelle pro Ecke (weggelassen = Dach). */
  face(points, color, seed, cells) {
    const n = normalize(cross(sub(points[1], points[0]), sub(points[2], points[0])));
    const ids = points.map((p, i) => this.vertex(p, n, cells ? cells[i][0] : 0, cells ? cells[i][1] : 0, color, seed));
    this.indices.push(ids[0], ids[1], ids[2]);
    if (ids.length === 4) this.indices.push(ids[0], ids[2], ids[3]);
  }
}

/** Zerlegt ein einfaches Polygon (gegen den Uhrzeigersinn) in Dreiecke. */
function triangulate(points) {
  const left = points.map((_, i) => i), out = [];
  const area = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  let guard = left.length * left.length;
  while (left.length > 3 && guard-- > 0) {
    const n = left.length;
    let cut = -1;
    for (let i = 0; i < n && cut < 0; i++) {
      const [a, b, c] = [left[(i + n - 1) % n], left[i], left[(i + 1) % n]].map((k) => points[k]);
      if (area(a, b, c) <= 0) continue;
      const blocked = left.some((k) => {
        const p = points[k];
        return p !== a && p !== b && p !== c && area(a, b, p) >= 0 && area(b, c, p) >= 0 && area(c, a, p) >= 0;
      });
      if (!blocked) cut = i;
    }
    if (cut < 0) cut = 0;
    out.push(left[(cut + n - 1) % n], left[cut], left[(cut + 1) % n]);
    left.splice(cut, 1);
  }
  out.push(...left);
  return out;
}

export async function buildBuildings(gl, city, pause) {
  const raw = city.buildings, [count, corners] = new Uint32Array(raw, 0, 2);
  let offset = 8;
  const xy = new Float32Array(raw, offset, corners * 2); offset += corners * 8;
  const sizes = new Uint16Array(raw, offset, count); offset += count * 2;
  const walls = new Uint16Array(raw, offset, count); offset += count * 2;
  const roofs = new Uint8Array(raw, offset, count); offset += count;
  const styles = new Uint8Array(raw, offset, count);

  const cells = new Map();
  for (let i = 0, start = 0; i < count; start += sizes[i++]) {
    const key = `${Math.floor(xy[start * 2] / CHUNK)},${Math.floor(xy[start * 2 + 1] / CHUNK)}`;
    if (!cells.has(key)) cells.set(key, []);
    cells.get(key).push([i, start]);
  }

  const chunks = [];
  let done = 0;
  for (const items of cells.values()) {
    const mesh = new MeshWriter(), lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    // Kleine Schuppen und Garagen zuletzt: Aus der Ferne wird dieser Teil weggelassen
    items.sort((a, b) => (styles[a[0]] === 2) - (styles[b[0]] === 2));
    let bigCount = 0;
    for (const [i, start] of items) {
      const outline = [];
      for (let k = 0; k < sizes[i]; k++) outline.push([xy[(start + k) * 2], xy[(start + k) * 2 + 1]]);
      const top = addBuilding(mesh, city, outline, walls[i] / 10, roofs[i], styles[i], i);
      for (const [x, y] of outline) {
        lo[0] = Math.min(lo[0], x); hi[0] = Math.max(hi[0], x);
        lo[2] = Math.min(lo[2], -y); hi[2] = Math.max(hi[2], -y);
      }
      lo[1] = Math.min(lo[1], top[0]); hi[1] = Math.max(hi[1], top[1]);
      if (styles[i] !== 2) bigCount = mesh.indices.length;
    }
    const vao = vertexArray(gl, [{
      data: mesh.bytes.subarray(0, mesh.vertices * STRIDE), stride: STRIDE,
      attributes: [[0, 3, gl.FLOAT], [1, 3, gl.BYTE, 12, true], [2, 2, gl.UNSIGNED_SHORT, 16], [3, 4, gl.UNSIGNED_BYTE, 20, true]],
    }], new Uint32Array(mesh.indices));
    chunks.push({ vao, count: mesh.indices.length, bigCount, lo, hi });
    done += items.length;
    await pause(done / count);
  }
  city.buildings = null;                 // Rohdaten werden nicht mehr gebraucht
  return { chunks, total: count };
}

function addBuilding(mesh, city, outline, wall, roof, style, id) {
  const seed = random(id), n = outline.length;
  const ground = outline.map(([x, y]) => city.height(x, y));
  const low = Math.min(...ground) - 0.6;
  const base = ground.reduce((a, b) => a + b, 0) / n, top = Math.max(base + wall, Math.max(...ground) + 1.8);
  const wallColor = style === 1 ? [[186, 190, 194], [206, 206, 200], [150, 158, 166]][Math.floor(seed * 3)]
    : WALLS[Math.floor(seed * seed * 0.999 * WALLS.length)];
  const roofColor = style === 1 || (roof === 0 && style === 0) ? [112, 112, 114]
    : ROOFS[Math.floor(random(id + 0.5) * ROOFS.length)];
  const at = ([x, y], h) => [x, h, -y];
  const floors = Math.max(1, Math.round((top - base) / 2.9)), floorHeight = (top - base) / floors;
  const row = (h) => Math.max(1 + (h - base) / floorHeight, 0.02);   // 1 = Erdboden

  for (let i = 0; i < n; i++) {
    const a = outline[i], b = outline[(i + 1) % n];
    const columns = style === 2 ? 0 : Math.floor(Math.hypot(b[0] - a[0], b[1] - a[1]) / (style === 1 ? 4.5 : 2.5));
    const left = columns ? 1 : 0, right = columns ? 1 + Math.min(columns, 250) : 0;
    mesh.face([at(a, low), at(b, low), at(b, top), at(a, top)], wallColor, seed,
      [[left, row(low)], [right, row(low)], [right, row(top)], [left, row(top)]]);
  }

  let peak = top;
  if ((roof === 1 || roof === 2) && n === 4) {
    // Der First liegt über der langen Achse des Hauses
    const longFirst = Math.hypot(outline[1][0] - outline[0][0], outline[1][1] - outline[0][1])
      >= Math.hypot(outline[2][0] - outline[1][0], outline[2][1] - outline[1][1]);
    const [a, b, c, d] = longFirst ? outline : [outline[1], outline[2], outline[3], outline[0]];
    const mid = (p, q, t = 0.5) => [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t];
    const across = Math.hypot(c[0] - b[0], c[1] - b[1]), length = Math.hypot(b[0] - a[0], b[1] - a[1]);
    peak = top + Math.min(across * 0.42, 6);
    let r0 = mid(d, a), r1 = mid(b, c);
    const slope = (peak - top) / (across / 2), out = 0.4;
    if (roof === 2) {
      const inset = Math.min(across / 2 / length, 0.42);
      [r0, r1] = [mid(r0, r1, inset), mid(r0, r1, 1 - inset)];
      mesh.face([at(b, top), at(c, top), at(r1, peak)], roofColor, seed);
      mesh.face([at(d, top), at(a, top), at(r0, peak)], roofColor, seed);
      mesh.face([at(a, top), at(b, top), at(r1, peak), at(r0, peak)], roofColor, seed);
      mesh.face([at(c, top), at(d, top), at(r0, peak), at(r1, peak)], roofColor, seed);
    } else {
      mesh.face([at(b, top), at(c, top), at(r1, peak)], wallColor, seed, [[0, row(top)], [0, row(top)], [0, row(peak)]]);
      mesh.face([at(d, top), at(a, top), at(r0, peak)], wallColor, seed, [[0, row(top)], [0, row(top)], [0, row(peak)]]);
      // Dachüberstand: Traufe nach außen und unten, Giebel nach außen
      const l = [(b[0] - a[0]) / length * 0.3, (b[1] - a[1]) / length * 0.3];
      const w = [(c[0] - b[0]) / across * out, (c[1] - b[1]) / across * out];
      const move = (p, s, t) => [p[0] + l[0] * s + w[0] * t, p[1] + l[1] * s + w[1] * t];
      const eave = top - slope * out + 0.05, ridge = peak + 0.05;
      mesh.face([at(move(a, -1, -1), eave), at(move(b, 1, -1), eave), at(move(r1, 1, 0), ridge), at(move(r0, -1, 0), ridge)], roofColor, seed);
      mesh.face([at(move(c, 1, 1), eave), at(move(d, -1, 1), eave), at(move(r0, -1, 0), ridge), at(move(r1, 1, 0), ridge)], roofColor, seed);
    }
  } else if (roof === 3) {
    const center = outline.reduce((s, p) => [s[0] + p[0] / n, s[1] + p[1] / n], [0, 0]);
    peak = top + Math.min(Math.hypot(center[0] - outline[0][0], center[1] - outline[0][1]) * 0.8, 14);
    for (let i = 0; i < n; i++) mesh.face([at(outline[i], top), at(outline[(i + 1) % n], top), at(center, peak)], roofColor, seed);
  } else {
    const ids = outline.map((p) => mesh.vertex(at(p, top), [0, 1, 0], 0, 0, roofColor, seed));
    for (const k of triangulate(outline)) mesh.indices.push(ids[k]);
  }
  return [low, peak + 0.1];
}

// ---------------------------------------------------------------- Bäume und Laternen

/** Kleine Modelle aus Rotationskörpern: rings = [Radius, Höhe], Farbe pro Körper. */
function lathe(parts) {
  const data = [];
  for (const { rings, sides, color, flag = 0, wobble = 0 } of parts) {
    const point = (r, i) => {
      const [radius, y] = rings[r], a = (i % sides) / sides * Math.PI * 2 + r * 0.4;
      const k = radius * (1 + wobble * (random((i % sides) * 3.7 + r * 11.3) - 0.5));
      return [Math.cos(a) * k, y, Math.sin(a) * k];
    };
    for (let r = 0; r + 1 < rings.length; r++) for (let i = 0; i < sides; i++) {
      const quad = [point(r, i), point(r + 1, i), point(r + 1, i + 1), point(r, i + 1)];
      for (const tri of [[0, 1, 2], [0, 2, 3]]) {
        const [a, b, c] = tri.map((k) => quad[k]);
        const n = cross(sub(b, a), sub(c, a));
        if (Math.hypot(...n) < 1e-6) continue;
        const unit = normalize(n);
        for (const p of [a, b, c]) data.push(...p, ...unit, ...color, flag);
      }
    }
  }
  return new Float32Array(data);
}

const TREE = lathe([
  { rings: [[0.045, 0], [0.03, 0.4]], sides: 5, color: [0.09, 0.06, 0.04] },
  { rings: [[0, 0.26], [0.26, 0.36], [0.36, 0.58], [0.27, 0.82], [0, 1]], sides: 7, color: [0.075, 0.15, 0.04], wobble: 0.35 },
]);
const FIR = lathe([
  { rings: [[0.04, 0], [0.03, 0.2]], sides: 5, color: [0.08, 0.05, 0.035] },
  { rings: [[0, 0.16], [0.27, 0.14], [0.09, 0.5]], sides: 7, color: [0.03, 0.09, 0.045] },
  { rings: [[0, 0.42], [0.2, 0.41], [0, 1]], sides: 7, color: [0.035, 0.1, 0.05] },
]);
const LAMP = lathe([
  { rings: [[0.07, 0], [0.045, 5.6]], sides: 5, color: [0.12, 0.13, 0.14] },
  { rings: [[0, 5.5], [0.3, 5.56], [0.22, 5.8], [0, 5.85]], sides: 6, color: [0.5, 0.48, 0.42], flag: 1 },
]);

export async function buildProps(gl, city, pause) {
  const chunks = new Map();
  const add = (kind, x, y, size, turn) => {
    const key = `${Math.floor(x / CHUNK)},${Math.floor(y / CHUNK)}`;
    if (!chunks.has(key)) chunks.set(key, { tree: [], fir: [], lamp: [], lo: [1e9, 1e9, 1e9], hi: [-1e9, -1e9, -1e9] });
    const chunk = chunks.get(key), h = city.height(x, y);
    chunk[kind].push(x, h - 0.1, -y, size, turn);
    [x, h, -y].forEach((v, i) => { chunk.lo[i] = Math.min(chunk.lo[i], v - 5); chunk.hi[i] = Math.max(chunk.hi[i], v + (i === 1 ? 25 : 5)); });
  };

  for (const edge of city.streets) {
    for (let k = 0; (k + 0.5) * 34 < edge.length; k++) {
      const s = (k + 0.5) * 34;
      if (Math.min(s, edge.length - s) < 14) continue;            // nicht mitten in eine Einmündung stellen
      const [x, y] = city.pointOn(edge, s), [a, b] = city.pointOn(edge, s + 1);
      const l = Math.hypot(a - x, b - y) || 1, side = (k % 2 ? 1 : -1) * (edge.half + 0.7);
      add('lamp', x + (b - y) / l * side, y - (a - x) / l * side, 1, 0);
    }
  }
  await pause(0.3);

  if (city.land) {
    // Straßen und Häuser werden blau übermalt, dort wachsen keine Bäume
    const w = 2048, scale = w / city.width, h = Math.round(city.depth * scale);
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(city.land, 0, 0, w, h);
    ctx.strokeStyle = '#00f';
    const px = (x) => (x - city.grid.x0) * scale, py = (y) => h - (y - city.grid.y0) * scale;
    for (const edge of city.streets) {
      ctx.lineWidth = (edge.half + 5) * 2 * scale;
      ctx.beginPath();
      for (let i = 0; i < edge.coords.length; i += 2) ctx.lineTo(px(edge.coords[i]), py(edge.coords[i + 1]));
      ctx.stroke();
    }
    ctx.fillStyle = '#00f';
    const [count, corners] = new Uint32Array(city.buildings, 0, 2);
    const xy = new Float32Array(city.buildings, 8, corners * 2), sizes = new Uint16Array(city.buildings, 8 + corners * 8, count);
    ctx.lineWidth = 3 * scale;
    for (let i = 0, k = 0; i < count; i++) {
      ctx.beginPath();
      for (let end = k + sizes[i]; k < end; k++) ctx.lineTo(px(xy[k * 2]), py(xy[k * 2 + 1]));
      ctx.closePath(); ctx.fill(); ctx.stroke();
    }
    const pixels = ctx.getImageData(0, 0, w, h).data;
    await pause(0.6);

    // Große Städte bekommen einen größeren Baumabstand, damit die Anzahl beherrschbar bleibt
    const step = Math.max(15, Math.sqrt(city.width * city.depth / 900000)), b = city.bounds;
    let id = 0;
    for (let y = city.grid.y0; y < city.grid.y0 + city.depth; y += step) {
      for (let x = city.grid.x0; x < city.grid.x0 + city.width; x += step) {
        id++;
        const tx = x + (random(id) - 0.5) * step, ty = y + (random(id + 0.3) - 0.5) * step;
        const i = (Math.min(Math.max(Math.round(py(ty)), 0), h - 1) * w + Math.min(Math.max(Math.round(px(tx)), 0), w - 1)) * 4;
        const [red, green, blue] = [pixels[i], pixels[i + 1], pixels[i + 2]], luck = random(id + 0.6);
        if (blue > 60) continue;
        const inCity = tx > b.x0 && tx < b.x1 && ty > b.y0 && ty < b.y1;
        if (red > 128) add(luck < 0.28 ? 'fir' : 'tree', tx, ty, 11 + luck * 11, luck * 40);
        else if (luck < (green > 128 ? 0.02 : inCity ? 0.13 : 0)) add('tree', tx, ty, 5 + random(id + 0.9) * 6, luck * 400);
      }
    }
  }
  await pause(0.9);

  const F = gl.FLOAT, models = { tree: TREE, fir: FIR, lamp: LAMP };
  const shared = Object.fromEntries(Object.entries(models).map(([k, data]) => [k, buffer(gl, data)]));
  return [...chunks.values()].map((chunk) => ({
    lo: chunk.lo, hi: chunk.hi,
    draws: Object.keys(models).filter((kind) => chunk[kind].length).map((kind) => ({
      kind, count: models[kind].length / 10, instances: chunk[kind].length / 5,
      vao: vertexArray(gl, [
        { buffer: shared[kind], stride: 40, attributes: [[0, 3, F], [1, 3, F, 12], [2, 4, F, 24]] },
        { data: new Float32Array(chunk[kind]), stride: 20, divisor: 1, attributes: [[3, 4, F], [4, 1, F, 16]] },
      ]),
    })),
  }));
}

// ---------------------------------------------------------------- Auto

/** Kompaktwagen. Vorne ist +x. Alpha der Farbe: 0 Lack, 0.4 matt, 0.6 Rücklicht, 1 Scheinwerfer. */
export function buildCar(gl) {
  const data = [];
  const face = (points, color, alpha) => {
    const n = normalize(cross(sub(points[1], points[0]), sub(points[2], points[0])));
    for (let i = 1; i + 1 < points.length; i++) for (const p of [points[0], points[i], points[i + 1]]) data.push(...p, ...n, ...color, alpha);
  };
  /** Zieht ein Seitenprofil in die Breite. half(x, y) = halbe Breite an dieser Stelle. */
  const hull = (profile, half, side, edge) => {
    const l = profile.map(([x, y]) => [x, y, -half(x, y)]), r = profile.map(([x, y]) => [x, y, half(x, y)]);
    face(r, side, 0); face([...l].reverse(), side, 0);
    profile.forEach((_, i) => {
      const k = (i + 1) % profile.length;
      face([r[i], l[i], l[k], r[k]], edge(i), 0);
    });
  };
  const paint = [0.72, 0.035, 0.02], glass = [0.015, 0.02, 0.028], dark = [0.02, 0.021, 0.024];
  hull([[-2.05, 0.32], [2.02, 0.3], [2.12, 0.52], [1.98, 0.76], [1.0, 0.94], [-1.95, 0.98], [-2.12, 0.7]],
    (x) => 0.9 - Math.max(0, Math.abs(x) - 1.6) * 0.16, paint, () => paint);
  hull([[1.02, 0.93], [0.28, 1.42], [-1.35, 1.44], [-1.95, 0.97]], (x, y) => 0.84 - (y - 0.93) * 0.36, glass,
    (i) => (i === 1 ? paint : glass));
  // Holme zwischen den Scheiben
  for (const z of [-1, 1]) for (const x of [-0.42, -1.3]) {
    const p = [[x, 0.94, 0.85], [x + 0.09, 0.94, 0.85], [x + 0.09, 1.42, 0.675], [x, 1.42, 0.675]].map(([a, b, c]) => [a, b, c * z]);
    face(z > 0 ? p : p.reverse(), paint, 0);
  }
  for (const z of [-1, 1]) {
    const box = (x, y, w, h, color, alpha, sign) => {
      const p = [[x, y, z * 0.62 - w], [x, y, z * 0.62 + w], [x, y + h, z * 0.62 + w], [x, y + h, z * 0.62 - w]];
      face(sign > 0 ? p.reverse() : p, color, alpha);
    };
    box(2.135, 0.56, 0.18, 0.14, [0.9, 0.9, 0.85], 1, 1);
    box(-2.135, 0.68, 0.17, 0.15, [0.4, 0.01, 0.01], 0.6, -1);
    for (const x of [-1.28, 1.3]) {
      const ring = (r, depth) => Array.from({ length: 14 }, (_, i) => {
        const a = i / 14 * Math.PI * 2;
        return [x + Math.cos(a) * r, 0.33 + Math.sin(a) * r, z * depth];
      });
      const outer = ring(0.33, 0.915), inner = ring(0.33, 0.7), rim = ring(0.2, 0.925);
      face(z > 0 ? outer : [...outer].reverse(), dark, 0.4);
      face(z > 0 ? rim : [...rim].reverse(), [0.4, 0.41, 0.43], 0.4);
      outer.forEach((p, i) => { const k = (i + 1) % 14; face([p, inner[i], inner[k], outer[k]], dark, 0.4); });
    }
  }
  const F = gl.FLOAT, mesh = new Float32Array(data);
  return { vao: vertexArray(gl, [{ data: mesh, stride: 40, attributes: [[0, 3, F], [1, 3, F, 12], [2, 4, F, 24]] }]), count: mesh.length / 10 };
}

export function buildBeam(gl) {
  const data = [];
  for (let i = 0; i <= 24; i++) {
    const a = i / 24 * Math.PI * 2;
    data.push(Math.cos(a), 0, Math.sin(a), Math.cos(a), 1, Math.sin(a));
  }
  return { vao: vertexArray(gl, [{ data: new Float32Array(data), stride: 12, attributes: [[0, 3, gl.FLOAT]] }]), count: 50 };
}
