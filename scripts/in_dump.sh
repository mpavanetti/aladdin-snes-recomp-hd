# everything the game draws, from the recorded plays that come with the decompilation, its scenes and eight spins of the
# bonus wheel -> dump/ (the art) and dump7/ (the turning, zooming pictures). ONLY=REGEX: some of them.
export ALADDIN_EASY_JUMPS=0 ALADDIN_DEV_CHEAT=1 PLAYS=/w/decomp/native/checks/plays
JOBS=${JOBS:-$(( $(nproc) / 2 ))}
list() { # name, updates, place in the level (- none), input, scene (- none)
    for f in $PLAYS/p*.txt $PLAYS/boss16-2hits.txt; do
        n=$(basename "$f" .txt); echo "$n $(( $(grep -oE '^[0-9]+' "$f" | tail -1) + 200 )) - $f -"
    done
    while read -r n at; do echo "$n $(( $(grep -oE '^[0-9]+' "$PLAYS/$n.txt" | tail -1) + 200 )) $at $PLAYS/$n.txt -"; done <<'END'
end-0-1 2404,200
end-0-2 4196,392
end-1-0 3940,300
end-1-1 3684,328
end-2-0 4452,104
end-2-1 7028,128
end-3-0 3940,136
end-3-1 3940,136
end-3-2 3172,136
end-4-0 2404,392
end-4-1 2916,136
end-4-2 2916,168
end-5-0 3940,232
end-5-2 4708,168
end-5-3 2604,351
END
    for s in "credits 12500" "ending 27000" "genie 6000" "continue 3000" "level-end 4000" "story-card 3000" "ending-story 6000"; do
        set -- $s; echo "scr-$1 $2 - /dev/null $1"
    done
    echo "demo 14000 - /dev/null -"
    for k in 1 2 3 4 5 6 7 8; do echo "wheel-$k 2600 - /w/plays/wheel-$k.txt genie"; done
}
one() {
    [ "$3" = - ] || export ALADDIN_DEV_AT=$3
    [ "$5" = - ] || export ALADDIN_DEV_SCREEN=$5
    if [ "$PASS" = seen ]; then     # which picture each actor shows, so the sweep of poses takes no others'
        cd /w/build/headless
        ALADDIN_DEV_HDPOSES_SEEN=/w/dump/seen/$1 timeout 300 ./aladdin --headless --updates "$2" --input "$4" > /dev/null 2>&1
        return
    fi
    o=/w/dump/$1; mkdir -p "$o" "/w/dump7/$1"; cd /w/build/linux
    ALADDIN_DEV_HDPOSES=/w/dump/seen.txt NSHVC_HD=/none NSHVC_HD_DUMP=$o timeout 600 ./aladdin --headless --updates "$2" --input "$4" > /tmp/$1.log 2>&1 ||
        echo "$1: exit $?"
    find "$o" -name 'M*' -exec mv -t "/w/dump7/$1" {} +
    echo "$1: $(ls "$o" | wc -l) pieces"
}
export -f one
rm -rf /w/dump /w/dump7; mkdir -p /w/dump/seen
list | grep -E "${ONLY:-.}" > /tmp/list
PASS=seen xargs -P "$JOBS" -L 1 bash -c 'one "$@"' _ < /tmp/list
sort -u /w/dump/seen/* > /w/dump/seen.txt
PASS=dump xargs -P "$JOBS" -L 1 bash -c 'one "$@"' _ < /tmp/list
