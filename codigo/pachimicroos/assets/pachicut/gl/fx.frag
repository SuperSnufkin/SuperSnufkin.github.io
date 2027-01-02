#version 300 es
precision highp float;
in vec2 v;
out vec4 o;
uniform sampler2D uTex, uBor;
uniform int uTipo;
uniform float uA, uTime, uAsp, uAlto;
float h(vec2 p) { uvec2 q = floatBitsToUint(p) * uvec2(1597334673u, 3812015801u); uint n = (q.x ^ q.y) * 1597334673u; n = (n ^ (n >> 15)) * 2246822519u; n ^= n >> 13; return float(n >> 8) / 16777216.0; }
float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
float lum(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
vec3 T(vec2 p) { return texture(uTex, p).rgb; }
vec3 grano(vec3 c, float a, float t) {
  vec2 p = v * vec2(uAsp, 1.0) * 540.0; float z = floor(t * 24.0);
  float g = (n2(p + z * 17.13) + n2(p * 1.9 + z * 31.7) - 1.0);
  float y = lum(c); return c + g * a * 0.34 * (0.35 + 1.3 * y * (1.0 - y) * 2.0);
}
float vin(float a) { vec2 c = (v - 0.5) * vec2(mix(1.0, uAsp, 0.5), 1.0) * 1.25; return 1.0 - a * 0.85 * smoothstep(0.25, 1.0, length(c)); }
void main() {
  vec3 c = T(v); float a = uA, t = uTime; vec2 px = vec2(1.0 / (uAlto * uAsp), 1.0 / uAlto) * (uAlto / 1080.0);
  if (uTipo == 1) c = grano(c, a, t);
  else if (uTipo == 2) c *= vin(a);
  else if (uTipo == 3) c = mix(c, texture(uBor, v).rgb, smoothstep(0.0, 0.35, a));
  else if (uTipo == 4) { vec3 b = (T(v + px * vec2(1.5, 0)) + T(v - px * vec2(1.5, 0)) + T(v + px * vec2(0, 1.5)) + T(v - px * vec2(0, 1.5))) / 4.0; c += (c - b) * a * 2.2; }
  else if (uTipo == 5) { vec3 b = texture(uBor, v).rgb; b = b * smoothstep(0.35, 0.9, lum(b)) * a; c = 1.0 - (1.0 - c) * (1.0 - clamp(b, 0.0, 1.0)); }
  else if (uTipo == 6) { vec2 d = (v - 0.5) * a * 0.03; c = vec3(T(v + d).r, c.g, T(v - d).b); }
  else if (uTipo == 7) { float n = mix(240.0, 18.0, sqrt(a)); vec2 g = vec2(n * uAsp, n); c = T((floor(v * g) + 0.5) / g); }
  else if (uTipo == 8) { float z = floor(t * 12.0), on = step(0.55, h(vec2(z, 4.1))), y = floor(v.y * 26.0), d = (h(vec2(y, z)) - 0.5) * 0.18 * a * on * step(0.6, h(vec2(z, y + 7.0))); vec2 q = v + vec2(d, 0.0); float x = 0.012 * a * (0.4 + on); c = vec3(T(q + vec2(x, 0)).r, T(q).g, T(q - vec2(x, 0)).b); }
  else if (uTipo == 9) {
    float w = (n2(vec2(v.y * 60.0, t * 9.0)) - 0.5) * 0.006 * a, b = smoothstep(0.06, 0.0, abs(v.y - fract(-t * 0.13) * 1.2 + 0.1)); vec2 q = v + vec2(w + b * 0.02 * a * (h(vec2(v.y * 200.0, t)) - 0.5), 0.0); float x = 0.005 * a;
    vec3 s = vec3(T(q + vec2(x, 0)).r, T(q).g, T(q - vec2(x, 0)).b), z = (T(q - vec2(x * 2.0, 0)) + T(q + vec2(x * 2.0, 0))) * 0.5; float y = lum(s);
    s = mix(s, y + (z - lum(z)) * 1.15, 0.75 * a); s *= 1.0 - 0.13 * a * step(0.5, fract(v.y * 270.0)); c = mix(s, s * 0.92 + vec3(0.03, 0.03, 0.05), a) + (h(v * 900.0 + fract(t)) - 0.5) * 0.09 * a + b * 0.10 * a;
  }
  else if (uTipo == 10) {
    float z = floor(t * 18.0); vec2 j = (vec2(h(vec2(z, 1.0)), h(vec2(z, 2.0))) - 0.5) * 0.006 * a; c = T(v + j); float y = lum(c); c = mix(c, vec3(y) * vec3(1.07, 0.98, 0.82) + 0.02, 0.75 * a); c *= 1.0 + (h(vec2(z, 3.0)) - 0.5) * 0.16 * a;
    float r = h(vec2(z, 5.0)); if (h(vec2(floor(t * 6.0), 8.0)) > 0.45) c += 0.28 * a * smoothstep(0.0012, 0.0, abs(v.x - r - 0.003 * sin(v.y * 9.0))) * n2(vec2(v.y * 14.0, z));
    for (int i = 0; i < 4; i++) { vec2 p = vec2(h(vec2(z, float(i) + 11.0)), h(vec2(z, float(i) + 21.0))); float d = length((v - p) * vec2(uAsp, 1.0)); float q = 0.002 + 0.006 * h(vec2(float(i), z)); if (h(vec2(z, float(i) + 31.0)) > 0.6) c -= 0.5 * a * smoothstep(q, q * 0.4, d); }
    c = grano(c, 0.7 * a, t) * vin(0.6 * a);
  }
  else if (uTipo == 11) { vec2 q = (v - vec2(1.05 + 0.12 * sin(t * 0.7), 0.75 + 0.25 * sin(t * 0.43))) * vec2(uAsp, 1.0); float g = exp(-dot(q, q) * 1.7) * (0.75 + 0.25 * sin(t * 1.9)) + 0.4 * exp(-pow(abs(v.x + 0.04 - 0.05 * sin(t * 0.9)) * 5.0, 2.0)); vec3 l = (vec3(1.0, 0.42, 0.14) * g + vec3(1.0, 0.8, 0.5) * g * g * 0.7) * a * 1.3; c = 1.0 - (1.0 - c) * (1.0 - clamp(l, 0.0, 1.0)); }
  else if (uTipo == 12) c = mix(c, T(vec2(0.5 - abs(v.x - 0.5), v.y)), step(0.01, a));
  else if (uTipo == 13) { vec2 j = vec2(n2(vec2(t * 7.0, 1.0)) - 0.5, n2(vec2(t * 6.3, 9.0)) - 0.5) * 0.05 * a; float r = (n2(vec2(t * 5.0, 17.0)) - 0.5) * 0.05 * a; vec2 q = (v - 0.5) * vec2(uAsp, 1.0) / (1.0 + 0.09 * a); q = mat2(cos(r), -sin(r), sin(r), cos(r)) * q; c = T(q / vec2(uAsp, 1.0) + 0.5 + j); }
  else if (uTipo == 14) { float k = pow(1.0 - fract(t * 2.0), 3.0); c = T((v - 0.5) / (1.0 + 0.14 * a * k) + 0.5); }
  else if (uTipo == 15) { float b = (1.0 - min(uAsp / 2.39, 1.0)) * 0.5; if (uAsp > 2.38) b = 0.0; if (uAsp < 1.0) b = 0.12; b *= smoothstep(0.0, 0.5, a); c *= step(b, v.y) * step(b, 1.0 - v.y); }
  else if (uTipo == 16) c = mix(c, 1.0 - c, a);
  else if (uTipo == 17) { float n = mix(160.0, 50.0, a); vec2 g = v * vec2(uAsp, 1.0) * n; g = mat2(0.7071, -0.7071, 0.7071, 0.7071) * g; vec2 k = (floor(g) + 0.5); vec2 q = transpose(mat2(0.7071, -0.7071, 0.7071, 0.7071)) * k / n / vec2(uAsp, 1.0); float y = lum(T(q)); float r = sqrt(1.0 - y) * 0.72; c = vec3(smoothstep(r - 0.06, r + 0.06, length(g - k))); }
  o = vec4(clamp(c, 0.0, 1.0), 1.0);
}
