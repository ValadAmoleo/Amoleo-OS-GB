"""Build, and optionally publish, the web patcher.

    python tools/build_x5.py <devkitPro>                  (makes work/x5)
    python tools/build_patcher.py --x7-stock <GBCOS.BIN>  (makes work/patcher-site)
    python tools/build_patcher.py --x7-stock ... --publish

The site holds only the bytes our patches change, never the stock menus.
--publish replaces the gh-pages branch on origin without touching the working
tree; it refuses unless the sources are committed and pushed.
"""
from pathlib import Path
import argparse, base64, hashlib, json, os, shutil, subprocess, sys, tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
sys.path.insert(0, str(root / 'tools/x7-menu'))
import patch_screen
import x5_patch

SOURCES = ['common', 'platform', 'kernels/omega-de/source', 'tools', 'patcher']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args, env=None):
    return subprocess.run(['git', *args], cwd=root, check=True, capture_output=True, text=True,
                          env=env).stdout.strip()


def changed_runs(before, after):
    """(offset, bytes) for each stretch that differs. Gaps are never joined, so
    no unchanged byte of the stock menu gets into the site."""
    assert len(before) == len(after), 'the patch changes the file size'
    found, at = [], 0
    while at < len(after):
        if before[at] == after[at]:
            at += 1
            continue
        end = at
        while end < len(after) and before[end] != after[end]:
            end += 1
        found.append((at, after[at:end]))
        at = end
    return found


def encoded(runs):
    return [[at, base64.b64encode(data).decode()] for at, data in runs]


def x7(stock_path, site):
    stock = stock_path.read_bytes()
    patched, symbols = patch_screen.build(stock)
    blank, copies = patch_screen.companion(stock, patched, symbols)
    assert all(not any(blank[to:to + length]) for to, _, length in copies)
    turn = patch_screen.spin(patched, symbols)                  # all ours: see spin.asm
    (site / 'TURNCODE.BIN').write_bytes(turn)
    return {'input': {'name': 'GBCOS.BIN', 'size': len(stock), 'sha256': sha(stock)},
            'path': 'GBCSYS/GBCOS.BIN', 'sha256': sha(patched),
            'runs': encoded(changed_runs(stock, patched)),
            'files': [{'url': 'TURNCODE.BIN', 'path': patch_screen.SPIN_PATH, 'sha256': sha(turn)}],
            # the menu's own file: the page fills in the stock bytes from the user's copy
            'made': [{'path': patch_screen.MENU_PATH, 'data': base64.b64encode(blank).decode(), 'copies': copies,
                      'sha256': sha(patch_screen.filled(blank, copies, stock))}]}


def x5(site):
    work = root / 'work/x5'
    stub, front = (work / 'stub.bin').read_bytes(), (work / 'FRONTEND.BIN').read_bytes()
    (site / 'FRONTEND.BIN').write_bytes(front)
    return {'input': {'name': 'GBAOS.GBA', 'sha256': x5_patch.STOCK_SHA256},
            'path': 'GBASYS/GBAOS.GBA', 'runs': encoded(x5_patch.runs(stub)),
            'files': [{'url': 'FRONTEND.BIN', 'path': 'GBASYS/SLOT/FRONTEND.BIN', 'sha256': sha(front)}]}


def publish(site):
    dirty = git('status', '--porcelain', '--', *SOURCES)
    if dirty:
        sys.exit('commit these before publishing, so the published source matches:\n' + dirty)
    if not git('branch', '-r', '--contains', 'HEAD'):
        sys.exit('push this commit before publishing: the page links to its source')
    with tempfile.TemporaryDirectory() as temp:
        env = {**os.environ, 'GIT_INDEX_FILE': str(Path(temp) / 'index')}
        git('--work-tree', str(site), 'add', '-A', '-f', '.', env=env)
        tree = git('write-tree', env=env)
    parent = []
    if git('ls-remote', '--heads', 'origin', 'gh-pages'):
        git('fetch', 'origin', 'gh-pages')
        parent = ['-p', git('rev-parse', 'FETCH_HEAD')]
    commit = git('commit-tree', tree, *parent, '-m', 'Web patcher from ' + git('rev-parse', '--short', 'HEAD'))
    git('push', 'origin', commit + ':refs/heads/gh-pages')
    print('pushed gh-pages', commit[:7])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--x7-stock', type=Path, required=True, help="Krikzz's GB X7 menu, v1.06")
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    site = root / 'work/patcher-site'
    shutil.rmtree(site, ignore_errors=True)
    site.mkdir(parents=True)
    for name in ('index.html', 'patch.js'):
        shutil.copy2(root / 'patcher' / name, site / name)
    for name in ('LICENSE', 'NOTICE.md'):
        shutil.copy2(root / name, site / name)
    (site / '.nojekyll').write_bytes(b'')
    manifest = {'commit': git('rev-parse', 'HEAD'),
                'modified': bool(git('status', '--porcelain', '--', *SOURCES)),
                'carts': {'x7': x7(args.x7_stock, site), 'x5': x5(site)}}
    (site / 'manifest.json').write_text(json.dumps(manifest, separators=(',', ':')), encoding='utf-8')
    for name, cart in manifest['carts'].items():
        print(name, len(cart['runs']), 'runs,', sum(len(base64.b64decode(d)) for _, d in cart['runs']), 'bytes')
    print('built', site)
    if args.publish:
        publish(site)


if __name__ == '__main__':
    main()
