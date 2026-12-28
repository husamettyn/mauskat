#!/bin/bash
# Run after changing a shader. qsb comes from the qt6-qtshadertools package.
# Optional: with DXBC_RUN set, the packs also carry Direct3D bytecode, so Windows never compiles the shader at start.
# DXBC_RUN gets the .hlsl files and must leave a .dxbc beside each one, for example under Wine:
#   DXBC_RUN="wine python.exe dxbc.py d3dcompiler_47.dll" ./build.sh
cd "$(dirname "$(readlink -f "$0")")" || exit 1
for f in cat.vert cat.frag pixel.frag; do /usr/lib64/qt6/bin/qsb --glsl "300 es,150,330" --hlsl 50 --msl 12 -o ../mauskat/$f.qsb $f || exit 1; done
if [ -n "$DXBC_RUN" ]; then
  for f in vert frag; do /usr/lib64/qt6/bin/qsb -x hlsl,50 -o cat.$f.hlsl ../mauskat/cat.$f.qsb || exit 1; done
  $DXBC_RUN cat.vert.hlsl cat.frag.hlsl || exit 1
  for f in vert frag; do /usr/lib64/qt6/bin/qsb -r dxbc,50,cat.$f.dxbc ../mauskat/cat.$f.qsb || exit 1; rm cat.$f.hlsl cat.$f.dxbc; done
fi
