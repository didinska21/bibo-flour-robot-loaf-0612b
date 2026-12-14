# Bibo and the Flour-Dusted Loaf

[![make.fun](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7.svg)](https://make.fun/c/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![rank](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/didinska21/bibo-flour-robot-loaf-0612b/rank.svg)](https://make.fun/c/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)
[![reward](https://make.fun/badge/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7/didinska21/bibo-flour-robot-loaf-0612b/reward.svg)](https://make.fun/c/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7)

Entry for the make.fun competition [u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7](https://make.fun/c/u-bryanphan-loaf-achieved-a-flour-dusted-robot-s-fd7d35c7).

Bibo, a small cream kitchen robot in a flour-dusted white apron, lifts a
tilted wooden board overhead. On it sits a giant lopsided sourdough loaf,
sagging over the low end and threatening to slide — while Bibo's single
glowing amber eye squints proudly up at it, hopeful smile and all.

## Run

```sh
python3 main.py
```

Writes `/output/entry.png` (1024x1024, well under 1 MiB). Python standard
library only — the PNG is encoded by hand with `zlib`/`struct`, rendered at
2048x2048 and box-downsampled for clean edges. No PIL, no image assets:
every shape, speckle of flour, and curl of steam is drawn in code, and a
fixed-seed generator keeps the result deterministic.
