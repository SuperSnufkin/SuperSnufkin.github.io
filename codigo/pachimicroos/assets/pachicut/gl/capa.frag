#version 300 es
precision highp float;
precision highp sampler3D;
in vec2 v;
out vec4 o;
uniform sampler2D uTex;
uniform float uOp;
uniform int uCol, uHdr;
uniform float uExp, uCon, uHl, uSh, uWh, uBl, uTemp, uTint, uSat, uVib, uFade, uLutAmt;
uniform vec4 uBn;
uniform int uLog, uHayLut, uHayCur;
uniform vec4 uLift, uGam, uGain;
uniform sampler3D uLut;
uniform float uLutN;
uniform sampler2D uCur;
const vec3 L = vec3(0.2126, 0.7152, 0.0722);

vec3 oetf(vec3 x) { x = max(x, 0.0); return mix(4.5 * x, 1.099 * pow(max(x, 1e-6), vec3(0.45)) - 0.099, step(0.018, x)); }
vec3 deLog(vec3 c) {
  vec3 x;
  if (uLog == 1) x = mix((c - 0.0929) / 5.6, pow(vec3(10.0), (c - 0.598206) / 0.241514) - 0.00873, step(0.181, c));
  else if (uLog == 2) x = mix((c * 1023.0 - 95.0) * 0.01125 / 76.2102946929, pow(vec3(10.0), (c * 1023.0 - 420.0) / 261.5) * 0.19 - 0.01, step(0.1673609, c));
  else x = pow(max((c - 0.10) / 0.80, 0.0), vec3(2.6)) * 1.6;
  x = max(x, 0.0);
  float y = dot(x, L);
  x = max(mix(vec3(y), x, 1.35), 0.0);
  // Hombro suave para no quemar las luces.
  x = x * (1.0 + x / 9.0) / (1.0 + x * 0.55) * 1.18;
  return clamp(oetf(x), 0.0, 1.0);
}
// HLG y PQ a la pantalla normal, con los colores BT.2020 llevados a BT.709.
vec3 deHdr(vec3 c) {
  vec3 x;
  if (uHdr == 1) { x = mix(c * c / 3.0, (exp((c - 0.55991073) / 0.17883277) + 0.28466892) / 12.0, step(0.5, c)); x *= pow(max(dot(x, vec3(0.2627, 0.678, 0.0593)), 1e-5), 0.2) * 4.9; }
  else { vec3 p = pow(max(c, 0.0), vec3(1.0 / 78.84375)); x = pow(max(p - 0.8359375, 0.0) / (18.8515625 - 18.6875 * p), vec3(1.0 / 0.1593017578125)) * 49.0; }
  x = max(mat3(1.6605, -0.1246, -0.0182, -0.5876, 1.1329, -0.1006, -0.0728, -0.0083, 1.1187) * x, 0.0);
  float l = max(dot(x, L), 1e-5), k = l < 0.6 ? l : 0.6 + 0.4 * tanh((l - 0.6) / 0.9);
  x *= k / l;
  return clamp(pow(x, vec3(1.0 / 2.2)), 0.0, 1.0);
}
vec3 color(vec3 c) {
  if (uLog > 0) c = deLog(c);
  if (uHayLut == 1) { vec3 k = clamp(c, 0.0, 1.0) * (uLutN - 1.0) / uLutN + 0.5 / uLutN; c = mix(c, texture(uLut, k).rgb, uLutAmt); }
  vec3 l = pow(max(c, 0.0), vec3(2.2));
  vec3 g = vec3(1.0 + 0.35 * uTemp + 0.12 * uTint, 1.0 - 0.18 * uTint, 1.0 - 0.38 * uTemp + 0.12 * uTint);
  g /= dot(g, L);
  l *= g * exp2(uExp);
  // Compresión de lo que pasa de blanco.
  l = mix(l, 0.8 + 0.2 * tanh((l - 0.8) / 0.2), step(0.8, l) * step(0.0001, abs(uExp) + abs(uTemp) + abs(uTint)));
  c = pow(max(l, 0.0), vec3(1.0 / 2.2));
  float y = dot(c, L);
  float ms = (1.0 - smoothstep(0.0, 0.55, y)), mh = smoothstep(0.45, 1.0, y);
  float d = uSh * 0.30 * ms * (y * 2.2 + 0.12) + uHl * 0.28 * mh + uWh * 0.18 * smoothstep(0.6, 1.0, y) + uBl * 0.16 * (1.0 - smoothstep(0.0, 0.3, y));
  c *= (y + d) / max(y, 0.004) * step(0.004, y) + (1.0 - step(0.004, y));
  c = max(c, 0.0);
  // Contraste alrededor del gris medio.
  if (uCon >= 0.0) { vec3 s = c * c * (3.0 - 2.0 * c); c = mix(c, mix(c, s, 1.0) * 1.0, clamp(uCon, 0.0, 1.0) * 0.95); }
  else c = mix(c, vec3(0.435), -uCon * 0.6);
  // Ruedas: sombras, medios y luces.
  vec3 li = uLift.rgb + uLift.a, ga = uGain.rgb + uGain.a, gm = uGam.rgb + uGam.a;
  c = c * (1.0 + ga * 0.5) + li * 0.25 * (1.0 - clamp(c, 0.0, 1.0));
  c = pow(max(c, 0.0), 1.0 / max(1.0 + gm * 0.7, 0.2));
  if (uHayCur == 1) {
    c = clamp(c, 0.0, 1.0) * 255.0 / 256.0 + 0.5 / 256.0;
    c = vec3(texture(uCur, vec2(c.r, 0.5)).r, texture(uCur, vec2(c.g, 0.5)).g, texture(uCur, vec2(c.b, 0.5)).b);
  }
  y = dot(c, L);
  float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
  float sv = 1.0 + uSat + uVib * (1.0 - clamp((mx - mn) * 1.6, 0.0, 1.0));
  c = mix(vec3(y), c, max(sv, 0.0));
  if (uBn.a > 0.0) c = mix(c, vec3(dot(c, uBn.rgb)), uBn.a);
  c = mix(c, c * 0.86 + 0.09, uFade);
  return clamp(c, 0.0, 1.0);
}
void main() {
  vec4 p = texture(uTex, v);
  if (uHdr > 0) p.rgb = deHdr(p.rgb);
  if (uCol == 1 && p.a > 0.0) p.rgb = color(p.rgb / p.a) * p.a;
  o = p * uOp;
}
