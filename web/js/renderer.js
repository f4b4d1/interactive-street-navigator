// Draws the city: shadows, sky, terrain, houses, glowing ribbons, then bloom and tone mapping.

import * as S from './shaders.js';
import { Program, boxVisible, clamp, lerp, lookAt, multiply, normalize, orthographic, smooth } from './gl.js';
import { buildBeam, buildBuildings, buildCar, buildProps, buildRoads, buildTerrain } from './meshes.js';

// Light mood depending on the sun's elevation in degrees
const MOODS = [
  { at: -10, sun: [0.05, 0.075, 0.13], sky: [0.028, 0.045, 0.09], ground: [0.014, 0.018, 0.03], fog: [0.022, 0.036, 0.07], zenith: [0.004, 0.008, 0.022], night: 1, exposure: 1.25 },
  { at: -4, sun: [0, 0, 0], sky: [0.10, 0.13, 0.25], ground: [0.05, 0.05, 0.08], fog: [0.30, 0.19, 0.24], zenith: [0.02, 0.045, 0.14], night: 0.95, exposure: 1.1 },
  { at: 2, sun: [1.5, 0.62, 0.22], sky: [0.26, 0.28, 0.42], ground: [0.13, 0.11, 0.11], fog: [0.80, 0.46, 0.31], zenith: [0.09, 0.17, 0.38], night: 0.45, exposure: 0.95 },
  { at: 12, sun: [2.7, 1.75, 0.95], sky: [0.38, 0.46, 0.62], ground: [0.20, 0.19, 0.16], fog: [0.76, 0.66, 0.56], zenith: [0.14, 0.28, 0.56], night: 0, exposure: 0.60 },
  { at: 40, sun: [3.1, 2.75, 2.25], sky: [0.48, 0.60, 0.80], ground: [0.26, 0.25, 0.21], fog: [0.60, 0.73, 0.88], zenith: [0.12, 0.30, 0.68], night: 0, exposure: 0.46 },
];
const SHADOW_SIZE = 2048, BLOOM_LEVELS = 5, TREE_RANGE = 2400, LAMP_RANGE = 650;

export function lightAt(hour) {
  const day = (hour - 6) / 12 * Math.PI;                       // rises at 6:00, sets at 18:00
  const elevation = Math.sin(day) * 52, e = elevation * Math.PI / 180;
  const azimuth = Math.PI / 2 + (hour - 6) / 12 * Math.PI;     // east -> south -> west
  let i = 0;
  while (i < MOODS.length - 2 && elevation > MOODS[i + 1].at) i++;
  const a = MOODS[i], b = MOODS[i + 1], t = smooth((elevation - a.at) / (b.at - a.at));
  const mix = (key) => (Array.isArray(a[key]) ? a[key].map((v, k) => lerp(v, b[key][k], t)) : lerp(a[key], b[key], t));
  // Below the horizon the moon takes over
  const direction = elevation > -4
    ? normalize([Math.sin(azimuth) * Math.cos(e), Math.max(Math.sin(e), 0.02), -Math.cos(azimuth) * Math.cos(e)])
    : normalize([-0.45, 0.62, -0.5]);
  return { direction, sun: mix('sun'), sky: mix('sky'), ground: mix('ground'), fog: mix('fog'), zenith: mix('zenith'), night: mix('night'), exposure: mix('exposure') };
}

export class Renderer {
  constructor(canvas) {
    this.canvas = canvas;
    const gl = this.gl = canvas.getContext('webgl2', { antialias: false, alpha: false, powerPreference: 'high-performance' });
    if (!gl) throw new Error('Dieser Browser unterstützt kein WebGL2. Probiere eine aktuelle Version von Chrome, Edge oder Firefox.');
    this.hdr = !!gl.getExtension('EXT_color_buffer_float');
    const p = (name, vs, fs) => new Program(gl, name, vs, fs);
    this.programs = {
      terrain: p('Gelände', S.TERRAIN_VS, S.TERRAIN_FS), road: p('Straße', S.ROAD_VS, S.ROAD_FS),
      building: p('Gebäude', S.BUILDING_VS, S.BUILDING_FS), prop: p('Bäume', S.PROP_VS, S.PROP_FS),
      car: p('Auto', S.CAR_VS, S.CAR_FS), glow: p('Leuchtband', S.GLOW_VS, S.GLOW_FS),
      beam: p('Zielstrahl', S.BEAM_VS, S.BEAM_FS), sky: p('Himmel', S.SCREEN_VS, S.SKY_FS),
      buildingDepth: p('Gebäudeschatten', S.BUILDING_VS, S.DEPTH_FS), propDepth: p('Baumschatten', S.PROP_VS, S.DEPTH_FS),
      carDepth: p('Autoschatten', S.CAR_VS, S.DEPTH_FS),
      down: p('Verkleinern', S.SCREEN_VS, S.DOWN_FS), up: p('Vergrößern', S.SCREEN_VS, S.UP_FS),
      composite: p('Bild', S.SCREEN_VS, S.COMPOSITE_FS),
    };
    this.empty = gl.createVertexArray();
    this.quality = 0.8;                                 // initial value, adjusted by judge()
    this.samples = 0;
    this.timer = gl.getExtension('EXT_disjoint_timer_query_webgl2');
    this.createShadowMap();
    this.createNoise();
  }

  async load(city, pause) {
    const gl = this.gl;
    this.terrain = buildTerrain(gl, city);
    this.roads = buildRoads(gl, city);
    await pause('Straßen asphaltieren', 0.1);
    this.props = await buildProps(gl, city, (t) => pause('Bäume pflanzen', 0.1 + t * 0.35));
    this.buildings = await buildBuildings(gl, city, (t) => pause('Häuser bauen', 0.45 + t * 0.5));
    this.car = buildCar(gl);
    this.beam = buildBeam(gl);

    this.land = gl.createTexture();
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, this.land);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    if (city.land) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, city.land);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0, 0, 0, 255]));
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const sharp = gl.getExtension('EXT_texture_filter_anisotropic');
    if (sharp) gl.texParameterf(gl.TEXTURE_2D, sharp.TEXTURE_MAX_ANISOTROPY_EXT, 8);
    city.land?.close();
    city.land = null;
  }

  createNoise() {
    const gl = this.gl, values = new Uint8Array(256 * 256).map(() => Math.random() * 256);
    this.noise = gl.createTexture();
    gl.activeTexture(gl.TEXTURE4);                     // stays on unit 4 permanently
    gl.bindTexture(gl.TEXTURE_2D, this.noise);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, 256, 256, 0, gl.RED, gl.UNSIGNED_BYTE, values);
    for (const filter of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, filter, gl.LINEAR);
  }

  createShadowMap() {
    const gl = this.gl;
    this.shadowMap = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.shadowMap);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SHADOW_SIZE, SHADOW_SIZE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
    for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, side, gl.CLAMP_TO_EDGE);
    for (const filter of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, filter, gl.LINEAR);
    this.shadowTarget = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.shadowTarget);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.shadowMap, 0);
    gl.drawBuffers([gl.NONE]);
  }

  /** Adapts all intermediate images to the window size. */
  resize() {
    const gl = this.gl, ratio = Math.min(window.devicePixelRatio || 1, 1.5) * this.quality;
    const width = Math.max(2, Math.round(this.canvas.clientWidth * ratio)), height = Math.max(2, Math.round(this.canvas.clientHeight * ratio));
    if (this.width === width && this.height === height) return;
    this.width = this.canvas.width = width;
    this.height = this.canvas.height = height;
    for (const target of [this.multi, this.scene, ...(this.bloom || [])]) if (target) {
      gl.deleteFramebuffer(target.frame);
      if (target.texture) gl.deleteTexture(target.texture);
      for (const b of target.buffers || []) gl.deleteRenderbuffer(b);
    }
    const format = this.hdr ? gl.R11F_G11F_B10F : gl.RGBA8;       // HDR with only 4 bytes per pixel
    const samples = Math.min(this.quality < 0.8 ? 2 : 4, gl.getInternalformatParameter(gl.RENDERBUFFER, format, gl.SAMPLES)?.[0] || 0);
    const color = gl.createRenderbuffer(), depth = gl.createRenderbuffer();
    gl.bindRenderbuffer(gl.RENDERBUFFER, color);
    gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, format, width, height);
    gl.bindRenderbuffer(gl.RENDERBUFFER, depth);
    gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, gl.DEPTH_COMPONENT24, width, height);
    this.multi = { frame: gl.createFramebuffer(), buffers: [color, depth] };
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.multi.frame);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, color);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, depth);

    const target = (w, h) => {
      const texture = gl.createTexture(), frame = gl.createFramebuffer();
      gl.activeTexture(gl.TEXTURE2);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texStorage2D(gl.TEXTURE_2D, 1, format, w, h);
      for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, side, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
      return { texture, frame, width: w, height: h };
    };
    this.scene = target(width, height);
    this.bloom = [];
    for (let i = 1; i <= BLOOM_LEVELS; i++) this.bloom.push(target(Math.max(1, width >> i), Math.max(1, height >> i)));
  }

  /**
   * Measures the real computing time of the graphics card. If it is too high for long, the
   * resolution drops instead of the frame rate. The frame rate alone is no good as a measure:
   * some windows throttle it themselves.
   */
  measure(draw) {
    const gl = this.gl, timer = this.timer;
    if (!timer) return draw();
    if (this.query) {
      draw();
      if (gl.getQueryParameter(this.query, gl.QUERY_RESULT_AVAILABLE)) {
        const ms = gl.getQueryParameter(this.query, gl.QUERY_RESULT) / 1e6;
        if (!gl.getParameter(timer.GPU_DISJOINT_EXT)) this.judge(ms);
        gl.deleteQuery(this.query);
        this.query = null;
      }
      return;
    }
    this.query = gl.createQuery();
    gl.beginQuery(timer.TIME_ELAPSED_EXT, this.query);
    draw();
    gl.endQuery(timer.TIME_ELAPSED_EXT);
  }

  judge(ms) {
    this.gpuTime = this.gpuTime ? lerp(this.gpuTime, ms, 0.25) : ms;
    if (++this.samples < 10) return;
    // Computing time grows roughly with the number of pixels, i.e. with the square of the resolution
    const wanted = clamp(this.quality * Math.sqrt(17 / this.gpuTime), 0.55, 1);
    if (this.gpuTime > 23 && wanted < this.quality - 0.04) this.quality = Math.max(wanted, this.quality - 0.25);
    else if (this.gpuTime < 11 && this.quality < 1) this.quality = Math.min(wanted, this.quality + 0.08);
    else return;
    this.samples = 0;
    this.gpuTime = 0;
  }

  /**
   * views: [{ camera, area: [x, y, width, height] as fractions, layers, beams, detail, showCar }]
   */
  render(scene) { this.measure(() => this.draw(scene)); }

  draw({ views, light, time, car }) {
    const gl = this.gl;
    this.resize();
    const main = views[0].camera;
    const shadowStrength = views.length > 1 || light.night > 0.9 ? 0 : smooth((2600 - main.distance) / 1400);
    const shadowMatrix = this.shadowMatrix(main, light);
    if (shadowStrength > 0) this.drawShadows(main, shadowMatrix, car);

    gl.bindFramebuffer(gl.FRAMEBUFFER, this.multi.frame);
    gl.enable(gl.DEPTH_TEST);
    gl.clearColor(0.006, 0.007, 0.01, 1);
    gl.clear(gl.DEPTH_BUFFER_BIT | gl.COLOR_BUFFER_BIT);
    for (const view of views) {
      const [x, y, w, h] = view.area || [0, 0, 1, 1];
      gl.viewport(Math.round(x * this.width), Math.round(y * this.height), Math.round(w * this.width), Math.round(h * this.height));
      this.drawView(view, light, time, car, shadowMatrix, shadowStrength);
    }

    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, this.multi.frame);
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, this.scene.frame);
    gl.blitFramebuffer(0, 0, this.width, this.height, 0, 0, this.width, this.height, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    this.finish(light);
  }

  shadowMatrix(camera, light) {
    const half = clamp(camera.distance * 1.3, 170, 1500), focus = camera.focus;
    const view = lookAt([0, 0, 0], light.direction.map((v) => -v));
    // Snap to whole shadow pixels, otherwise the edges flicker with every movement
    const texel = 2 * half / SHADOW_SIZE;
    for (let r = 0; r < 3; r++) {
      const moved = -(view[r] * focus[0] + view[4 + r] * focus[1] + view[8 + r] * focus[2]);
      view[12 + r] = Math.round(moved / texel) * texel;
    }
    return multiply(orthographic(half, -1800, 1800), view);
  }

  drawShadows(camera, matrix, car) {
    const gl = this.gl, { buildingDepth, propDepth, carDepth } = this.programs;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.shadowTarget);
    gl.viewport(0, 0, SHADOW_SIZE, SHADOW_SIZE);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.POLYGON_OFFSET_FILL);
    gl.polygonOffset(1.5, 2);
    const shadowCamera = { ...camera, viewProj: matrix, planes: camera.planesOf(matrix) };
    this.drawBuildings(buildingDepth.use().set({ uViewProj: matrix }), shadowCamera);
    this.drawProps(propDepth.use().set({ uViewProj: matrix, uEye: camera.eye, uTime: 0 }), shadowCamera, false);
    carDepth.use().set({ uViewProj: matrix, uModel: car.matrix });
    gl.bindVertexArray(this.car.vao);
    gl.drawArrays(gl.TRIANGLES, 0, this.car.count);
    gl.disable(gl.POLYGON_OFFSET_FILL);
  }

  drawView({ camera, layers = [], beams = [], detail = true, showCar = true }, light, time, car, shadowMatrix, shadowStrength) {
    const gl = this.gl, P = this.programs;
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.shadowMap);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.land);
    const common = {
      uViewProj: camera.viewProj, uEye: camera.eye, uSunDir: light.direction, uSunColor: light.sun, uSkyColor: light.sky,
      uGroundColor: light.ground, uFogColor: light.fog, uNight: light.night, uTime: time,
      // Seen from above the air gets clearer, otherwise the city disappears in the haze
      uFog: 1 / lerp(5200, 42000, smooth((camera.distance - 200) / 7000)),
      uNoise: 4, uShadow: 0, uShadowMatrix: shadowMatrix, uShadowOn: shadowStrength * (light.sun[0] > 0.02 ? 1 : 0),
      uLamp: showCar ? [...car.lamp, light.night * 2.4] : [0, 0, 0, 0], uLampDir: car.forward,
    };

    // Front to back: whatever houses cover does not have to be computed afterwards
    if (detail) this.drawBuildings(P.building.use().set(common), camera);
    P.road.use().set(common);
    gl.bindVertexArray(this.roads.vao);
    this.drawChunks(this.roads.chunks, camera);
    gl.drawElements(gl.TRIANGLES, this.roads.caps.count, gl.UNSIGNED_INT, this.roads.caps.start * 4);
    P.terrain.use().set({ ...common, uMapRect: this.terrain.rect, uLand: 1 });
    gl.bindVertexArray(this.terrain.vao);
    this.drawChunks(this.terrain.chunks, camera);
    if (detail) this.drawProps(P.prop.use().set(common), camera, true);
    if (showCar) {
      P.car.use().set({ ...common, uModel: car.matrix, uBrake: car.brake });
      gl.bindVertexArray(this.car.vao);
      gl.drawArrays(gl.TRIANGLES, 0, this.car.count);
    }

    P.sky.use().set({ ...common, uInverse: camera.inverse, uZenith: light.zenith });
    gl.bindVertexArray(this.empty);
    gl.depthFunc(gl.LEQUAL);
    gl.drawArrays(gl.TRIANGLES, 0, 3);

    gl.enable(gl.BLEND);
    gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE);
    gl.depthMask(false);
    for (const layer of layers) {
      const mesh = layer.mesh;
      if (!mesh || !mesh.count) continue;
      P.glow.use().set({
        ...common, uMode: layer.mode, uColor: layer.color || [1, 1, 1], uFrom: layer.from || 0, uLimit: layer.limit, uSpan: layer.span || 1,
        uWidth: layer.width || 3, uMinPixel: layer.minPixel ?? 0.0016, uLift: layer.lift || 0, uAlpha: layer.alpha ?? 1,
      });
      gl.bindVertexArray(mesh.vao);
      gl.depthFunc(gl.LEQUAL);
      const draw = () => (mesh.chunks ? this.drawChunks(mesh.chunks, camera) : gl.drawElements(gl.TRIANGLES, mesh.count, gl.UNSIGNED_INT, 0));
      draw();
      if (layer.ghost) {                               // faintly through houses
        P.glow.set({ uAlpha: layer.ghost, uFrom: layer.from ? layer.from + 30 : 0 });   // not through the car
        gl.depthFunc(gl.GREATER);
        draw();
      }
    }
    gl.depthFunc(gl.LEQUAL);
    for (const beam of beams) {
      const d = Math.hypot(...camera.eye.map((v, i) => v - beam.at[i]));
      P.beam.use().set({ ...common, uAt: beam.at, uColor: beam.color, uSize: [Math.max(2.2, d * 0.0045), Math.max(60, d * 0.12)] });
      gl.bindVertexArray(this.beam.vao);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, this.beam.count);
    }
    gl.depthMask(true);
    gl.disable(gl.BLEND);
  }

  drawChunks(chunks, camera) {
    const gl = this.gl;
    for (const chunk of chunks) {
      if (boxVisible(camera.planes, chunk.lo, chunk.hi)) gl.drawElements(gl.TRIANGLES, chunk.count, gl.UNSIGNED_INT, chunk.start * 4);
    }
  }

  drawBuildings(program, camera) {
    const gl = this.gl;
    // At street level, distant districts disappear behind houses and haze anyway
    const range = camera.distance < 150 ? 4200 : Infinity;
    const visible = this.buildings.chunks.filter((chunk) => boxVisible(camera.planes, chunk.lo, chunk.hi))
      .map((chunk) => ({ chunk, distance: distanceToBox(camera.eye, chunk) })).filter((item) => item.distance < range)
      .sort((a, b) => a.distance - b.distance);
    for (const { chunk, distance } of visible) {
      const count = distance < 1500 ? chunk.count : chunk.bigCount;
      gl.bindVertexArray(chunk.vao);
      gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, 0);
    }
  }

  drawProps(program, camera, withLamps) {
    const gl = this.gl;
    for (const chunk of this.props) {
      const distance = distanceToBox(camera.eye, chunk);
      if (distance > TREE_RANGE || !boxVisible(camera.planes, chunk.lo, chunk.hi)) continue;
      for (const draw of chunk.draws) {
        const lamp = draw.kind === 'lamp';
        if (lamp && (!withLamps || distance > LAMP_RANGE)) continue;
        program.set({ uRange: lamp ? LAMP_RANGE : TREE_RANGE });
        gl.bindVertexArray(draw.vao);
        gl.drawArraysInstanced(gl.TRIANGLES, 0, draw.count, draw.instances);
      }
    }
  }

  finish(light) {
    const gl = this.gl, { down, up, composite } = this.programs;
    gl.disable(gl.DEPTH_TEST);
    gl.bindVertexArray(this.empty);
    gl.activeTexture(gl.TEXTURE2);
    let source = this.scene;
    down.use();
    this.bloom.forEach((target, i) => {
      gl.bindFramebuffer(gl.FRAMEBUFFER, target.frame);
      gl.viewport(0, 0, target.width, target.height);
      gl.bindTexture(gl.TEXTURE_2D, source.texture);
      down.set({ uImage: 2, uTexel: [1 / source.width, 1 / source.height], uThreshold: i ? 0 : (0.85 + 0.9 * (1 - light.night)) / light.exposure });
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      source = target;
    });
    up.use();
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    for (let i = this.bloom.length - 1; i > 0; i--) {
      const from = this.bloom[i], to = this.bloom[i - 1];
      gl.bindFramebuffer(gl.FRAMEBUFFER, to.frame);
      gl.viewport(0, 0, to.width, to.height);
      gl.bindTexture(gl.TEXTURE_2D, from.texture);
      up.set({ uImage: 2, uTexel: [1 / from.width, 1 / from.height] });
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    gl.disable(gl.BLEND);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, this.width, this.height);
    gl.bindTexture(gl.TEXTURE_2D, this.scene.texture);
    gl.activeTexture(gl.TEXTURE3);
    gl.bindTexture(gl.TEXTURE_2D, this.bloom[0].texture);
    composite.use().set({ uImage: 2, uBloom: 3, uExposure: light.exposure });
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}

function distanceToBox(p, { lo, hi }) {
  let sum = 0;
  for (let i = 0; i < 3; i++) sum += Math.max(lo[i] - p[i], 0, p[i] - hi[i]) ** 2;
  return Math.sqrt(sum);
}
