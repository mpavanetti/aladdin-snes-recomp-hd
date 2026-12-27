#!/bin/bash
# check.sh: without the 4K art the game must draw exactly what the untouched one draws: 12,700 pictures compared
set -euo pipefail
. "$(dirname "$0")/scripts/box.sh"
if [ ! -d base ]; then      # both projects as they were, without the patches
    mkdir base base/game base/engine
    git -C decomp archive HEAD native | tar xf - -C base/game; git -C engine archive HEAD | tar xf - -C base/engine
    cp -r decomp/native/aladdin/assets/. base/game/native/aladdin/assets/
fi
in_box bash scripts/in_check.sh
