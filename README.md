# Aladdin 4K

The Super Nintendo *Aladdin* (1993) as a native PC game, with its art upscaled to 4K. Same levels, same physics, same
timing: no emulator, just sharper pictures, a wider view and smoother motion.

![The first level in widescreen](docs/widescreen.jpg)

> **You need your own copy of the game.** No ROM, no game data and no art pack is in this repository, and please don't ask
> for them. The scripts make everything on your computer from your own Aladdin (USA) cartridge file.

## Before and after

Original on the left, 4K on the right, at the same moment of the game.

![Close-up of Aladdin in the market](docs/close-up.jpg)
![Agrabah's market](docs/market.jpg)
![The rooftops at sunset](docs/rooftops.jpg)
![Inside the lamp](docs/genie-world.jpg)
![The Cave of Wonders](docs/cave.jpg)
![Jafar as a snake](docs/jafar.jpg)

## What this adds

- **4K art** for the levels, characters, status bar, title and bonus wheel: 8 × 8 new pixels for each original one.
- **Original or 4K at any time**: press F2, or push the right stick in.
- **Easy jumps**, if you want them: a jump pressed a moment too late at an edge, or too early before landing, still
  counts. Turn it off in the pause menu for the original rules.

Widescreen, motion as smooth as your monitor, save slots, level select, controller support and key remapping come from
[Aladdin Remastered](https://github.com/jeff-strutb/aladdinsvhc), the project this one builds on.

## How it works

1. **The game** is Jeffrey Wilbur's decompilation of the cartridge, rebuilt in C, running on his engine
   [nativeshvc](https://github.com/jeff-strutb/nativeshvc). This repository holds patches to both.
2. **The art** starts with the game playing itself. Recorded runs of the levels write out every tile and pose they draw,
   and [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) enlarges them 8 times, as whole scenes and whole figures so
   that lines join up.
3. **In the game**, each 8 × 8 tile is recognised by its pixels and its neighbours, and the matching piece of 4K art is
   drawn in its place. Fades, flashes and colour changes still work. Anything without new art shows the original pixels.

With the art switched off, the patched game draws exactly what the unpatched one does. `./check.sh` compares 12,700
pictures to prove it.

## Build it

You need Linux with Docker and git, and for the art a graphics card and
[realesrgan-ncnn-vulkan](https://github.com/xinntao/Real-ESRGAN/releases). Allow 20 GB of disk.

```bash
git clone https://github.com/mpavanetti/alladin-snes-recomp-hd && cd alladin-snes-recomp-hd
./setup.sh path/to/Aladdin-USA.sfc                      # fetch, patch, read your ROM
./build.sh                                              # the game, for Windows and Linux
REALESRGAN=/path/to/realesrgan-ncnn-vulkan ./art.sh     # the 4K art (optional)
```

The game is then in `play/windows` and `play/linux`. Keep the files of a folder together. The art takes about 3 GB of the
graphics card's memory.

## Known flaws

- Small faces are the weak spot: Aladdin's is 12 pixels wide in the original, so there is little to work from.
- A faint seam sometimes shows where two pieces of a large figure meet.
- Tested on Windows 11 with an NVIDIA card. The new art has been checked on recorded runs of the levels, but nobody has
  played it from start to finish by hand yet.
- macOS isn't covered: the 4K drawing is only in the engine's Vulkan renderer.

## Licence and credits

The code here is [AGPL-3.0](LICENSE), like the engine it changes. The patch to the game is CC0, like the game's
decompilation. See [NOTICE](NOTICE). Nearly all the hard work is
[Jeffrey Wilbur's](https://github.com/jeff-strutb); the enlarging is
[Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)'s.

This is a fan project, made for fun and not for sale. It isn't connected with or approved by Disney, Capcom or Nintendo.
*Aladdin*, its characters and its art belong to their owners; the screenshots are here only to show what the code does.
