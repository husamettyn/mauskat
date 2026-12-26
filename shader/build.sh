#!/bin/bash
# Shader değişince çalıştır. qsb, qt6-qtshadertools paketinden gelir.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
for f in vert frag; do /usr/lib64/qt6/bin/qsb --glsl "300 es,150,330" --hlsl 50 --msl 12 -o ../pounceling/cat.$f.qsb cat.$f || exit 1; done
