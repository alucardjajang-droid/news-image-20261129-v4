# The World Today — Sunday 29 November 2026

[![The World Today](https://make.fun/badge/news-image-20261129.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![Rank](https://make.fun/badge/news-image-20261129/alucardjajang-droid/news-image-20261129-v4/rank.svg)](https://make.fun/bounty/news-image-20261129/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![Reward](https://make.fun/badge/news-image-20261129/alucardjajang-droid/news-image-20261129-v4/reward.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)

A single-page broadsheet newspaper image summing up the world's news of
Sunday 29 November 2026 (UTC day): 51 dated stories from 12 regions, 13
code-drawn scenes, a KPI strip, a 00–24 UTC timeline, a world map with 13
numbered pins, and a DATE CHECK box.

## How it is made

`main.py` (Python 3.13, standard library only, no network) draws the whole
page from scratch: a 1024x1024 RGB canvas, a hand-made 5x7 bitmap font,
code-drawn scenes and a code-drawn world map, encoded to PNG with zlib. It
is fully deterministic — running it twice produces byte-identical output.

## Run it

```
MAKEFUN_OUTPUT_DIR=out python3 main.py   # writes out/entry.png
```

## Contents

- `main.py` — the generator (stdlib only)
- `entry.png` — the finished broadsheet
- `DOSSIER.md` — every story with its source and verified date
- `screenshots/` — crops of the rendered page

## Sources and date discipline

Every story on the page happened on Sunday 29 November 2026 and names its
source on the page. Stories that happened on another day are listed in the
DATE CHECK box, not in the news. See `DOSSIER.md` for the full list and the
verification notes.
