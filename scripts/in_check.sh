cmake -S base/game/native/aladdin -B build/base -G Ninja -DCMAKE_BUILD_TYPE=Release -DNSHVC_ROOT=/w/base/engine -DNSHVC_HOST=linux \
    -DNSHVC_RENDER=vulkan > build/base.log 2>&1 && cmake --build build/base >> build/base.log 2>&1 || { tail -15 build/base.log; exit 1; }
export ALADDIN_EASY_JUMPS=0 ALADDIN_DEV_CHEAT=1 NSHVC_HD=/none
P=/w/decomp/native/checks/plays
one() { # build, name, updates, input, scene
    [ -z "$5" ] || export ALADDIN_DEV_SCREEN=$5
    o=$(mktemp -d); (cd "build/$1" && ./aladdin --headless --updates "$3" --input "$4" --shots "$o" > /dev/null 2>&1)
    (cd "$o" && sha256sum -- *) > "/tmp/$1-$2"; rm -rf "$o"
}
for b in base linux; do
    one $b market 5200 $P/p0-0.txt "" & one $b genie-world 5200 $P/p3-0.txt "" & one $b wheel 2300 /w/plays/wheel-1.txt genie &
done; wait
bad=0
for n in market genie-world wheel; do
    all=$(wc -l < /tmp/linux-$n); d=$(diff /tmp/base-$n /tmp/linux-$n | grep -c '^>')
    echo "$n: $all pictures, $d different"; [ "$all" -gt 1000 ] && [ "$d" = 0 ] || bad=1
done
exit $bad
