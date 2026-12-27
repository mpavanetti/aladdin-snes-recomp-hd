# the Linux, headless and Windows builds, at the same time
make() { # folder, options
    n=$1; shift; mkdir -p build
    if cmake -S decomp/native/aladdin -B "build/$n" -G Ninja -DCMAKE_BUILD_TYPE=Release -DNSHVC_ROOT=/w/engine "$@" > "build/$n.log" 2>&1 &&
       cmake --build "build/$n" >> "build/$n.log" 2>&1; then echo "$n: built"
    else echo "$n: FAILED, see build/$n.log"; tail -15 "build/$n.log"; return 1; fi
}
mkdir -p build/vkinc
ln -sfn /usr/include/vulkan build/vkinc/vulkan; ln -sfn /usr/include/vk_video build/vkinc/vk_video
make linux -DNSHVC_HOST=linux -DNSHVC_RENDER=vulkan & a=$!
make headless & b=$!
make windows -DNSHVC_HOST=windows -DNSHVC_RENDER=vulkan -DNSHVC_VULKAN_INCLUDE=/w/build/vkinc -DCMAKE_SYSTEM_NAME=Windows \
    -DCMAKE_C_COMPILER=x86_64-w64-mingw32-gcc -DCMAKE_RC_COMPILER=x86_64-w64-mingw32-windres \
    "-DCMAKE_C_STANDARD_LIBRARIES=-Wl,-Bstatic -lwinpthread -Wl,-Bdynamic" & c=$!
wait $a && wait $b && wait $c || exit 1
# the level select's small pictures, which the game draws itself, once
A=/w/decomp/native/aladdin/assets
[ -s $A/level_pictures.dat ] || { (cd build/headless && PORT_RESDIR=$A PORT_SAVEDIR=/tmp ALADDIN_MAKE_PICTURES=$A/level_pictures.dat \
    timeout 300 ./aladdin --headless --updates 3 > /tmp/log 2>&1); [ -s $A/level_pictures.dat ] || { cat /tmp/log; exit 1; }; echo "level pictures: made"; }
cp $A/level_pictures.dat build/linux/; cp $A/level_pictures.dat build/headless/
