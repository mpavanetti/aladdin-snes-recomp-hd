# the engine's shaders -> its Vulkan header (its own script, without the Metal and Direct3D halves)
set -e
cd engine/src/render/shaders
sed -e 's/^    spirv-cross .*//; s/^    (cd "$tmp" && printf .*//' -e 's/^echo "\/\* rr_\(msl\|hlsl\).*//' -e 's/^have_dxc=1/have_dxc=/' \
    -e 's/for f in "$spv" "$msl" "$dxil" "$hlsl"/for f in "$spv"/' -e "s|cd \"\$(dirname \"\$0\")\"|cd $PWD|" \
    -e 's|command -v "$DXC" >/dev/null .*|have_dxc=|' build.sh > /tmp/shaders.sh
sh /tmp/shaders.sh > /tmp/log 2>&1 || { cat /tmp/log; exit 1; }
echo "shaders: ready"
