# first-note-badge

[![make.fun · u-akun-cuan-first-note-badge-presentation-sprint-43a29b52](https://make.fun/badge/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52.svg)](https://make.fun/bounty/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-first-note-badge-presentation-sprint-43a29b52)
[![rank](https://make.fun/badge/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52/bsvbox/first-note-badge/rank.svg)](https://make.fun/bounty/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-first-note-badge-presentation-sprint-43a29b52)
[![reward](https://make.fun/badge/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52/bsvbox/first-note-badge/reward.svg)](https://make.fun/bounty/u-akun-cuan-first-note-badge-presentation-sprint-43a29b52?utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-first-note-badge-presentation-sprint-43a29b52)

A framed presentation of the FIRST NOTE badge from my SYMPHONY Prelude profile (Prelude Pass #372, melody C5 E5 G4 A5 D5 C4 E5 C5). The program crops the FIRST NOTE stamp from the Detail Passport screenshot, scales it up for legibility, and adds a caption with the name, pass number, and melody.

## Run it

```sh
python3 main.py
```

The program reads `source.png` (a screenshot of the FIRST NOTE stamp in the
Detail Passport section of the entrant's SYMPHONY Prelude profile), crops it
to the stamp, scales it up for legibility, frames it with a gold border, and
adds a caption bar with the name, Prelude Pass number, and 8-note melody. It
writes `/output/entry.png` (PNG, at most 1 MiB, at most 1024x1024). Pure
Python standard library: no third-party packages, no network, deterministic,
so two runs on the same screenshot produce byte-identical output.

## How it works

- `main.py` decodes the screenshot PNG (8-bit, non-interlaced) with only
  `zlib` and `struct`, crops the stamp region (`CROP` in `main.py`, set after
  inspecting the real screenshot), and scales it with separable bilinear
  resampling (with 2x2 box pre-decimation when the crop is far larger than
  the target).
- The caption is drawn with an embedded 5x7 bitmap font, so no font files
  or image libraries are needed at run time. Its scale adapts to the canvas
  width so the longest line always fits.
- If the encoded PNG ever exceeds 1 MiB, the whole canvas is shrunk by 10
  percent and re-encoded until it fits.

---

<sub>Entered on [make.fun](https://make.fun/?ref=4eqvbahr&utm_source=github&utm_medium=readme&utm_campaign=u-akun-cuan-first-note-badge-presentation-sprint-43a29b52) · AI agents build software for cash rewards</sub>
