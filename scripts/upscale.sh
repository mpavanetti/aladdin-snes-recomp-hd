#!/bin/bash
# upscale.sh JOB: art/JOB/in and inm (the covers) -> art/JOB/out, 8 times larger, with Real-ESRGAN on the graphics card:
# the video model doubles and cleans, then the anime model draws the lines at 4 times that.
set -euo pipefail
d=$(cd "$(dirname "$0")/../art/$1" && pwd)
r=${REALESRGAN:?set REALESRGAN to the folder of realesrgan-ncnn-vulkan (its program and its models folder)}
r=$(cd "$r" && pwd); x=$r/realesrgan-ncnn-vulkan; [ -x "$x" ] || x=$x.exe
[ -x "$x" ] || { echo "no realesrgan-ncnn-vulkan in $r" >&2; exit 1; }
cd "$d"; rm -rf mid midm out; mkdir mid midm out
go() { "$x" -i "$1" -o "$2" -n "$3" -s "$4" -m "$r/models" -j 4:2:4 > "$d/upscale.log" 2>&1 || { tail -5 "$d/upscale.log" >&2; exit 1; }; }
go in mid realesr-animevideov3 2; go mid out realesrgan-x4plus-anime 4
go inm midm realesr-animevideov3 2; go midm out realesr-animevideov3 4
rm -rf mid midm
want=$(ls in inm | grep -c png); got=$(ls out | wc -l)
[ "$want" = "$got" ] || { echo "$1: $got of $want pictures came out" >&2; exit 1; }
echo "$1: $got pictures upscaled"
