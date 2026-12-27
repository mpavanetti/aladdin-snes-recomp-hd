#!/bin/bash
# build.sh: the game for Windows and Linux -> play/windows, play/linux
set -euo pipefail
. "$(dirname "$0")/scripts/box.sh"
[ -s decomp/native/aladdin/assets/game.dat ] || { echo "run ./setup.sh first" >&2; exit 1; }
in_box bash scripts/in_shaders.sh
in_box bash scripts/in_build.sh
for os in windows linux; do
    mkdir -p "play/$os"
    cp decomp/native/aladdin/assets/{game.dat,level_pictures.dat} "play/$os/"
    [ ! -e build/hd.pak ] || cp build/hd.pak "play/$os/"
done
cp build/windows/aladdin.exe play/windows/; cp build/linux/aladdin play/linux/
[ -e build/hd.pak ] || echo "no 4K art yet (./art.sh makes it): the game shows the original pixels"
echo "done: play/windows/aladdin.exe, play/linux/aladdin"
