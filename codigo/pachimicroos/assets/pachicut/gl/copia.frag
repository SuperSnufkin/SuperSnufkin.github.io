#version 300 es
precision highp float;
in vec2 v;
out vec4 o;
uniform sampler2D uTex;
uniform vec2 uDir;
uniform float uOp;
void main() {
  if (uDir == vec2(0.0)) { o = texture(uTex, v) * uOp; return; }
  vec4 s = texture(uTex, v) * 0.2270;
  s += (texture(uTex, v + uDir * 1.3846) + texture(uTex, v - uDir * 1.3846)) * 0.3162;
  s += (texture(uTex, v + uDir * 3.2308) + texture(uTex, v - uDir * 3.2308)) * 0.0703;
  o = s;
}
