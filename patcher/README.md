# Web patcher

A static page that adds Amoleo OS to the user's own copy of the stock menu
(GB X7 and GBA Mini / X5), published with GitHub Pages from the `gh-pages` branch.

To build and publish a new version:

1. Commit and push the sources.
2. Build the X5 files: `python tools/build_x5.py <devkitPro>`.
3. `python tools/build_patcher.py --x7-stock path/to/stock/GBCOS.BIN --publish`

Without `--publish` it only builds `work/patcher-site/`. Check it with
`node tests/test_patcher.mjs path/to/stock/GBCOS.BIN`, or serve it with
`python -m http.server -d work/patcher-site`.

One-off setup: repository Settings > Pages > Deploy from a branch > `gh-pages`, `/`.
