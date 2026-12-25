# View box art

An optional row in a game's options (**Select**) that shows its retail box as an object you
can turn. It appears only for games that have a box file. On the Omega
Definitive Edition, GBA Pro and X5; not yet tried on a Pro.

- **Left/Right** turn the box and **Up/Down** tilt it, all the way round.
- **R** or **A** zooms in (up to 2.5 times) and **L** out. Zoomed in, the D-pad
  moves around the picture; hold **Select** to turn and tilt.
- **B** steps back: out of the zoom, then to the menu.
- **L and R together** go back to the opening view.
- Zooming on past the limit opens the face nearest you flat and large, small
  print and all. The D-pad scrolls; **Select with the D-pad** moves to the
  next side, folding round the box (Up from the front is the top, Up from the
  bottom is the front). A side with no picture says so. **B** or **L** returns to
  the box, turned to the side you were looking at.
- While it moves the box is drawn at half resolution, and sharp once it stops.
- Versions of a game share the cart's box.

## Making the art

The scans are not part of this repository. `tools/make_box_art.py` downloads
them for your own card (needs Python, Pillow and curl):

    python tools/make_box_art.py --card E:/ --cache D:/boxcache --dry
    python tools/make_box_art.py --card E:/ --cache D:/boxcache

They come from the [LaunchBox Games Database](https://gamesdb.launchbox-app.com/)
through the [launchbox-covers](https://github.com/Denarmo/launchbox-covers)
index. Files go to `SYSTEM/SLOT/BOXES/<GBA|GB|GBC>/<game>.box`, about 100 KB each,
with a `.big` file beside it of up to 650 KB for the close-ups.

## Your own scans

For sides the database lacks, or has poorly, cut faces from your own scans into a
folder as `front`, `back`, `left`, `right`, `top` or `bottom` (`.png` or `.jpg`). Each one
you supply replaces that face; the rest still come from the database:

    python tools/make_box_art.py --card E:/ --cache D:/boxcache --faces D:/scans/game --only "Game"

`left` is the side you see on turning the box Right; `top` is as read with the
front toward you.

## Limits

- A game is matched by its exact title, without `[tags]`. No guessing: where the
  database names a game differently, list it in a JSON file for `--aliases`.
- The database holds **one spine** per region, shown on the left. The other
  side, the top and the bottom are plain panels unless you supply scans.
- The region follows the ROM's game code where possible; a face missing in that
  region is taken from another release of the same game.
- The front and back may be the database's "reconstructed" or fan-made image
  where it has no scan: the index does not say which.
- Faces are up to 192 texels tall (all the memory there is room for), so the
  smallest print on the back still cannot be read.
- ScreenScraper was considered as a second source. Its API needs developer
  credentials, and nothing is implemented for it.
