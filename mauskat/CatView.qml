import QtQuick

ShaderEffect {
    id: cat
    objectName: "cat"
    property string coatName: ""
    property real unit: 1
    property real extent: 78
    property real ground: 0.64
    property matrix4x4 p0
    property matrix4x4 p1
    property matrix4x4 p2
    property matrix4x4 p3
    property matrix4x4 p4
    property matrix4x4 p5
    property matrix4x4 p6
    property matrix4x4 p7
    property matrix4x4 p8
    property matrix4x4 p9
    property matrix4x4 p10
    property matrix4x4 p11
    property matrix4x4 head
    property matrix4x4 body
    property vector4d neck
    property vector4d axis
    property vector4d shadow
    property vector4d face
    property vector4d misc
    property color fur
    property color shade
    property color light
    property color mark
    property color collar
    property color ink
    property color eyec
    property vector4d shape
    property vector4d pat
    property vector4d pat2
    property vector4d pat3
    property color patch2
    property color eye2
    property vector4d kind: Qt.vector4d(0, 0, 1, 0)
    property color horn
    // set by pacing.py on slow graphics: draw into a smaller texture and scale it up smoothly
    property size lowres: Qt.size(0, 0)
    // set by place() for pixel art: draw one texel per pixel-art pixel and blow it up without smoothing
    property size pixel: Qt.size(0, 0)
    layer.enabled: lowres.width > 0 || pixel.width > 0
    layer.textureSize: pixel.width > 0 ? pixel : lowres
    layer.smooth: pixel.width <= 0
    layer.effect: pixel.width > 0 ? outline : null
    Component {
        id: outline
        ShaderEffect {
            property size cells: cat.pixel
            property color ink: cat.ink
            fragmentShader: "pixel.frag.qsb"
        }
    }
    blending: true
    vertexShader: "cat.vert.qsb"
    fragmentShader: "cat.frag.qsb"
}
