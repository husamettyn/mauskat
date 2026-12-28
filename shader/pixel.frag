#version 440
// Pixel art, second pass: cat.frag drew one colour per art pixel into a small texture. Each empty art pixel
// next to the cat becomes ink, which gives the one-pixel, never-broken outline that sprites have.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 cells;      // art pixels across and down
    vec4 ink;
};
layout(binding = 1) uniform sampler2D source;

float solid(vec2 t) { return step(0.5, texture(source, (t + 0.5) / cells).a); }

void main() {
    vec2 t = floor(qt_TexCoord0 * cells);
    vec4 c = texture(source, (t + 0.5) / cells);
    if (c.a < 0.5) {
        float edge = max(max(solid(t + vec2(1.0, 0.0)), solid(t - vec2(1.0, 0.0))), max(solid(t + vec2(0.0, 1.0)), solid(t - vec2(0.0, 1.0))));
        c = mix(c, vec4(ink.rgb, 1.0), edge);
    }
    fragColor = c * qt_Opacity;
}
