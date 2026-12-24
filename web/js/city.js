// Loads the city from the Python server and turns it into streets, elevations and a search index.

import { clamp } from './gl.js';

export async function api(path, body) {
  let response;
  try {
    response = await fetch(`/api/${path}`, body === undefined ? undefined : {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error('Der Python-Server antwortet nicht. Läuft „python src/main.py“ noch?');
  }
  const type = response.headers.get('Content-Type') || '';
  if (!type.includes('json')) return response;
  const answer = await response.json();
  if (!response.ok) throw new Error(answer.error || 'Unbekannter Fehler');
  return answer;
}

/** Street width (half, in metres) and rank: the higher, the more important. */
export const ROAD_STYLE = {
  motorway: [6.5, 4], motorway_link: [3.6, 3], trunk: [5.6, 4], trunk_link: [3.4, 3],
  primary: [4.6, 3], primary_link: [3.2, 2], secondary: [4.1, 2], secondary_link: [3.1, 2],
  tertiary: [3.6, 1], tertiary_link: [3, 1], residential: [2.9, 0], living_street: [2.6, 0],
};
const DEFAULT_STYLE = [2.9, 0];

export class City {
  static async load() {
    const [data, terrain, buildings] = await Promise.all([
      api('city'), api('terrain').then((r) => r.arrayBuffer()), api('buildings').then((r) => r.arrayBuffer()),
    ]);
    let land = null;
    if (data.hasLandcover) {
      const blob = await (await api('landcover')).blob();
      land = await createImageBitmap(blob, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    }
    return new City(data, new Float32Array(terrain), buildings, land);
  }

  constructor(data, heights, buildings, land) {
    Object.assign(this, { name: data.name, query: data.query, warnings: data.warnings, roadGroups: data.roadGroups, nodes: data.nodes });
    this.grid = data.grid;
    this.heights = heights;
    this.buildings = buildings;
    this.land = land;
    this.width = (data.grid.cols - 1) * data.grid.cell;
    this.depth = (data.grid.rows - 1) * data.grid.cell;

    this.edges = data.edges;
    this.edges.forEach((edge, id) => {
      edge.id = id;
      [edge.half, edge.rank] = ROAD_STYLE[edge.road] || DEFAULT_STYLE;
      // Both driving directions share one street: the smaller number stands for both
      edge.street = edge.reverse >= 0 ? Math.min(id, edge.reverse) : id;
      if (!edge.coords.length) {
        const other = this.edges[edge.reverse].coords;
        for (let i = other.length - 2; i >= 0; i -= 2) edge.coords.push(other[i], other[i + 1]);
      }
      edge.at = [0];
      for (let i = 2; i < edge.coords.length; i += 2) {
        edge.at.push(edge.at.at(-1) + Math.hypot(edge.coords[i] - edge.coords[i - 2], edge.coords[i + 1] - edge.coords[i - 1]));
      }
      edge.length = edge.at.at(-1);
    });
    this.streets = this.edges.filter((edge) => edge.street === edge.id);
    this.totalMeters = this.streets.reduce((sum, edge) => sum + edge.length, 0);

    const xs = this.nodes.map((n) => n[0]), ys = this.nodes.map((n) => n[1]);
    this.bounds = { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
    this.buildSearchIndex();
  }

  /** Terrain elevation, exactly on the triangles of the terrain model. x = east, y = north. */
  height(x, y) {
    const { x0, y0, cell, rows, cols } = this.grid;
    const fx = clamp((x - x0) / cell, 0, cols - 1.001), fy = clamp((y - y0) / cell, 0, rows - 1.001);
    const c = Math.floor(fx), r = Math.floor(fy), u = fx - c, v = fy - r;
    const i = r * cols + c, h = this.heights;
    const a = h[i], b = h[i + 1], d = h[i + cols], e = h[i + cols + 1];
    return u + v <= 1 ? a + (b - a) * u + (d - a) * v : e + (d - e) * (1 - u) + (b - e) * (1 - v);
  }

  /** Point on a street, `s` metres after its start. */
  pointOn(edge, s) {
    const { at, coords } = edge;
    let lo = 0, hi = at.length - 2;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (at[mid] <= s) lo = mid; else hi = mid - 1; }
    const t = clamp((s - at[lo]) / (at[lo + 1] - at[lo] || 1), 0, 1), i = lo * 2;
    return [coords[i] + (coords[i + 2] - coords[i]) * t, coords[i + 1] + (coords[i + 3] - coords[i + 1]) * t];
  }

  nearestNode(x, y) {
    let best = 0, bestDistance = Infinity;
    this.nodes.forEach(([nx, ny], i) => {
      const d = (nx - x) ** 2 + (ny - y) ** 2;
      if (d < bestDistance) { best = i; bestDistance = d; }
    });
    return best;
  }

  /** Nearest street: { edge, s } */
  nearestRoad(x, y) {
    let best = { edge: this.streets[0], s: 0 }, bestDistance = Infinity;
    for (const edge of this.streets) {
      const c = edge.coords;
      for (let i = 0; i + 3 < c.length; i += 2) {
        const dx = c[i + 2] - c[i], dy = c[i + 3] - c[i + 1];
        const t = clamp(((x - c[i]) * dx + (y - c[i + 1]) * dy) / (dx * dx + dy * dy || 1), 0, 1);
        const d = (c[i] + dx * t - x) ** 2 + (c[i + 1] + dy * t - y) ** 2;
        if (d < bestDistance) {
          bestDistance = d;
          best = { edge, s: edge.at[i / 2] + t * (edge.at[i / 2 + 1] - edge.at[i / 2]) };
        }
      }
    }
    return best;
  }

  buildSearchIndex() {
    const groups = new Map();
    for (const edge of this.streets) {
      if (!edge.name) continue;
      if (!groups.has(edge.name)) groups.set(edge.name, []);
      groups.get(edge.name).push(edge);
    }
    this.places = [...groups].map(([name, edges]) => {
      edges.sort((a, b) => b.length - a.length);
      const meters = edges.reduce((sum, e) => sum + e.length, 0);
      return { name, key: plain(name), node: edges[0].v, meters };
    }).sort((a, b) => a.name.localeCompare(b.name, 'de'));
  }

  search(text) {
    const key = plain(text);
    if (!key) return [];
    const score = (p) => (p.key.startsWith(key) ? 0 : p.key.includes(` ${key}`) ? 1 : 2);
    return this.places.filter((p) => p.key.includes(key))
      .sort((a, b) => score(a) - score(b) || b.meters - a.meters).slice(0, 7);
  }

  nodeName(node) {
    const edge = this.edges.find((e) => (e.u === node || e.v === node) && e.name);
    return edge ? edge.name : 'Straße ohne Namen';
  }
}

/** "Mühlenstraße" -> "muhlenstrasse", so that "muhlenstr" and "mühlenstr" are found as well. */
const plain = (text) => text.toLowerCase().replace(/ß/g, 'ss').normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
