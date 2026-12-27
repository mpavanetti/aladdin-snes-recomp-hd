#!/bin/bash
# art.sh: the 4K art from your own ROM -> build/hd.pak (1.8 GB). Needs a graphics card and Real-ESRGAN:
#   REALESRGAN=/path/to/realesrgan-ncnn-vulkan ./art.sh
set -euo pipefail
. "$(dirname "$0")/scripts/box.sh"
[ -x build/linux/aladdin ] || { echo "run ./build.sh first" >&2; exit 1; }
: "${REALESRGAN:?set REALESRGAN to the folder of realesrgan-ncnn-vulkan (github.com/xinntao/Real-ESRGAN, Releases)}"
echo "1/4 playing the game to see all it draws"; in_box env ONLY="${ONLY:-}" bash scripts/in_dump.sh
echo "2/4 laying it out"
# (the order matters: the first play a piece is seen in gives its picture)
in_box bash -c 'shopt -s nullglob; python3 tools/bake.py plan main dump/p* dump/boss* dump/end* dump/demo* dump/scr* dump/wheel*'
in_box bash -c 'python3 tools/m7.py plan planes dump7/*'
echo "3/4 upscaling"; scripts/upscale.sh main; scripts/upscale.sh planes
echo "4/4 packing"
in_box python3 tools/bake.py pack main build/main.pak
in_box python3 tools/m7.py pack planes build/main.pak build/hd.pak
rm -f build/main.pak
for os in windows linux; do [ ! -d "play/$os" ] || cp build/hd.pak "play/$os/"; done
echo "done: hd.pak is beside the game"
