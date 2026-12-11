"""Shared helpers: reading config.json, MRG containers and text encoding."""
import json, os, struct

HERE = os.path.dirname(os.path.abspath(__file__))


def num(v):
    """'0x1f' or 31 -> 31."""
    return int(v, 0) if isinstance(v, str) else v


def load_config(path=None):
    with open(path or os.path.join(HERE, 'config.json'), encoding='utf-8') as f:
        return json.load(f)


def char_table(cfg):
    """Character -> byte (hex) for characters that don't exist in half-width Shift-JIS.
    Each accented letter takes over the glyph of an ASCII symbol the game doesn't use (see font.py)."""
    f = cfg['font']
    t = {ch: '%02x' % ord(a) for ch, a in f['map'].items()}
    t['…'] = '%02x' % ord(f['ellipsis'])
    return t


def encode(text, table):
    """Text -> game bytes: the custom table first, otherwise Shift-JIS (cp932)."""
    out = bytearray()
    for ch in text:
        out += bytes.fromhex(table[ch]) if ch in table else ch.encode('cp932')
    return bytes(out)


def read_mrg(d, base, end):
    """MRG = [n][off_0..off_n-1] and, before each entry, a u32 with its real size.
    Returns (chunks, offset of the first entry, sizes). Chunk k runs from its offset to the
    size u32 of the next entry (padding included)."""
    n = struct.unpack_from('<I', d, base)[0]
    offs = list(struct.unpack_from('<%dI' % n, d, base + 4))
    chunks = []
    for k, o in enumerate(offs):
        e = offs[k + 1] - 4 if k + 1 < n else end - base
        chunks.append(d[base + o:base + e])
    sizes = [struct.unpack_from('<I', d, base + o - 4)[0] for o in offs]
    return chunks, offs[0], sizes


def write_mrg(chunks, sizes=None):
    """Builds an MRG. Without 'sizes', each entry is aligned to 4 bytes and its size is its length."""
    n = len(chunks); out = bytearray(4 + 4 * n); offs = []
    for k, e in enumerate(chunks):
        out += struct.pack('<I', sizes[k] if sizes else len(e)); offs.append(len(out)); out += e
        if sizes is None: out += b'\0' * (-len(out) % 4)
    struct.pack_into('<I%dI' % n, out, 0, n, *offs)
    return bytes(out)
