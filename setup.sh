#!/bin/bash
# setup.sh ROM: fetches the two projects this builds on, applies the patches, takes the game's data from your ROM
set -euo pipefail
. "$(dirname "$0")/scripts/box.sh"
[ $# = 1 ] || { echo "usage: $0 path/to/Aladdin-USA.sfc" >&2; exit 2; }
case $1 in /*) rom=$1 ;; *) rom=$OLDPWD/$1 ;; esac
[ -f "$rom" ] || { echo "no such file: $1" >&2; exit 1; }

fetch() { # folder, address, commit, patch
    [ -e "$1/.ready" ] && return
    [ ! -e "$1" ] || { echo "$1/ is from a setup that did not finish: remove it and try again" >&2; exit 1; }
    git init -q "$1"
    git -C "$1" fetch -q --depth 1 "$2" "$3"
    git -C "$1" -c advice.detachedHead=false checkout -q FETCH_HEAD
    git -C "$1" apply "../patches/$4"
    touch "$1/.ready"
    echo "$1: ready"
}
fetch decomp https://github.com/jeff-strutb/aladdinsvhc a7b1ad817c87a330c600da1aa3435acf47e4c099 game.patch
fetch engine https://github.com/jeff-strutb/nativeshvc b3f38646b75bd5edcad81f50c53af2056db65408 engine.patch

docker build -q -t "$IMAGE" scripts >/dev/null && echo "build container: ready"
mkdir -p rom && cp "$rom" rom/aladdin.sfc
in_box python3 decomp/native/aladdin/tools/extract_assets.py rom/aladdin.sfc decomp/native/aladdin/assets
echo "now ./build.sh"
