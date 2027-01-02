#version 300 es
uniform vec2 uP[4];
uniform vec2 uT[4];
uniform mat4 uStm;
out vec2 v;
void main() {
  gl_Position = vec4(uP[gl_VertexID], 0.0, 1.0);
  v = (uStm * vec4(uT[gl_VertexID], 0.0, 1.0)).xy;
}
