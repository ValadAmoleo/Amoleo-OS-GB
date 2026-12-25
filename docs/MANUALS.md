# Read manual

A row in a game's options (**Select**), shown only for games that have a manual file.

The controls match the box viewer: **R** or **A** zooms in, **L** zooms out,
**B** steps back and the **D-pad** moves.

- A page opens whole. **Left** and **Right** turn pages; **B** goes to the menu.
- Zoomed in, the **D-pad** scrolls from the top left, and **A**, **L** or **B** shows
  the whole page again.
- **Select with Left/Right** turns the page and stays zoomed in.

## Making one

Put the booklet's page images in a folder, named so they sort in reading order
(`01.jpg`, `02.jpg`, ...). A scan of two facing pages is split automatically.

    python tools/make_manual.py --card E:/ --pages D:/scans/manual --only "Game"

Files go to `SYSTEM/SLOT/MANUALS/<GBA|GB|GBC>/<game>.man`, about 130 KB a page.
No scans are part of this repository.

Pages are 360 pixels wide, so body text just reads; `--width` takes 240 to 480.
