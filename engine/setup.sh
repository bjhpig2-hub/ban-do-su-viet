#!/bin/bash
# Downloads map data + fonts and builds map textures (run once per session, ~1-2 min)
set -e
cd "$(dirname "$0")"
mkdir -p data fonts
NE=https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson
for f in ne_10m_land ne_10m_rivers_lake_centerlines ne_10m_lakes ne_50m_admin_0_countries ne_10m_admin_0_countries; do
  [ -s data/$f.geojson ] || curl -sSfL -o data/$f.geojson $NE/$f.geojson
done
GF=https://raw.githubusercontent.com/google/fonts/main/ofl
[ -s fonts/BeVietnamPro-Bold.ttf ] || curl -sSfL -o fonts/BeVietnamPro-Bold.ttf $GF/bevietnampro/BeVietnamPro-Bold.ttf
[ -s fonts/BeVietnamPro-SemiBold.ttf ] || curl -sSfL -o fonts/BeVietnamPro-SemiBold.ttf $GF/bevietnampro/BeVietnamPro-SemiBold.ttf
[ -s fonts/Playfair.ttf ] || curl -sSfL -o fonts/Playfair.ttf "$GF/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf"
[ -s fonts/BeVietnamPro-Black.ttf ] || curl -sSfL -o fonts/BeVietnamPro-Black.ttf $GF/bevietnampro/BeVietnamPro-Black.ttf
[ -s fonts/BeVietnamPro-ExtraBold.ttf ] || curl -sSfL -o fonts/BeVietnamPro-ExtraBold.ttf $GF/bevietnampro/BeVietnamPro-ExtraBold.ttf
python3 -c "import scipy, numpy, PIL" 2>/dev/null || pip install --break-system-packages -q scipy numpy pillow
[ -s data/tex_B.png ] || python3 maps.py
TG=https://raw.githubusercontent.com/vasturiano/three-globe/master/example/img
[ -s data/bm4k.jpg ] || curl -sSfL -o data/bm4k.jpg $TG/earth-blue-marble.jpg
[ -s data/topo2k.png ] || curl -sSfL -o data/topo2k.png $TG/earth-topology.png
[ -s data/tex_B_sat.png ] || python3 maps_sat.py

# Vietnamese narration voice (Piper VAIS1000, from Hugging Face)
python3 -c "import piper" 2>/dev/null || pip install --break-system-packages -q piper-tts
VM=https://huggingface.co/rhasspy/piper-voices/resolve/main/vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium
[ -s data/vi_VN-vais1000-medium.onnx ] || { curl -sSfL -o data/vi_VN-vais1000-medium.onnx $VM.onnx && curl -sSfL -o data/vi_VN-vais1000-medium.onnx.json $VM.onnx.json; } || echo "WARNING: voice model download failed (huggingface.co blocked?) - videos will have no narration"
echo "voice ok"
