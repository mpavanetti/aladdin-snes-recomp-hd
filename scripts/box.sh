# box.sh: run "in_box COMMAND..." in the build container, with no network, this folder as /w (sourced by the others)
cd "$(dirname "${BASH_SOURCE[0]}")/.."
IMAGE=aladdin-4k-recomp
in_box() { docker run --rm -w /w --network none --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/w" "$IMAGE" "$@"; }
