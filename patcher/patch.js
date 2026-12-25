// Patches a stock menu in the browser and packs the result as a ZIP laid out like
// the card. Nothing is uploaded. Also loaded by tests/test_patcher.mjs.

export async function sha256(bytes) {
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
}

const unbase64 = text => Uint8Array.from(atob(text), c => c.charCodeAt(0));

/** The patched menu, or an Error whose message can be shown as it is. */
export async function patchMenu(cart, stock) {
  const found = await sha256(stock);
  if (found === cart.sha256) throw new Error('This menu is already patched. Choose your stock backup instead.');
  if (found !== cart.input.sha256)
    throw new Error(`This is not the supported ${cart.input.name}, so it has not been changed. ` +
      'It may be another version, or already patched.');
  const patched = new Uint8Array(stock);
  for (const [offset, data] of cart.runs) patched.set(unbase64(data), offset);
  if (cart.sha256 && await sha256(patched) !== cart.sha256)
    throw new Error('The patched file did not check out. Reload the page and try again.');
  return patched;
}

/** Files made partly from the stock menu: [{path, data}]. copies: [[to, from, length]]. */
export async function madeFiles(cart, stock) {
  const files = [];
  for (const { path, data: blank, copies, sha256: wanted } of cart.made ?? []) {
    const data = unbase64(blank);
    for (const [to, from, length] of copies) data.set(stock.subarray(from, from + length), to);
    if (await sha256(data) !== wanted) throw new Error('The menu file did not check out. Reload the page and try again.');
    files.push({ path, data });
  }
  return files;
}

const table = Array.from({ length: 256 }, (_, n) => {
  for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
  return n >>> 0;
});

export function crc32(bytes) {
  let c = 0xffffffff;
  for (const b of bytes) c = table[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

/** A ZIP without compression. entries: [{path, data}]. */
export function zip(entries) {
  const parts = [], directory = [];
  let offset = 0;
  const record = (length, fields) => {
    const view = new DataView(new ArrayBuffer(length));
    for (const [at, size, value] of fields) size === 2 ? view.setUint16(at, value, true) : view.setUint32(at, value, true);
    return new Uint8Array(view.buffer);
  };
  const DATE = (2026 - 1980) << 9 | 1 << 5 | 1;
  for (const { path, data } of entries) {
    const name = new TextEncoder().encode(path), crc = crc32(data), size = data.length;
    const local = record(30, [[0, 4, 0x04034b50], [4, 2, 20], [12, 2, DATE], [14, 4, crc], [18, 4, size],
      [22, 4, size], [26, 2, name.length]]);
    directory.push(record(46, [[0, 4, 0x02014b50], [4, 2, 20], [6, 2, 20], [14, 2, DATE], [16, 4, crc],
      [20, 4, size], [24, 4, size], [28, 2, name.length], [42, 4, offset]]), name);
    parts.push(local, name, data);
    offset += local.length + name.length + size;
  }
  const length = directory.reduce((n, p) => n + p.length, 0);
  const end = record(22, [[0, 4, 0x06054b50], [8, 2, entries.length], [10, 2, entries.length],
    [12, 4, length], [16, 4, offset]]);
  const all = [...parts, ...directory, end];
  const out = new Uint8Array(all.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const part of all) { out.set(part, at); at += part.length; }
  return out;
}

async function get(url) {
  const response = await fetch(url, { cache: 'no-cache' });
  if (!response.ok) throw new Error(`Could not download ${url}. Check your connection and try again.`);
  return response;
}

async function start() {
  const manifest = await (await get('manifest.json')).json();
  document.querySelector('#source').href = `https://github.com/ValadAmoleo/Amoleo-OS/tree/${manifest.commit}`;
  document.querySelector('#version').textContent = manifest.commit.slice(0, 7) + (manifest.modified ? ' (test build)' : '');
  for (const section of document.querySelectorAll('[data-cart]')) {
    const name = section.dataset.cart, cart = manifest.carts[name];
    const input = section.querySelector('input'), status = section.querySelector('[role=status]');
    const link = section.querySelector('a.download');
    input.disabled = false;
    input.addEventListener('change', async () => {
      const file = input.files[0];
      if (link.href) URL.revokeObjectURL(link.href);
      link.hidden = true;
      status.className = '';
      if (!file) { status.textContent = ''; return; }
      status.textContent = 'Patching...';
      try {
        if (file.size > 4 << 20) throw new Error(`That file is too big to be ${cart.input.name}.`);
        const stock = new Uint8Array(await file.arrayBuffer());
        const entries = [{ path: cart.path, data: await patchMenu(cart, stock) }, ...await madeFiles(cart, stock)];
        for (const extra of cart.files) {
          const data = new Uint8Array(await (await get(extra.url)).arrayBuffer());
          if (await sha256(data) !== extra.sha256) throw new Error('A download was incomplete. Reload and try again.');
          entries.push({ path: extra.path, data });
        }
        link.href = URL.createObjectURL(new Blob([zip(entries)], { type: 'application/zip' }));
        link.download = `amoleo-os-${name}.zip`;
        link.hidden = false;
        status.className = 'ok';
        status.textContent = 'Patched. Download the ZIP, then copy its folder onto your card.';
      } catch (error) {
        status.className = 'bad';
        status.textContent = error.message;
      }
    });
  }
}

if (typeof document !== 'undefined') start().catch(error => {
  const problem = document.querySelector('#problem');
  problem.textContent = `The patcher could not start: ${error.message}`;
  problem.hidden = false;
});
