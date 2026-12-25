// Ties everything together: loading, input, tools and the render loop.

import { City, api } from './city.js';
import { CameraRig, makeCamera } from './camera.js';
import { Drive } from './drive.js';
import { Minimap } from './minimap.js';
import { Renderer, lightAt } from './renderer.js';
import { buildBand } from './meshes.js';
import { clamp } from './gl.js';
import { distanceText, escape, heightProfile, icon, junctionSign, turnSign } from './signs.js';

const $ = (id) => document.getElementById(id);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const german = (value, digits = 0) => value.toLocaleString('de-DE', { maximumFractionDigits: digits, minimumFractionDigits: digits });
const setText = (element, text) => { if (element.textContent !== text) element.textContent = text; };

const RACERS = {
  dijkstra: { name: 'Dijkstra', color: '#ff6a5c', glow: [1, 0.16, 0.1], hint: 'breitet sich gleichmäßig in alle Richtungen aus' },
  astar: { name: 'A*', color: '#4fe39a', glow: [0.08, 0.95, 0.36], hint: 'schätzt die Restentfernung und strebt zum Ziel' },
  bidirectional: { name: 'Bidirektional', color: '#62b4ff', glow: [0.1, 0.42, 1], hint: 'sucht von Start und Ziel gleichzeitig' },
  greedy: { name: 'Greedy', color: '#ffd04a', glow: [1, 0.62, 0.06], hint: 'läuft stur aufs Ziel zu, der Weg ist oft länger' },
};
// During the race the city is almost dark, so that only the search glows
const RACE_LIGHT = { ...lightAt(0), sun: [0.02, 0.03, 0.05], sky: [0.016, 0.022, 0.04], ground: [0.01, 0.012, 0.018], night: 0.22 };
const ROUTE_COLOR = [0.05, 0.42, 1.2], GOAL_COLOR = [1.6, 0.16, 0.08], ARROW_COLOR = [0.95, 0.95, 0.9];

let city, renderer, rig, drive, minimap;
const input = { gas: false, brake: false, boost: false };
const app = {
  hour: 17.3, tab: 'route', goal: null, route: null, plan: null, wave: null, race: null, reach: null, busy: false,
  arrows: [], time: 0,
};

// ================================================================ Loading

async function start() {
  try {
    await waitForServer();
    const data = City.load();
    showLoading($('loader-city').textContent, 'Stadt übertragen', 0.92);
    city = await data;
    renderer = renderer || new Renderer($('scene'));
    let last = performance.now();
    await renderer.load(city, async (text, part) => {
      if (performance.now() - last < 60) return;
      showLoading(city.name, text, 0.92 + part * 0.08);
      await wait(0);                                // let the browser paint in between
      last = performance.now();
    });
    setUp();
  } catch (error) {
    console.error(error);
    showLoading($('loader-city').textContent, error.message, 0);
  }
}

async function waitForServer() {
  for (;;) {
    const status = await api('status');
    showLoading((status.city || '').split(',')[0], status.text || 'Bereit', status.progress * 0.92);
    $('loader-retry').hidden = status.state !== 'error';
    $('loader-return').hidden = !status.canReturn;
    if (status.state === 'ready') return;
    await wait(350);
  }
}

function showLoading(name, text, progress) {
  setText($('loader-city'), name || 'Street Navigator');
  setText($('loader-text'), text);
  $('loader-bar').style.width = `${progress * 100}%`;
}

async function loadOtherCity(name) {
  try {
    await api('load', { city: name });
    location.reload();
  } catch (error) { toast(error.message); setText($('loader-text'), error.message); }
}

// ================================================================ Setup

const storageKey = () => `street-navigator:${city.query}:${city.edges.length}`;

function setUp() {
  document.title = `${city.name} – Street Navigator`;
  setText($('city-name'), city.name);
  for (const box of $('avoid').querySelectorAll('input')) box.parentElement.hidden = !city.roadGroups.includes(box.value);
  showAvoid();

  drive = new Drive(city, { onEdge: () => { app.arrowsDirty = true; }, onFinish: finishDrive, onDeadEnd: () => toast('Sackgasse, das Auto wendet.') });
  minimap = new Minimap($('minimap'), city);

  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(storageKey())) || {}; } catch { /* no storage available */ }
  for (const id of saved.explored || []) if (city.edges[id]) { drive.discover(city.edges[id]); minimap.discover(city.edges[id]); }
  drive.onDiscover = (edge) => { minimap.discover(edge); app.saveSoon = 2; };
  if (city.edges[saved.edge]) drive.place(city.edges[saved.edge], saved.s);
  else drive.place(downtown());

  rig = new CameraRig($('scene'), city, { onClick: clickScene, onModeChange: showCameraMode });
  app.glows = Object.keys(RACERS).map(() => renderer.roads.createGlow());

  setHour(app.hour);
  document.body.classList.remove('loading');
  if (innerWidth <= 820) togglePanel(false);
  if (city.warnings.length) toast(city.warnings.join(' '), 6000);
  requestAnimationFrame((now) => { lastFrame = now; frame(now); });
  setTimeout(() => {
    if (rig.mode !== 'map' || app.race) return;
    rig.setMode('follow', 'chase');
    rig.fly(3.4);
    if (!saved.edge) toast('Pfeiltasten oder WASD: fahren und die Abzweigung wählen', 6000);
  }, 1100);
}

/** Starting point: a larger street where most of the junctions are. */
function downtown() {
  const cells = new Map();
  for (const [x, y] of city.nodes) {
    const key = `${Math.round(x / 400)},${Math.round(y / 400)}`;
    const cell = cells.get(key) || [0, 0, 0];
    cells.set(key, [cell[0] + 1, cell[1] + x, cell[2] + y]);
  }
  const [n, x, y] = [...cells.values()].reduce((a, b) => (b[0] > a[0] ? b : a));
  const near = (edge) => Math.hypot(edge.coords[0] - x / n, edge.coords[1] - y / n);
  const candidates = city.streets.filter((e) => e.rank >= 1 && e.length > 60);
  return (candidates.length ? candidates : city.streets).reduce((a, b) => (near(b) < near(a) ? b : a));
}

function save() {
  try {
    localStorage.setItem(storageKey(), JSON.stringify({ explored: [...drive.explored], edge: drive.edge.id, s: drive.s }));
  } catch { /* storage full or blocked: then do without it */ }
}

// ================================================================ Render loop

let lastFrame = 0;

function frame(now) {
  requestAnimationFrame(frame);
  const dt = clamp((now - lastFrame) / 1000, 0.001, 0.08);
  lastFrame = now;
  app.time += dt;

  drive.update(dt, input);
  const car = drive.pose(dt), camera = rig.update(dt, car);
  app.car = car;
  updateArrows();
  renderer.render({ views: app.race ? raceViews(dt) : [cityView(camera, dt)], light: app.race ? RACE_LIGHT : app.light, time: app.time, car });
  updateHud(car);

  if (app.saveSoon > 0 && (app.saveSoon -= dt) <= 0) save();
}

function cityView(camera, dt) {
  const layers = [], beams = [];
  const wave = app.wave;
  if (wave) {
    wave.limit = Math.min(wave.limit + dt * wave.rate, wave.steps * 1.2);
    if (wave.limit >= wave.steps && !wave.done) { wave.done = true; showRoute(); }
    if (wave.done) wave.alpha = Math.max(0, wave.alpha - dt * 0.45);
    if (wave.alpha > 0) layers.push({ mesh: app.glows[0], mode: 0, color: wave.color, limit: wave.limit, span: wave.steps, width: 5, minPixel: 0.0024, alpha: wave.alpha, ghost: 0.25 * wave.alpha });
    else app.wave = null;
  }
  if (app.reach && app.tab === 'reach') {
    layers.push({ mesh: app.glows[0], mode: 1, limit: app.reach.limit, span: app.reach.limit, width: 4.5, minPixel: 0.0022, ghost: 0.22 });
  }
  if (app.route) {
    app.route.shown = Math.min(app.route.shown + dt * app.route.band.length / 1.3, app.route.band.length + 1);
    layers.push({ mesh: app.route.band, mode: 2, color: ROUTE_COLOR, from: drive.mode === 'route' ? drivenMeters() + 4 : 0, limit: app.route.shown, width: 1.5, minPixel: 0.003, lift: 0.05, ghost: 0.35 });
  }
  if (camera.distance < 700) layers.push(...app.arrows);
  if (app.goal !== null) beams.push({ at: rig.ground(...city.nodes[app.goal]), color: GOAL_COLOR });
  if (rig.mode === 'map' && camera.distance > 500) beams.push({ at: app.car.position, color: [0.3, 0.9, 1.6] });
  return { camera, layers, beams };
}

/** How many metres of the planned route are already behind the car. */
const drivenMeters = () => app.route.band.length - drive.queue.reduce((sum, e) => sum + e.length, 0) - (drive.edge.length - drive.s);

/** Arrows on the road show the possible exits of the next junction. */
function updateArrows() {
  const key = `${drive.edge.id}:${drive.choice}:${drive.next?.id}`;
  if (key === app.arrowKey) return;
  app.arrowKey = key;
  app.arrows.forEach((layer) => layer.mesh.free());
  app.arrows = [];
  const next = drive.next;
  for (const option of drive.options) {
    const active = option.edge === next;
    if (option.direction === 'back' || (!active && drive.mode !== 'manual')) continue;
    const start = Math.min(option.edge.half + 2, option.edge.length * 0.2), end = Math.min(active ? 34 : 20, option.edge.length * 0.9);
    const line = [];
    for (let s = start; s <= end; s += 2) line.push(...city.pointOn(option.edge, s));
    if (line.length < 4) continue;
    app.arrows.push({ mesh: buildBand(renderer.gl, city, [line], 1), mode: 2, color: active ? ARROW_COLOR : [0.42, 0.46, 0.52], limit: 1e9, width: active ? 1.25 : 0.6, minPixel: 0, lift: 0.07, alpha: active ? 1 : 0.6 });
  }
}

// ================================================================ Displays

let signKey = '';
function updateHud(car) {
  const kmh = Math.round(car.speed * 3.6), limit = drive.edge.speed;
  setText($('speed').firstElementChild, String(kmh));
  $('speed').classList.toggle('over', kmh > limit + 5 && drive.mode === 'manual');
  setText($('limit'), String(limit));
  setText($('street'), drive.edge.name || 'Straße ohne Namen');

  const rest = drive.edge.length - drive.s;
  const guided = drive.mode === 'route' && app.route?.steps;
  if (guided) {
    const driven = drivenMeters();
    const k = app.route.steps.findIndex((step) => step.at > driven + 3), step = app.route.steps[k];
    if (step) {
      const meters = Math.round((step.at - driven) / 10) * 10, key = `turn:${k}:${meters}`;
      if (key !== signKey) { signKey = key; $('signpost').innerHTML = turnSign(step, meters); }
    }
    if (app.stepShown !== k) {
      app.stepShown = k;
      [...$('route-steps').children].forEach((li, i) => li.classList.toggle('done', k < 0 || i < k));
    }
  } else {
    const near = Math.round(rest / 10) * 10, choice = drive.options.findIndex((o) => o.edge === drive.next);
    const key = `${drive.edge.id}:${choice}:${near}`;
    if (key !== signKey) { signKey = key; $('signpost').innerHTML = junctionSign(drive.options, choice < 0 ? drive.choice : choice, near); }
  }

  const automatic = drive.mode !== 'manual';
  $('autobar').hidden = !automatic || !!app.race;
  document.body.classList.toggle('auto', automatic);
  if (automatic) setText($('auto-text'), drive.mode === 'explore' ? 'Das Auto erkundet die Stadt' : 'Das Auto fährt selbst');
  $('btn-explore').setAttribute('aria-pressed', drive.mode === 'explore');
  setText($('explored'), `${german(drive.exploredMeters / city.totalMeters * 100, 1)} % entdeckt, ${german(drive.exploredMeters / 1000, 1)} von ${german(city.totalMeters / 1000)} km`);
  if (!app.race) minimap.draw(car.map, car.yaw, app.goal !== null ? city.nodes[app.goal] : null, 380 + car.speed * 9);
}

function setHour(hour) {
  app.hour = hour;
  app.light = lightAt(hour);
  $('hour').value = hour;
  const minutes = Math.round(hour * 60) % 1440;
  setText($('clock'), `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`);
}

function showCameraMode(mode) {
  document.body.classList.toggle('map-view', mode === 'map');
  $('btn-map').setAttribute('aria-pressed', mode === 'map');
  $('popup').hidden = true;
}

let toastTimer;
function toast(text, ms = 3200) {
  const box = $('toast');
  box.textContent = text;
  box.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.remove('show'), ms);
}

/** Runs a server request and disables the button in the meantime. */
async function ask(button, work) {
  if (app.busy) return;
  app.busy = button.disabled = true;
  try { await work(); } catch (error) { toast(error.message, 5000); }
  app.busy = button.disabled = false;
}

// ================================================================ Route

const pathCoords = (ids) => ids.map((id) => city.edges[id].coords);
const panelShift = () => (innerWidth > 820 ? 0.13 : 0);

function setRoute(path, steps = null) {
  clearRoute();
  const edges = path.map((id) => city.edges[id]);
  if (!edges.length) return;
  app.route = { edges, steps, shown: 0, band: buildBand(renderer.gl, city, pathCoords(path), 1.5) };
  minimap.route = pathCoords(path).flat();
}

function clearRoute() {
  app.route?.band.free();
  app.route = null;
  app.stepShown = undefined;
  if (minimap) minimap.route = null;
}

function setGoal(node, name) {
  app.goal = node;
  $('goal').value = name || city.nodeName(node);
  $('route-result').hidden = true;
  if (drive.mode === 'route') drive.stop();
  clearRoute();
}

/** Converts a search result into glow values per street. */
function exploredSpans(explored) {
  const spans = new Map();
  for (const [id, from, to] of explored) {
    const street = city.edges[id].street, span = street === id ? [from, to] : [to, from];
    const known = spans.get(street);
    if (!known || Math.min(...span) < Math.min(...known)) spans.set(street, span);
  }
  return spans;
}

const overviewPoints = (answer) => [...new Set(answer.explored.map(([id]) => city.edges[id].v))].map((v) => city.nodes[v]);

function needGoal() {
  if (app.goal === null) { $('goal').focus(); throw new Error('Wähle zuerst ein Ziel: Straße eintippen oder auf die Karte klicken.'); }
  if (app.goal === drive.edge.v) throw new Error('Du bist schon am Ziel.');
}

/** Street types to avoid. Only types that exist in this city are offered. */
const avoided = () => [...$('avoid').querySelectorAll('label:not([hidden]) input:checked')].map((box) => box.value);
const showAvoid = () => { $('avoid').hidden = app.tab === 'commands' || !city.roadGroups.length; };
const unavoidableText = (meters) => (meters > 0 ? `Ganz vermeiden geht hier nicht: ${distanceText(meters)} führen über solche Straßen.` : '');

function searchRoute() {
  return ask($('route-start'), async () => {
    needGoal();
    drive.stop();
    drive.speed = 0;
    const algorithm = $('algorithm').value;
    const answer = await api('route', { start: drive.edge.v, goal: app.goal, algorithm, profile: chosen('profile'), avoid: avoided() });
    clearRoute();
    app.reach = null;
    app.plan = answer;
    app.glows[0].fill(exploredSpans(answer.explored));
    app.wave = { steps: answer.steps, limit: 0, rate: answer.steps / clamp(answer.steps / 500, 1.3, 3.6), alpha: 1, color: RACERS[algorithm].glow };
    rig.frame(overviewPoints(answer), { shift: panelShift(), seconds: 1.2 });
    if (innerWidth <= 820) togglePanel(false);
    $('route-result').hidden = true;
  });
}

/** The search wave has reached the goal: show the route and the directions. */
function showRoute() {
  const plan = app.plan;
  // The route begins at the end of the street the car is currently on
  setRoute([drive.edge.id, ...plan.path], plan.directions.map((s, i) => ({ ...s, at: i ? s.at + drive.edge.length : 0 })));
  const fact = (value, label) => `<div><strong>${value}</strong>${label}</div>`;
  $('route-facts').innerHTML = fact(distanceText(plan.meters), 'Strecke') + fact(`${Math.max(1, Math.round(plan.seconds / 60))} min`, 'Fahrzeit')
    + fact(`${german(plan.ascent)} m`, 'bergauf') + fact(german(plan.steps), 'Kreuzungen untersucht');
  setText($('route-note'), unavoidableText(plan.unavoidable));
  const profile = heightProfile(plan.profile);
  $('route-profile').innerHTML = profile.svg;
  $('route-profile').setAttribute('aria-label', `Höhenprofil. ${profile.text}`);
  setText($('route-heights'), profile.text);
  $('route-steps').innerHTML = plan.directions.map((s) => `<li>${icon(s.icon)}<span>${escape(s.text)}</span><span>${distanceText(s.at)}</span></li>`).join('');
  $('route-result').hidden = false;
}

function driveRoute() {
  if (!app.route) return;
  drive.follow(app.route.edges.slice(1));
  rig.setMode('follow', 'high');
  if (innerWidth <= 820) togglePanel(false);
}

function finishDrive() {
  const name = drive.edge.name;
  toast(app.goal !== null && app.tab !== 'commands' ? `Ziel erreicht${name ? `: ${name}` : ''}` : 'Ansage abgefahren');
  if (app.tab !== 'commands') app.goal = null;
  if (app.goal === null) $('goal').value = '';
  $('route-result').hidden = true;
  clearRoute();
  save();
}

// ================================================================ Race

function startRace() {
  return ask($('race-start'), async () => {
    needGoal();
    drive.stop();
    drive.speed = 0;
    const { results } = await api('race', { start: drive.edge.v, goal: app.goal, profile: 'length', avoid: avoided() });
    endRace();
    clearRoute();
    app.wave = app.reach = null;
    const most = Math.max(...results.map((r) => r.steps));
    app.race = {
      limit: 0, rate: most / 6, most,
      lanes: results.map((result, i) => {
        app.glows[i].fill(exploredSpans(result.explored));
        return { result, glow: app.glows[i], racer: RACERS[result.algorithm], shown: 0, band: buildBand(renderer.gl, city, pathCoords(result.path), 1.5) };
      }),
    };
    const widest = results.reduce((a, b) => (b.explored.length > a.explored.length ? b : a));
    rig.frame(overviewPoints(widest), { pitch: 1.4, seconds: 1.4 });
    document.body.classList.add('racing');
    $('race-close').hidden = false;
    setText($('race-start'), 'Nochmal starten');
    setText($('race-verdict'), '');
    $('race-result').innerHTML = app.race.lanes.map(({ racer }) => `<li style="--color:${racer.color}"><b>${racer.name}</b><span></span><i></i><small>${racer.hint}</small></li>`).join('');
    $('race-labels').innerHTML = app.race.lanes.map(({ racer }) => `<div style="--color:${racer.color}"><strong>${racer.name}</strong><span></span></div>`).join('');
    $('race-labels').hidden = false;
  });
}

function raceViews(dt) {
  const race = app.race;
  if (!rig.flight || rig.flight.t > 0.7) race.limit += dt * race.rate;
  const panel = innerWidth > 820 ? 362 / innerWidth : 0, w = (1 - panel) / 2, aspect = (w * innerWidth) / (innerHeight / 2);
  const c = rig.current, camera = makeCamera(c.focus, c.yaw, c.pitch, c.distance, aspect, city);
  const goal = rig.ground(...city.nodes[app.goal]);
  const views = race.lanes.map((lane, i) => {
    const { result, racer } = lane, limit = Math.min(race.limit, result.steps), found = race.limit >= result.steps;
    const col = i % 2, row = i < 2 ? 1 : 0;
    if (found) lane.shown = Math.min(lane.shown + dt * lane.band.length / 0.9, lane.band.length + 1);
    const label = $('race-labels').children[i], line = $('race-result').children[i];
    Object.assign(label.style, { left: `${(panel + col * w) * 100}%`, width: `${w * 100}%`, top: row ? '0' : '50%', height: '50%' });
    const count = `${german(Math.floor(limit))} Kreuzungen`;
    setText(label.lastElementChild, found ? `${count}, Weg ${distanceText(result.meters)}` : count);
    setText(line.children[1], count);
    line.children[2].style.setProperty('--part', `${limit / race.most * 100}%`);
    return {
      camera, area: [panel + col * w, row * 0.5, w, 0.5], detail: false, showCar: false,
      layers: [
        { mesh: lane.glow, mode: 0, color: racer.glow, limit: race.limit, span: race.most, width: 5, minPixel: 0.0036, alpha: found ? 0.75 : 1 },
        { mesh: lane.band, mode: 2, color: racer.glow.map((v) => 0.45 + v * 0.75), limit: lane.shown, width: 2, minPixel: 0.0062, lift: 1 },
      ],
      beams: [{ at: goal, color: GOAL_COLOR }, { at: app.car.position, color: [0.3, 0.9, 1.6] }],
    };
  });
  if (!race.finished && race.limit >= race.most) { race.finished = true; showVerdict(); }
  return views;
}

function showVerdict() {
  const by = Object.fromEntries(app.race.lanes.map((lane) => [lane.result.algorithm, lane.result]));
  const saving = Math.round((1 - by.astar.steps / by.dijkstra.steps) * 100), detour = by.greedy.meters - by.dijkstra.meters;
  const greedy = detour > 5 ? `Greedy brauchte nur ${german(by.greedy.steps)} Kreuzungen, fährt dafür aber ${distanceText(detour)} Umweg.`
    : 'Greedy fand hier zufällig auch den kürzesten Weg, garantiert ist das nicht.';
  setText($('race-verdict'), `A* findet denselben Weg wie Dijkstra und untersucht ${saving} % weniger Kreuzungen. ${greedy} ${unavoidableText(by.dijkstra.unavoidable)}`.trim());
}

function endRace() {
  if (!app.race) return;
  app.race.lanes.forEach((lane) => lane.band.free());
  app.race = null;
  document.body.classList.remove('racing');
  $('race-labels').hidden = $('race-close').hidden = true;
  setText($('race-start'), 'Duell starten');
}

// ================================================================ Reachability

function startReach() {
  return ask($('reach-start'), async () => {
    let answer, avoid;
    do {                                            // the selection can change while Python is calculating
      avoid = avoided();
      answer = await api('reach', { start: drive.edge.v, avoid });
    } while (avoid.join() !== avoided().join());
    if (app.tab !== 'reach') return;
    const spans = exploredSpans(answer.edges);
    clearRoute();
    app.wave = null;
    app.glows[0].fill(spans);
    app.reach = { spans, limit: 0 };
    updateReach();
    rig.frame(reachPoints(), { shift: panelShift() });
  });
}

function reachPoints() {
  const points = [...app.reach.spans].filter(([, span]) => Math.min(...span) <= app.reach.limit).map(([id]) => city.nodes[city.edges[id].u]);
  return points.length ? points : [city.nodes[drive.edge.v]];
}

function updateReach() {
  const minutes = +$('reach-time').value;
  setText($('reach-minutes'), minutes === 1 ? '1 Minute' : `${german(minutes, minutes % 1 ? 1 : 0)} Minuten`);
  if (!app.reach) return;
  app.reach.limit = minutes * 60;
  let meters = 0;
  for (const [id, [a, b]] of app.reach.spans) {
    const from = Math.min(a, b), to = Math.max(a, b);
    if (from <= app.reach.limit) meters += city.edges[id].length * clamp((app.reach.limit - from) / (to - from || 1), 0, 1);
  }
  setText($('reach-km'), `${german(meters / 1000)} km (${german(meters / city.totalMeters * 100)} %)`);
}

// ================================================================ Commands

function runCommands(event) {
  event.preventDefault();
  ask(event.target.querySelector('button'), async () => {
    setText($('command-note'), '');
    const answer = await api('commands', { edge: drive.edge.id, text: $('command-text').value, loopKm: $('loop').checked ? +$('loop-range').value : null });
    const skipped = answer.skipped === 1 ? ' 1 Abzweigung in eine Sackgasse ausgelassen.' : answer.skipped ? ` ${answer.skipped} Abzweigungen in Sackgassen ausgelassen.` : '';
    setText($('command-note'), (answer.message || `${answer.done === 1 ? '1 Kommando' : `${answer.done} Kommandos`}, ${distanceText(answer.meters)} Strecke.`) + skipped);
    if (!answer.path.length) return;
    app.goal = null;
    app.reach = app.wave = null;
    setRoute([drive.edge.id, ...answer.path]);
    drive.follow(app.route.edges.slice(1));
    rig.setMode('follow', 'high');
    if (innerWidth <= 820) togglePanel(false);
  });
}

// ================================================================ Input

function clickScene(clientX, clientY) {
  if (app.race) return;
  if (!$('popup').hidden) { $('popup').hidden = true; return; }
  const spot = rig.pick(clientX, clientY);
  if (!spot) return;
  const { edge, s } = city.nearestRoad(...spot);
  app.spot = { edge, s, node: s > edge.length / 2 ? edge.v : edge.u };
  const popup = $('popup');
  popup.firstElementChild.textContent = edge.name || 'Straße ohne Namen';
  popup.hidden = false;
  popup.style.left = `${clamp(clientX, 150, innerWidth - 150)}px`;
  popup.style.top = `${Math.max(clientY, 120)}px`;
}

function showTab(name) {
  if (app.tab === name) return;
  endRace();
  app.tab = name;
  for (const tab of document.querySelectorAll('[role=tab]')) {
    const active = tab.id === `tab-${name}`;
    tab.setAttribute('aria-selected', active);
    tab.tabIndex = active ? 0 : -1;
    $(tab.getAttribute('aria-controls')).hidden = !active;
  }
  $('goal-box').hidden = !['route', 'race'].includes(name);
  if (city) showAvoid();
  if (name === 'reach') startReach();
}

const chosen = (group) => $(group).querySelector('[aria-checked=true]').dataset.value;
function choiceGroup(id, onChange) {
  $(id).addEventListener('click', (event) => {
    const button = event.target.closest('button');
    if (!button) return;
    for (const other of $(id).children) other.setAttribute('aria-checked', other === button);
    onChange?.(button.dataset.value);
  });
}

function togglePanel(open = document.body.classList.contains('panel-closed')) {
  document.body.classList.toggle('panel-closed', !open);
  $('panel-toggle').setAttribute('aria-expanded', open);
}

function toggleExplore() {
  if (drive.mode === 'explore') return drive.stop();
  endRace();
  clearRoute();
  $('route-result').hidden = true;
  app.wave = null;
  drive.explore();
  if (rig.mode === 'map') rig.setMode('follow', 'high');
}

function toggleMap() {
  if (app.race) return;
  if (rig.mode === 'map') rig.setMode('follow');
  else rig.setMode('map');
}

const KEYS = { ArrowUp: 'gas', KeyW: 'gas', ArrowDown: 'brake', KeyS: 'brake', ArrowLeft: 'left', KeyA: 'left', ArrowRight: 'right', KeyD: 'right' };

function press(action, down) {
  if (action === 'gas' || action === 'brake') {
    if (down && !input[action]) {
      if (drive.mode !== 'manual') { drive.stop(); toast('Du fährst jetzt selbst'); }
      if (rig.mode === 'map' && !app.race) rig.setMode('follow');
      // Reversing from a standstill means turning around, as in the original program
      if (action === 'brake' && drive.speed < 0.5) toast(drive.turnAround() ? 'Gewendet' : 'In einer Einbahnstraße kannst du nicht wenden.');
    }
    input[action] = down;
  } else if (down) drive.steer(action === 'left' ? -1 : 1);
}

function listen() {
  addEventListener('keydown', (event) => {
    if (!drive || event.ctrlKey || event.metaKey || event.altKey || $('city-dialog').open) return;
    if (event.target.matches('input, select, textarea')) { if (event.key === 'Escape') event.target.blur(); return; }
    input.boost = event.shiftKey;
    if (KEYS[event.code]) {
      if (event.target.matches('[role=tab], [role=radio]') && event.code.startsWith('Arrow')) return;
      event.preventDefault();
      if (!event.repeat) press(KEYS[event.code], true);
      return;
    }
    if (event.repeat) return;
    const shortcuts = {
      KeyC: () => !app.race && rig.nextView(), KeyM: toggleMap, KeyE: toggleExplore, KeyH: () => document.body.classList.toggle('photo'),
      KeyT: () => setHour([8, 13, 17.3, 18.7, 23].find((h) => h > app.hour + 0.1) ?? 8),
      Escape: () => { $('popup').hidden = true; document.body.classList.remove('photo'); if (app.race) closeRace(); },
    };
    shortcuts[event.code]?.();
  });
  addEventListener('keyup', (event) => { input.boost = event.shiftKey; const key = KEYS[event.code]; if (key === 'gas' || key === 'brake') input[key] = false; });
  addEventListener('blur', () => { input.gas = input.brake = input.boost = false; });
  addEventListener('pagehide', () => drive && save());

  for (const button of $('touch').children) {
    button.addEventListener('pointerdown', (e) => { e.preventDefault(); press(button.dataset.key, true); });
    for (const type of ['pointerup', 'pointercancel', 'pointerleave']) button.addEventListener(type, () => press(button.dataset.key, false));
  }

  const tabs = [...document.querySelectorAll('[role=tab]')];
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => showTab(tab.id.slice(4)));
    tab.addEventListener('keydown', (event) => {
      const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
      if (!step) return;
      const next = tabs[(i + step + tabs.length) % tabs.length];
      showTab(next.id.slice(4)); next.focus();
    });
  });
  choiceGroup('profile');
  choiceGroup('pace', (value) => { drive.pace = +value; });

  $('route-start').onclick = searchRoute;
  $('route-drive').onclick = driveRoute;
  $('route-clear').onclick = () => { if (drive.mode === 'route') drive.stop(); app.goal = null; $('goal').value = ''; $('route-result').hidden = true; clearRoute(); };
  $('race-start').onclick = startRace;
  $('race-close').onclick = closeRace;
  $('reach-start').onclick = startReach;
  $('reach-time').oninput = updateReach;
  $('avoid').onchange = () => { if (app.tab === 'reach') startReach(); };
  $('command-form').onsubmit = runCommands;
  $('loop').onchange = () => { $('loop-length').hidden = !$('loop').checked; };
  $('loop-range').oninput = () => setText($('loop-km'), `${$('loop-range').value} km`);
  $('page-commands').querySelector('.keys').onclick = (event) => {
    const word = event.target.dataset.word, field = $('command-text');
    if (word) field.value = field.value.trim() ? `${field.value.replace(/[\s,]+$/, '')}, ${word}` : word;
  };
  $('hour').oninput = (event) => setHour(+event.target.value);
  $('btn-view').onclick = () => rig.nextView();
  $('btn-map').onclick = $('minimap').onclick = toggleMap;
  $('minimap').onkeydown = (event) => { if (event.key === 'Enter') toggleMap(); };
  $('btn-explore').onclick = toggleExplore;
  $('auto-stop').onclick = () => drive.stop();
  $('panel-toggle').onclick = () => togglePanel();
  $('popup-go').onclick = () => {
    $('popup').hidden = true;
    setGoal(app.spot.node, app.spot.edge.name);
    if (!['route', 'race'].includes(app.tab)) showTab('route');
    if (app.tab === 'race') startRace(); else searchRoute();
  };
  $('popup-place').onclick = () => {
    $('popup').hidden = true;
    clearRoute();
    $('route-result').hidden = true;
    drive.place(app.spot.edge, app.spot.s);
    if (app.tab === 'reach') startReach(); else rig.setMode('follow', 'chase');
  };
  // After a click, the keyboard should control the car again
  $('scene').tabIndex = -1;
  $('scene').addEventListener('pointerdown', () => $('scene').focus({ preventScroll: true }));
  $('corner').addEventListener('pointerup', () => setTimeout(() => $('scene').focus({ preventScroll: true })));

  $('change-city').onclick = () => { $('city-input').value = ''; $('city-dialog').showModal(); };
  $('city-cancel').onclick = () => $('city-dialog').close();
  $('city-form').onsubmit = (event) => {
    const name = $('city-input').value.trim();
    if (!name) { event.preventDefault(); return; }
    save();
    loadOtherCity(name);
  };
  $('loader-form').onsubmit = (event) => { event.preventDefault(); if ($('loader-input').value.trim()) loadOtherCity($('loader-input').value.trim()); };
  $('loader-return').onclick = async () => { await api('return', {}); };
  listenGoal();
}

function closeRace() {
  endRace();
  rig.setMode('follow', 'chase');
}

function listenGoal() {
  const field = $('goal'), list = $('goal-list');
  let hits = [], active = 0;
  const close = () => { list.hidden = true; field.setAttribute('aria-expanded', 'false'); };
  const mark = () => [...list.children].forEach((li, i) => li.setAttribute('aria-selected', i === active));
  const take = (hit) => { if (hit) { setGoal(hit.node, hit.name); close(); field.blur(); } };
  field.addEventListener('input', () => {
    app.goal = null;
    hits = city.search(field.value); active = 0;
    list.innerHTML = hits.map((hit) => `<li role="option">${escape(hit.name)}<span>${distanceText(hit.meters)}</span></li>`).join('');
    list.hidden = !hits.length;
    field.setAttribute('aria-expanded', String(!!hits.length));
    mark();
  });
  field.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (hits.length) active = (active + (event.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length;
      mark();
    } else if (event.key === 'Enter' && !list.hidden) take(hits[active]);
    else if (event.key === 'Escape') close();
  });
  field.addEventListener('blur', () => setTimeout(close, 120));
  list.addEventListener('pointerdown', (event) => {
    event.preventDefault();
    const li = event.target.closest('li');
    if (li) take(hits[[...list.children].indexOf(li)]);
  });
}

// For experimenting in the browser console: navigator3d.drive, navigator3d.app ...
window.navigator3d = { app, input, get drive() { return drive; }, get rig() { return rig; }, get city() { return city; }, get renderer() { return renderer; }, setHour };

$('scene').addEventListener('webglcontextlost', (event) => { event.preventDefault(); toast('Die Grafikkarte hat die Ansicht beendet. Lade die Seite neu.', 60000); });
listen();
start();
