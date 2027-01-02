#version 300 es
precision highp float;
in vec2 v;
out vec4 o;
uniform sampler2D uA, uB;
uniform int uTipo;
uniform float uK, uS, uAsp;
float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
vec4 A(vec2 p) { return texture(uA, p); }
vec4 B(vec2 p) { return texture(uB, p); }
vec4 marco(sampler2D t, vec2 p) { vec2 q = step(vec2(0.0), p) * step(p, vec2(1.0)); return texture(t, p) * q.x * q.y; }
float e(float x) { return x < 0.5 ? 4.0 * x * x * x : 1.0 - pow(-2.0 * x + 2.0, 3.0) / 2.0; }
void main() {
  float k = uK, s = mix(0.002, 0.5, uS);
  vec2 c = (v - 0.5) * vec2(uAsp, 1.0);
  if (uTipo == 1) o = mix(A(v), B(v), k);
  else if (uTipo == 2 || uTipo == 3) { vec4 m = uTipo == 2 ? vec4(0, 0, 0, 1) : vec4(1); o = k < 0.5 ? mix(A(v), m, smoothstep(0.0, 1.0, k * 2.0)) : mix(m, B(v), smoothstep(0.0, 1.0, k * 2.0 - 1.0)); }
  else if (uTipo == 4) { float d = v.x + (0.5 - v.y) * 0.18, p = mix(-0.1 - s, 1.1 + s, k); o = mix(B(v), A(v), smoothstep(p - s, p + s, d)); }
  else if (uTipo == 5) { float x = e(k); vec2 q = v - vec2(1.0 - x, 0.0); o = q.x >= 0.0 ? B(q) : A(v + vec2(x * 0.3, 0.0)) * vec4(vec3(1.0 - 0.5 * x), 1.0); }
  else if (uTipo == 6) { float x = e(k); vec2 q = v + vec2(x, 0.0); o = q.x < 1.0 ? A(q) : B(q - vec2(1.0, 0.0)); }
  else if (uTipo == 7) { float r = length(vec2(uAsp, 1.0)) * 0.5, p = mix(-s, r + s, k); o = mix(B(v), A(v), smoothstep(p - s, p + s, length(c))); }
  else if (uTipo == 8) { float x = e(k); vec2 qa = (v - 0.5) / (1.0 + x * 1.6) + 0.5, qb = (v - 0.5) / (0.55 + 0.45 * x) + 0.5; vec4 b = marco(uB, qb); float m = smoothstep(0.25, 0.75, k); o = mix(A(qa), mix(A(qa), b, b.a), m); o.a = 1.0; }
  else if (uTipo == 9) {
    float f = sin(k * 3.14159); vec2 q = c * 1.3 - vec2(mix(-1.6, 1.6, k), 0.25);
    float g = exp(-dot(q, q) * 1.6) + 0.55 * exp(-dot(q + vec2(0.7, 0.5), q + vec2(0.7, 0.5)) * 3.0) + 0.3 * n2(v * 3.0 + k * 2.0);
    vec3 l = vec3(1.0, 0.52, 0.18) * g * 1.7 + vec3(1.0, 0.85, 0.6) * g * g * 0.8;
    vec3 m = mix(A(v), B(v), smoothstep(0.3, 0.7, k)).rgb; o = vec4(1.0 - (1.0 - m) * (1.0 - clamp(l * f, 0.0, 1.0)), 1.0);
  }
  else if (uTipo == 10) { float r = sin(k * 3.14159) * 0.06; vec4 a = vec4(0.0); for (int i = 0; i < 24; i++) { float t = float(i) * 2.39996, q = sqrt((float(i) + 0.5) / 24.0) * r; vec2 d = vec2(cos(t) / uAsp, sin(t)) * q; a += mix(A(v + d), B(v + d), smoothstep(0.35, 0.65, k)); } o = a / 24.0; }
  else if (uTipo == 11) {
    float f = sin(k * 3.14159), z = floor(k * 14.0), y = floor(v.y * 18.0), d = (h(vec2(y, z)) - 0.5) * 0.25 * f * step(0.45, h(vec2(z, y + 3.0)));
    vec2 q = v + vec2(d, 0.0); float x = 0.018 * f, m = step(0.5, k + (h(vec2(y, z + 9.0)) - 0.5) * 0.5 * f);
    vec3 a = vec3(A(q + vec2(x, 0)).r, A(q).g, A(q - vec2(x, 0)).b), b = vec3(B(q + vec2(x, 0)).r, B(q).g, B(q - vec2(x, 0)).b); o = vec4(mix(a, b, m), 1.0);
  }
  else if (uTipo == 12) { float x = e(k), w = sin(k * 3.14159) * 0.12; vec4 a = vec4(0.0); for (int i = 0; i < 16; i++) { float q = v.x + x * 2.0 + (float(i) / 15.0 - 0.5) * w * 2.0; float z = floor(q); float f = q - z; float m = mod(z, 2.0); if (m > 0.5) f = 1.0 - f; a += z >= 1.0 ? (z >= 2.0 ? B(vec2(q - z, v.y)) : B(vec2(f, v.y))) : A(vec2(f, v.y)); } o = a / 16.0; }
  else if (uTipo == 13) { float a = atan(c.x, c.y) / 6.28318; if (a < 0.0) a += 1.0; float w = s * 0.2, p = mix(-w, 1.0 + w, k); o = mix(B(v), A(v), smoothstep(p - w, p + w, a)); }
  else if (uTipo == 14) { float f = fract(v.x * 9.0), w = s * 0.5, p = mix(-w, 1.0 + w, k); o = mix(B(v), A(v), smoothstep(p - w, p + w, f)); }
  else if (uTipo == 15) { float d = n2(v * vec2(uAsp, 1.0) * 6.0) * 0.6 + n2(v * vec2(uAsp, 1.0) * 24.0) * 0.4, w = s * 0.5, p = mix(-w, 1.0 + w, k); o = mix(B(v), A(v), smoothstep(p - w, p + w, d)); }
  else if (uTipo == 16) { float x = e(k), a = x * 3.14159; bool b = x > 0.5; if (b) a -= 3.14159; float z = 1.0 + sin(k * 3.14159) * 0.9; vec2 q = mat2(cos(a), -sin(a), sin(a), cos(a)) * c / z; q = abs(mod(q / vec2(uAsp, 1.0) + 0.5 - 1.0, 2.0) - 1.0); o = b ? B(q) : A(q); }
  else o = k < 0.5 ? A(v) : B(v);
}
