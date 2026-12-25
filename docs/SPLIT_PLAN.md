# Plan: split Amoleo OS into one repo per console

Draft, 24 December 2026. Nothing here has been done yet.

## Target

| Repo | Holds | Forked from | Licence |
|---|---|---|---|
| `Amoleo-OS` | Front page, art converters, shared files, web patcher | none | GPLv3 |
| `Amoleo-OS-GBA` | Omega DE, EverDrive Pro, X5 | FrankieT19/slot-advance | GPLv3 |
| `Amoleo-OS-GB` | GB X7 | none | GPLv3 |
| `Amoleo-OS-SNES` | FX Pak Pro | ludufre/sd2snes (sd2snes+) | GPLv2 |

## How the repos depend on each other

- `GBA` and `GB` include `Amoleo-OS` as a git submodule (`hub/`), for the converters and shared files.
  GB needs this too: `patch_screen.py` imports `snes_file.py`, which imports `x7_snes.py` and the art modules.
- `Amoleo-OS` includes neither. Each OS repo builds a **patch bundle** (the changed bytes, the added files and
  the source commit) and attaches it to a release. The web patcher is assembled from those downloads.
- So dependencies only point one way. Submodules in both directions would be circular.
- `SNES` takes no code from the others. It only reads the files the converters write to the card.

## Where things go

| Goes to | Files |
|---|---|
| `Amoleo-OS` | `patcher/`, `tests/test_patcher.mjs`, `tests/test_converter.py`, `assets/slot/`, `Convert Labels.bat`, `app/` (converter parts) |
| | `tools/`: `convert_labels`, `converter_app`, `build_converter_app`, `gbc_art`, `simple_cartridge`, `special_cartridge`, `generate_*_shells/moulds`, `x7_icons`, `x7_sgb`, `x7_snes*`, `make_box_art`, `make_manual`, `make_x7_box`, `make_x7_manual`, `make_about`, `about_pictures`, `console_strips`, `make_examples` |
| | Shared: `common/slot_help.h` and `common/slot_menu_font.inc` (GB reads both) |
| | Docs: `ABOUT_GAMES`, `BOX_ART`, `MANUALS`, `TAGS`, `VERSIONS`, `SPECIAL_CARTS`, `MOVING_CARDS`, screenshots |
| `Amoleo-OS-GBA` | `common/` (rest), `platform/`, `kernels/`, `patches/`, `preview/`, `validation/`, the other `tools/` and `tests/`, theme tools, `UPSTREAM.json`, `Build.bat` |
| `Amoleo-OS-GB` | `tools/x7-menu/` |
| Each repo | Its own `README.md`, `LICENSE`, `NOTICE.md`, `AGENTS.md`, `.gitignore`, `requirements.txt` |

Check while moving: `make_about.py` or the converters may read files this table puts elsewhere, and
`test_converter.py` reads `common/slot_render.h` to keep cartridge labels in step (move that one check to GBA).

## Steps

### 0. Tidy up (no effect on GitHub until the push)
1. Commit the X5 work in progress and push `main` (27 commits are not on GitHub yet).
2. Check the 11 worktrees under `I:\tmp\shuttle` are clean and merged, then remove them.
3. Take a mirror clone as a backup: `git clone --mirror` to `I:\tmp\shuttle\backup`.

### 1. Rename and create (do together, so the patcher is down only briefly)
4. On GitHub, rename `Amoleo-OS` to `Amoleo-OS-GBA`. The fork link, history and release go with it.
5. Create a new public `Amoleo-OS`, not a fork, and push the **full history** to it, `main` and `gh-pages`.
6. Turn on Pages for it (`gh-pages`, `/`). The patcher is back at its old address.
7. `Amoleo-OS-GB` exists with only its README and licence. Merge the full history into its `main`
   (`--allow-unrelated-histories`, keeping that README) and push.

Pushing the full history, then deleting what has moved in an ordinary commit, keeps old commit links
working. That matters: the live patcher links to its source by commit, which the GPL relies on.

### 2. Trim each repo (each on its own branch, one repo at a time)
8. `Amoleo-OS`: delete what belongs to GBA and GB. Move the shared files into `shared/`. Write the front page.
9. `Amoleo-OS-GBA`: delete what moved, add the `hub/` submodule, fix paths in the build scripts and tests.
10. `Amoleo-OS-GB`: keep the X7 files, add the `hub/` submodule, fix paths. Write its short README.

### 3. Join them up
11. Split `tools/build_patcher.py`: the X7 half goes to GB and the X5 half to GBA, each writing a bundle.
    The hub script assembles the bundles. `patch.js` takes a source link per cart instead of one commit.
12. `tools/package.py` (GBA) takes `Label Converter.exe` from a hub release, checking its SHA-256.
13. Release a bundle from GB and GBA, then publish the patcher from the hub.
14. Update links to the old release and repo, and `CLAUDE.local.md`, the local build scripts in
    `I:\tmp\shuttle` and backlog project 40.

### 4. SNES
15. Fork `ludufre/sd2snes` as `Amoleo-OS-SNES` (**done 24 December**) and add its short README
    (once the hub exists to link to).

## Done when
- A fresh clone of GBA and of GB (with submodules) builds and passes its tests.
- GB X7 and X5 files made by the new builds are byte-identical to ones built from the last commit before
  the split, apart from any version or commit stamp.
- The published web patcher produces the same patched menus as before.
- Every README link opens.

## Local folders
Keep `I:\Development\Amoleo-OS` as the hub (Claude's project memory is tied to that path) and clone
`Amoleo-OS-GBA`, `-GB` and `-SNES` beside it.

## Claude Code
Work on all four repos from the one `Amoleo-OS` project, so memory and local notes stay in one place.

- In the hub's `.claude/settings.local.json`, list the other three folders under
  `permissions.additionalDirectories`.
- Keep every local rule in the hub's `CLAUDE.local.md`, with a short part for each console, and say
  where each repo is. The other folders' own `CLAUDE.local.md` and `AGENTS.md` are not loaded for us.
- Name the repo when starting a task: git, pull requests and worktrees follow the folder they run in.
