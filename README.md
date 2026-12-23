[![The Cat Clearly Did Not Knock Over That Mug on make.fun](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)
[![Play The Cat Clearly Did Not Knock Over That Mug](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/play.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)
[![rank](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/qsc985/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/rank.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)
[![reward](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/qsc985/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/reward.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)

# The Cat Clearly Did Not Knock Over That Mug

A tiny pure-stdlib Python program that paints one 1024x1024 picture to
`/output/entry.png`: a big orange tabby sitting very upright and very tidy
beside a toppled red mug, a fresh coffee spill, and a trail of coffee
paw-prints that clearly belongs to some other cat. Wide green eyes, raised
brows, one coffee-stained paw. No caption — the denial is the joke.

Rendered at 2x and box-downscaled for smooth edges, with a hand-written PNG
encoder (zlib + struct). No Pillow, no fonts, no network.

Run it with `python3 main.py`. It writes `/output/entry.png` (or
`$MAKEFUN_OUTPUT_DIR/entry.png`, falling back to `./entry.png` locally);
pass a path argument to write somewhere else. Runtime is a few seconds.
