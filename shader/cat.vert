#version 440
layout(location = 0) in vec4 qt_Vertex;
layout(location = 1) in vec2 qt_MultiTexCoord0;
layout(location = 0) out vec2 qt_TexCoord0;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float unit;      // bir pikselin birim karşılığı
    float extent;
    float ground;
    mat4 p0; mat4 p1; mat4 p2; mat4 p3; mat4 p4; mat4 p5;
    mat4 p6; mat4 p7; mat4 p8; mat4 p9; mat4 p10; mat4 p11;
    mat4 head; mat4 body;
    vec4 neck; vec4 axis; vec4 shadow;
    vec4 face;       // göz, ağız, mutlu, iri
    vec4 misc;       // zaman, sersem, hız, çizgi
    vec4 fur; vec4 shade; vec4 light; vec4 mark; vec4 collar; vec4 ink; vec4 eyec;
    vec4 shape;      // baş, kulak boyu, kulak eni, kuyruk boyu
    vec4 pat;        // çizgi, benek, maske, çorap
    vec4 pat2;       // halka, kuyruk ucu (0 yok, 1 desen, 2 açık), erime, boş
};
void main() {
    qt_TexCoord0 = qt_MultiTexCoord0;
    gl_Position = qt_Matrix * qt_Vertex;
}
