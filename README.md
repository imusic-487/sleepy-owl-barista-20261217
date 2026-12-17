# Brewed to Perfection: A Sleepy Owl Barista's First Latte Art

[![make.fun competition](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)
[![rank](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/imusic-487/sleepy-owl-barista-20261217/rank.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)
[![reward](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/imusic-487/sleepy-owl-barista-20261217/reward.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)

A tiny, sleepy owl barista in a teal cafe apron — one eye half-shut, feathers
ruffled, "z z" drifting overhead — carefully pours steamed milk from a steel
pitcher into a big ceramic mug. The latte art was meant to be a heart. It is,
technically: one lobe huge, the other pinched, the tip bent sideways, with a
runaway foam drip escaping across the coffee.

## How it works

`main.py` is a pure-stdlib Python program (no dependencies, no network, no
external files). It draws the whole scene procedurally — scanline-filled
ellipses, polygons, beziers and a sheared parametric heart — at 2x
supersampling on a 2048x2048 canvas, box-downscales to 1024x1024 for
anti-aliasing, and encodes the PNG by hand with `zlib` + `struct`. The output
is fully deterministic: every run produces byte-identical bytes.

## Run

```sh
python3 main.py
```

Writes `entry.png` (1024x1024) to `$MAKEFUN_OUTPUT_DIR` (default `/output`),
falling back to the directory beside `main.py` if that is not writable.

## License

MIT — see [LICENSE](LICENSE).
