FROM debian:trixie-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
    gcc g++ libc6-dev cmake ninja-build python3 python3-numpy python3-pil pkg-config \
    libvulkan-dev mesa-vulkan-drivers glslang-tools spirv-cross libwayland-dev wayland-protocols libxkbcommon-dev \
    libx11-dev libxext-dev libxi-dev libxrandr-dev libxcursor-dev libxfixes-dev libasound2-dev libpulse-dev \
    libpipewire-0.3-dev libudev-dev gcc-mingw-w64-x86-64 binutils-mingw-w64-x86-64 \
  && rm -rf /var/lib/apt/lists/*
