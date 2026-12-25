"""Make the GB X7's bundle for the web patcher (in Amoleo-OS, here as hub/).

    python tools/x7-menu/make_bundle.py --stock <GBCOS.BIN>   (makes work/x7-bundle.zip)
"""
from pathlib import Path
import argparse, base64, sys

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).parent), str(root / 'hub/tools')]
import bundle
import patch_screen

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--stock', type=Path, required=True, help="Krikzz's GB X7 menu, v1.06")
stock = parser.parse_args().stock.read_bytes()
patched, symbols = patch_screen.build(stock)
blank, copies = patch_screen.companion(stock, patched, symbols)
assert all(not any(blank[to:to + length]) for to, _, length in copies)
turn = patch_screen.spin(patched, symbols)                  # all ours: see spin.asm
cart = {'input': {'name': 'GBCOS.BIN', 'size': len(stock), 'sha256': bundle.sha(stock)},
        'path': 'GBCSYS/GBCOS.BIN', 'sha256': bundle.sha(patched),
        'runs': bundle.encoded(bundle.changed_runs(stock, patched)),
        'files': [{'url': 'TURNCODE.BIN', 'path': patch_screen.SPIN_PATH, 'sha256': bundle.sha(turn)}],
        # the menu's own file: the page fills in the stock bytes from the user's copy
        'made': [{'path': patch_screen.MENU_PATH, 'data': base64.b64encode(blank).decode(), 'copies': copies,
                  'sha256': bundle.sha(patch_screen.filled(blank, copies, stock))}]}
bundle.write(root / 'work/x7-bundle.zip', 'x7', cart, {'TURNCODE.BIN': turn}, root,
             'https://github.com/ValadAmoleo/Amoleo-OS-GB', ['tools', 'hub'])
