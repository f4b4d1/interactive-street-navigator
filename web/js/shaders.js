// Alle Shader. Gerechnet wird in linearem HDR-Licht, erst COMPOSITE macht daraus Bildschirmfarben.
// Achsen: x = Osten, y = Höhe, z = Süden (alles in Metern).

const LIGHT = `
uniform vec3 uEye, uSunDir, uSunColor, uSkyColor, uGroundColor, uFogColor;
uniform float uFog, uNight, uShadowOn;
uniform vec4 uLamp;      // Position der Scheinwerfer, w = Helligkeit
uniform vec3 uLampDir;
uniform mat4 uShadowMatrix;
uniform sampler2DShadow uShadow;
uniform sampler2D uNoise;

float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {                     // weiches Rauschen aus einer Textur, das ist viel billiger als Rechnen
  vec2 i = floor(p), f = fract(p);
  return textureLod(uNoise, (i + f * f * (3. - 2. * f) + .5) / 256., 0.).r;
}
float sunlight(vec3 p, vec3 n) {
  float lit = max(dot(n, uSunDir), 0.);
  if (uShadowOn < .01 || lit <= 0.) return lit;
  vec3 s = (uShadowMatrix * vec4(p + n * .35, 1.)).xyz * .5 + .5;
  vec2 edge = abs(s.xy - .5);
  float fade = smoothstep(.5, .42, max(edge.x, edge.y)) * uShadowOn;
  if (fade <= 0. || s.z > 1.) return lit;
  float open = 0.;
  for (int i = 0; i < 4; i++) {
    vec2 o = (vec2(i & 1, i >> 1) - .5) * (1.4 / 2048.);
    open += texture(uShadow, vec3(s.xy + o, s.z - .0006));
  }
  return lit * mix(1., open * .25, fade);
}
vec3 headlights(vec3 p, vec3 n) {
  if (uLamp.w <= 0.) return vec3(0);
  vec3 d = p - uLamp.xyz; float r = length(d); d /= r;
  float cone = smoothstep(.80, .97, dot(d, uLampDir));
  return vec3(1., .93, .78) * cone * uLamp.w * (.25 + .75 * max(dot(n, -d), 0.)) * 60. / (30. + r * r * .35);
}
vec3 lightUp(vec3 albedo, vec3 p, vec3 n) {
  vec3 ambient = mix(uGroundColor, uSkyColor, n.y * .5 + .5);
  return albedo * (uSunColor * sunlight(p, n) + ambient + headlights(p, n));
}
vec3 withFog(vec3 color, vec3 p) {
  float d = distance(p, uEye);
  float haze = 1. - exp(-pow(d * uFog, 1.4));
  vec3 view = (p - uEye) / d;
  vec3 tint = uFogColor + uSunColor * .10 * pow(max(dot(view, uSunDir), 0.), 6.);
  return mix(color, tint, haze);
}`;

export const TERRAIN_VS = `
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNormal;
uniform mat4 uViewProj; uniform vec4 uMapRect;
out vec3 vPos, vNormal; out vec2 vUv;
void main() {
  vPos = aPos; vNormal = aNormal;
  vUv = (aPos.xz - uMapRect.xy) / uMapRect.zw;
  gl_Position = uViewProj * vec4(aPos, 1.);
}`;
export const TERRAIN_FS = `${LIGHT}
in vec3 vPos, vNormal; in vec2 vUv; uniform sampler2D uLand; out vec4 outColor;
void main() {
  float d = distance(vPos, uEye);
  vec3 land = smoothstep(.3, .7, texture(uLand, vUv).rgb);
  float broad = noise(vPos.xz * .012) * .6 + noise(vPos.xz * .05) * .4;
  float fine = mix(noise(vPos.xz * 1.3), .5, smoothstep(40., 260., d));
  vec3 yard = mix(vec3(.19, .21, .13), vec3(.27, .27, .20), broad);
  vec3 meadow = mix(vec3(.17, .27, .07), vec3(.33, .36, .12), broad);
  vec3 forest = mix(vec3(.035, .085, .035), vec3(.07, .13, .045), noise(vPos.xz * .09));
  vec3 color = mix(yard, meadow, land.g);
  color = mix(color, forest, land.r);
  color *= .82 + .36 * fine;
  vec3 n = normalize(vNormal);
  vec3 lit = lightUp(color, vPos, n);
  // Nachts streut Stadtlicht auf den Boden zwischen den Häusern
  lit += uNight * vec3(.020, .014, .009) * (1. - max(land.r, max(land.g, land.b)));
  if (land.b > .01) {
    vec3 view = normalize(vPos - uEye);
    vec2 wave = vec2(noise(vPos.xz * .5), noise(vPos.zx * .5 + 7.)) - .5;
    vec3 wn = normalize(vec3(wave.x * .12, 1., wave.y * .12));
    float fresnel = .06 + .94 * pow(1. - max(dot(wn, -view), 0.), 5.);
    vec3 glint = uSunColor * pow(max(dot(reflect(view, wn), uSunDir), 0.), 180.) * 2. * (1. - .8 * uNight);
    lit = mix(lit, mix(vec3(.012, .04, .05) * (uSkyColor + .02), uFogColor, fresnel) + glint, land.b);
  }
  outColor = vec4(withFog(lit, vPos), 1.);
}`;

export const ROAD_VS = `
layout(location=0) in vec3 aCenter; layout(location=1) in vec3 aSide;
layout(location=2) in vec4 aData;   // quer (-1..1), Meter ab Anfang, Gesamtlänge, Rang 0..4 (negativ = Kreuzung)
layout(location=3) in float aHalf;  // halbe Straßenbreite
uniform mat4 uViewProj; uniform vec3 uEye;
out vec3 vPos; out vec4 vData; out float vHalf;
void main() {
  float d = distance(aCenter, uEye);
  float rank = abs(aData.w);
  // Aus der Ferne nie dünner als etwa ein Pixel
  vPos = aCenter + aSide * max(aHalf, d * (.00035 + .00022 * rank));
  vData = aData; vHalf = aHalf;
  vec3 lifted = mix(vPos, uEye, min(.004, .6 / d) + .002);
  lifted.y += .012 * rank;
  gl_Position = uViewProj * vec4(lifted, 1.);
}`;
export const ROAD_FS = `${LIGHT}
in vec3 vPos; in vec4 vData; in float vHalf; out vec4 outColor;
void main() {
  float d = distance(vPos, uEye), across = vData.x * vHalf, along = vData.y, rank = vData.w;
  float detail = smoothstep(260., 90., d);
  vec3 color = vec3(.085, .088, .095) * (.86 + .28 * mix(.5, noise(vPos.xz * 2.2), detail));
  color = mix(color, vec3(.16, .165, .17), smoothstep(400., 5000., d) * (1. - uNight));
  float lampGlow = 0.;
  if (rank >= 0.) {
    float toEnd = min(along, vData.z - along);
    float aa = max(fwidth(across), .02);
    float paint = 0.;
    // Bordstein und gestrichelte Mittellinie
    float curb = smoothstep(vHalf - .42 - aa, vHalf - .42, abs(across));
    color = mix(color, vec3(.34, .335, .32), curb * detail * step(2., toEnd));
    if (rank >= 1. && toEnd > 9.) {
      float dash = step(fract(along / 9.), .45);
      paint = (1. - smoothstep(.07, .07 + aa, abs(across))) * dash;
    }
    color = mix(color, vec3(.75), paint * detail * .85);
    // Laternen alle 34 m, abwechselnd links und rechts
    float cell = along / 34., id = floor(cell);
    float x = (fract(cell) - .5) * 34., y = across - (mod(id, 2.) * 2. - 1.) * vHalf;
    float pool = exp(-(x * x + y * y) / 60.);
    lampGlow = mix(pool, .30, smoothstep(250., 900., d));
  } else lampGlow = .30;
  vec3 lit = lightUp(color, vPos, vec3(0, 1, 0));
  float far = smoothstep(500., 6000., d);
  vec3 lamp = mix(vec3(1., .60, .24), vec3(1., .74, .42), hash(vec2(vData.z, 3.)));
  lit += uNight * lamp * lampGlow * mix(.20, .8 + .4 * max(rank, 0.), far);
  outColor = vec4(withFog(lit, vPos), 1.);
}`;

export const BUILDING_VS = `
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNormal;
layout(location=2) in vec2 aCell; layout(location=3) in vec4 aColor;
uniform mat4 uViewProj;
out vec3 vPos, vColor; flat out vec3 vNormal; out vec2 vCell; flat out float vSeed;
void main() {
  vPos = aPos; vNormal = aNormal; vCell = aCell / 256.; vColor = aColor.rgb * aColor.rgb; vSeed = aColor.a;
  gl_Position = uViewProj * vec4(aPos, 1.);
}`;
export const BUILDING_FS = `${LIGHT}
in vec3 vPos, vColor; flat in vec3 vNormal; in vec2 vCell; flat in float vSeed; out vec4 outColor;
void main() {
  vec3 n = normalize(vNormal), color = vColor, glow = vec3(0);
  float d = distance(vPos, uEye);
  bool wall = vCell.y > 0.;             // Dächer haben keine Fensterzellen
  float height = vCell.y - 1.;
  if (wall) {
    color *= mix(.72, 1., smoothstep(-.1, .5, height));
    if (vCell.x > 0.) {
      vec2 cell = vec2(vCell.x - 1., height), id = floor(cell), f = fract(cell);
      vec2 aa = fwidth(cell) + .001;
      vec2 inside = smoothstep(vec2(.24, .28) - aa, vec2(.24, .28) + aa, f)
                  * (1. - smoothstep(vec2(.76, .80) - aa, vec2(.76, .80) + aa, f));
      vec2 around = smoothstep(vec2(.19, .23) - aa, vec2(.19, .23) + aa, f)
                  * (1. - smoothstep(vec2(.81, .85) - aa, vec2(.81, .85) + aa, f));
      float blur = smoothstep(.35, .9, max(aa.x, aa.y));
      float pane = mix(inside.x * inside.y, .27, blur), frame = mix(around.x * around.y, .3, blur);
      if (height < 0.) { pane = 0.; frame = 0.; }
      color = mix(color, vec3(.72), max(frame - pane, 0.) * .8);
      vec3 view = normalize(vPos - uEye);
      float shine = .12 + .5 * pow(1. - abs(dot(view, n)), 3.);
      color = mix(color, vec3(.035, .045, .06), pane);
      glow += pane * shine * uFogColor * (1. - uNight * .7);
      float lucky = hash(id + vSeed * 91.7);
      float lamp = mix(step(lucky, .34), .34, blur);
      vec3 warm = mix(vec3(1., .58, .22), vec3(1., .82, .56), hash(id.yx + vSeed * 13.));
      glow += uNight * pane * lamp * warm * (.7 + 1.1 * hash(id * 3.1 + vSeed));
    }
    // Widerschein der Straßenlaternen am Erdgeschoss
    glow += uNight * color * vec3(1., .62, .3) * .55 * exp(-max(height, 0.) * 1.1);
  } else {
    color *= .85 + .3 * mix(noise(vPos.xz * 3.), .5, smoothstep(60., 200., d));
  }
  outColor = vec4(withFog(lightUp(color, vPos, n) + glow, vPos), 1.);
}`;

// Bäume und Laternen: ein Modell, viele Kopien
export const PROP_VS = `
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNormal; layout(location=2) in vec4 aColor;
layout(location=3) in vec4 aPlace;  // x, Höhe, z, Größe
layout(location=4) in float aTurn;
uniform mat4 uViewProj; uniform vec3 uEye; uniform float uRange, uTime;
out vec3 vPos, vNormal; out vec4 vColor;
void main() {
  float d = distance(aPlace.xyz, uEye);
  float size = aPlace.w * smoothstep(uRange, uRange * .8, d);
  float c = cos(aTurn), s = sin(aTurn);
  mat2 turn = mat2(c, s, -s, c);
  vec3 p = aPos * size; p.xz = turn * p.xz;
  p.xz += vec2(sin(uTime * 1.3 + aPlace.x), cos(uTime + aPlace.z)) * p.y * .008 * (1. - aColor.a);
  vPos = aPlace.xyz + p;
  vNormal = aNormal; vNormal.xz = turn * vNormal.xz;
  float tint = fract(aTurn * 7.31);
  vColor = vec4(aColor.rgb * mix(vec3(.75, .85, .8), vec3(1.25, 1.1, .9), tint), aColor.a);
  gl_Position = uViewProj * vec4(vPos, 1.);
}`;
export const PROP_FS = `${LIGHT}
in vec3 vPos, vNormal; in vec4 vColor; out vec4 outColor;
void main() {
  vec3 color = lightUp(vColor.rgb, vPos, normalize(vNormal));
  if (vColor.a > .9) color += uNight * vec3(1., .72, .4) * 5.;
  outColor = vec4(withFog(color, vPos), 1.);
}`;

export const CAR_VS = `
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNormal; layout(location=2) in vec4 aColor;
uniform mat4 uViewProj, uModel;
out vec3 vPos, vNormal; out vec4 vColor;
void main() {
  vPos = (uModel * vec4(aPos, 1.)).xyz; vNormal = mat3(uModel) * aNormal; vColor = aColor;
  gl_Position = uViewProj * vec4(vPos, 1.);
}`;
export const CAR_FS = `${LIGHT}
in vec3 vPos, vNormal; in vec4 vColor; uniform float uBrake; out vec4 outColor;
void main() {
  vec3 n = normalize(vNormal), view = normalize(vPos - uEye), r = reflect(view, n);
  vec3 color = lightUp(vColor.rgb, vPos, n);
  float fresnel = .04 + .5 * pow(1. - max(dot(n, -view), 0.), 4.);
  if (vColor.a < .3) {                    // Lack und Glas spiegeln den Himmel
    color += mix(uGroundColor, uFogColor, smoothstep(-.1, .4, r.y)) * fresnel;
    color += uSunColor * pow(max(dot(r, uSunDir), 0.), 90.) * 1.5 * uShadowOn;
    color += uNight * vec3(1., .6, .3) * .05 * max(n.y, 0.);
  }
  if (vColor.a > .8) color += vec3(1., .95, .85) * (.6 + 5. * uNight);
  else if (vColor.a > .5) color += vec3(1., .04, .02) * (.15 + 1.2 * uNight + 5. * uBrake);
  outColor = vec4(withFog(color, vPos), 1.);
}`;

export const DEPTH_FS = `out vec4 outColor; void main() { outColor = vec4(1); }`;

// Leuchtende Bänder auf den Straßen: Suchwelle, Reichweite, Route und Abbiegepfeile
export const GLOW_VS = `
layout(location=0) in vec3 aCenter; layout(location=1) in vec3 aSide; layout(location=2) in vec2 aData;
layout(location=3) in float aValue;
uniform mat4 uViewProj; uniform vec3 uEye; uniform float uWidth, uMinPixel, uLift;
out float vAcross, vAlong, vValue; out vec3 vPos;
void main() {
  float d = distance(aCenter, uEye);
  vPos = aCenter + aSide * max(uWidth, d * uMinPixel);
  vAcross = aData.x; vAlong = aData.y; vValue = aValue;
  vec3 lifted = mix(vPos, uEye, min(.01, 1.2 / d) + .004); lifted.y += uLift;
  gl_Position = uViewProj * vec4(lifted, 1.);
}`;
export const GLOW_FS = `
in float vAcross, vAlong, vValue; in vec3 vPos;
uniform int uMode; uniform float uFrom, uLimit, uSpan, uTime, uAlpha; uniform vec3 uColor; uniform vec3 uEye;
out vec4 outColor;
vec3 band(float t) {                       // nah = hellgrün, fern = violett
  vec3 a = vec3(.35, 1., .45), b = vec3(1., .85, .15), c = vec3(1., .28, .12), e = vec3(.62, .15, .9);
  return t < .33 ? mix(a, b, t * 3.) : t < .66 ? mix(b, c, (t - .33) * 3.) : mix(c, e, (t - .66) * 3.);
}
void main() {
  float core = 1. - smoothstep(.25, 1., abs(vAcross));
  vec3 color; float alpha;
  if (uMode == 0) {                        // Suchwelle
    if (vValue < 0. || vValue > uLimit) discard;
    float age = (uLimit - vValue) / uSpan;
    float front = exp(-age * 26.);
    color = mix(uColor, vec3(1), front * .75) * (.55 + 3.2 * front);
    alpha = core * (.38 + .62 * front);
  } else if (uMode == 1) {                 // Reichweite
    if (vValue < 0. || vValue > uLimit) discard;
    float edge = smoothstep(uLimit * .04 + 4., 0., uLimit - vValue);
    color = band(vValue / uSpan) * (.9 + 2. * edge);
    alpha = core * .85;
  } else {                                 // Route mit wandernden Pfeilen
    if (vAlong > uLimit || vAlong < uFrom) discard;
    float d = distance(vPos, uEye);
    float chevron = fract((vAlong + abs(vAcross) * 2.6) / 9. - uTime * .9);
    float pattern = mix(smoothstep(.62, .68, chevron) * smoothstep(1., .94, chevron), .3, smoothstep(120., 420., d));
    color = uColor * (.8 + 1.1 * pattern);
    alpha = (1. - smoothstep(.82, 1., abs(vAcross))) * (.55 + .4 * pattern);
  }
  outColor = vec4(color, alpha * uAlpha);
}`;

export const BEAM_VS = `
layout(location=0) in vec3 aPos; uniform mat4 uViewProj; uniform vec3 uAt; uniform vec2 uSize; out float vUp;
void main() { vUp = aPos.y; gl_Position = uViewProj * vec4(uAt + aPos * vec3(uSize.x, uSize.y, uSize.x), 1.); }`;
export const BEAM_FS = `
in float vUp; uniform vec3 uColor; uniform float uTime; out vec4 outColor;
void main() {
  float a = pow(1. - vUp, 1.8) * (.42 + .1 * sin(uTime * 3. - vUp * 24.));
  outColor = vec4(uColor * 1.6, a);
}`;

export const SCREEN_VS = `
out vec2 vUv;
void main() { vUv = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.; gl_Position = vec4(vUv * 2. - 1., .99999, 1.); }`;
export const SKY_FS = `
in vec2 vUv; uniform mat4 uInverse; uniform vec3 uEye, uSunDir, uSunColor, uZenith, uFogColor;
uniform float uNight, uTime; uniform sampler2D uNoise; out vec4 outColor;
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {                     // weiches Rauschen aus einer Textur, das ist viel billiger als Rechnen
  vec2 i = floor(p), f = fract(p);
  return textureLod(uNoise, (i + f * f * (3. - 2. * f) + .5) / 256., 0.).r;
}
void main() {
  vec4 far = uInverse * vec4(vUv * 2. - 1., 1., 1.);
  vec3 ray = normalize(far.xyz / far.w - uEye);
  float up = max(ray.y, 0.), toSun = max(dot(ray, uSunDir), 0.);
  vec3 color = mix(uFogColor, uZenith, 1. - exp(-up * 4.5));
  color += uSunColor * (.10 * pow(toSun, 6.) + .3 * pow(toSun, 60.) + 6. * smoothstep(.9996, .9999, toSun)) * smoothstep(-.12, .02, ray.y);
  if (ray.y > .015) {
    vec2 p = ray.xz / (ray.y + .12);
    vec2 q = p * 1.6 + uTime * .004;
    float cloud = noise(q) * .5 + noise(q * 2.3 + 4.) * .3 + noise(q * 5.1) * .2;
    cloud = smoothstep(.5, .82, cloud) * smoothstep(.015, .2, ray.y);
    vec3 bright = uFogColor * 1.25 + uSunColor * (.10 + .3 * pow(toSun, 8.));
    color = mix(color, bright, cloud * .55 * (1. - uNight * .7));
    vec2 g = p * 90., id = floor(g);
    float star = step(.985, hash(id)) * smoothstep(.45, .0, length(fract(g) - .5));
    color += uNight * star * (1. - cloud) * vec3(.8, .88, 1.) * .8 * smoothstep(.05, .35, ray.y);
  }
  outColor = vec4(color, 1.);
}`;

export const DOWN_FS = `
in vec2 vUv; uniform sampler2D uImage; uniform vec2 uTexel; uniform float uThreshold; out vec4 outColor;
void main() {
  vec3 sum = texture(uImage, vUv).rgb * .5;
  for (int i = 0; i < 4; i++) sum += texture(uImage, vUv + (vec2(i & 1, i >> 1) * 2. - 1.) * uTexel).rgb * .125;
  if (uThreshold > 0.) {
    float peak = max(sum.r, max(sum.g, sum.b));
    sum = min(sum, vec3(12.)) * smoothstep(uThreshold, uThreshold * 2.2, peak);
  }
  outColor = vec4(sum, 1.);
}`;
export const UP_FS = `
in vec2 vUv; uniform sampler2D uImage; uniform vec2 uTexel; out vec4 outColor;
void main() {
  vec3 sum = vec3(0);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++)
    sum += texture(uImage, vUv + vec2(x, y) * uTexel).rgb * float((2 - abs(x)) * (2 - abs(y)));
  outColor = vec4(sum / 16., 1.);
}`;
export const COMPOSITE_FS = `
in vec2 vUv; uniform sampler2D uImage, uBloom; uniform float uExposure; out vec4 outColor;
void main() {
  vec3 c = (texture(uImage, vUv).rgb + texture(uBloom, vUv).rgb * .55) * uExposure;
  c = clamp((c * (2.51 * c + .03)) / (c * (2.43 * c + .59) + .14), 0., 1.);
  vec2 q = vUv - .5; c *= 1. - dot(q, q) * .35;
  c = pow(c, vec3(1. / 2.2));
  float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
  outColor = vec4(c + (grain - .5) / 255., 1.);
}`;
