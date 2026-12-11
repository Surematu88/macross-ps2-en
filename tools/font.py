#!/usr/bin/env python3
"""Text font (CRSDAT.MRG, font fsi4ha22e.fnt): accented letters and proportional advance.

The font is 20x20 px, 4 bits per pixel (low nibble first), 200 bytes per glyph, starting at
font.offset inside CRSDAT.MRG (uncompressed). Single-byte characters 0x20-0x7E use glyph
font.single_byte_glyph_base + code (half width, in the left half of the cell).

What it does:
  1. Redraws '.', ',' and the font.ellipsis symbol (three dots in one cell).
  2. Draws each letter of font.map (á, ñ, ¿...) over the glyph of the given ASCII symbol,
     from the base letter plus a mark (acute, tilde, diaeresis).
  3. Shifts every single-byte glyph to the left and computes its advance in px (widths.json),
     which exe_patch.py puts into the executable and bootdat.py uses to wrap lines.

Usage: font.py <original CRSDAT.MRG> <output CRSDAT.MRG> <output widths.json>
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_config, num

BASE = {'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u', 'ñ': 'n', 'Á': 'A', 'É': 'E', 'Í': 'I',
        'Ó': 'O', 'Ú': 'U', 'Ñ': 'N', 'ü': 'u', '¿': '?', '¡': '!', 'à': 'a', 'è': 'e', 'ò': 'o',
        'ö': 'o', 'ä': 'a', 'â': 'a', 'ê': 'e', 'ô': 'o', 'ï': 'i'}
# 3-row x 5-column marks (F = body); the dark outline is added automatically
ACUTE = ['..FF.', '.FF..', 'FF...']
GRAVE = ['.FF..', '..FF.', '...FF']
CIRCUMFLEX = ['..F..', '.F.F.', 'F...F']
TILDE = ['.FF.F', 'F.FF.', '.....']
DIAERESIS = ['FF.FF', 'FF.FF', '.....']
MARK = {'à': GRAVE, 'è': GRAVE, 'ò': GRAVE, 'â': CIRCUMFLEX, 'ê': CIRCUMFLEX, 'ô': CIRCUMFLEX,
        'ü': DIAERESIS, 'ö': DIAERESIS, 'ä': DIAERESIS, 'ï': DIAERESIS, 'ñ': TILDE, 'Ñ': TILDE}
# period and comma at the bottom of the letter (row 16), slightly apart from the previous letter
PUNCTUATION = {'.': ['....FF', '....FF'], ',': ['....FF', '....FF', '.....F', '....F.']}
ELLIPSIS = ['...FF.FF.FF', '...FF.FF.FF']


class Font:
    def __init__(self, data, cfg):
        f = cfg['font']
        self.d, self.base, self.G = data, num(f['offset']), f['bytes_per_glyph']
        self.g0 = num(f['single_byte_glyph_base'])

    def idx(self, ch): return self.g0 + ord(ch)

    def read(self, ch):
        o = self.base + self.idx(ch) * self.G; px = []
        for b in self.d[o:o + self.G]: px += [b & 15, b >> 4]
        return [px[y * 20:(y + 1) * 20] for y in range(20)]

    def write(self, ch, g):
        o = self.base + self.idx(ch) * self.G
        flat = [v for row in g for v in row]
        self.d[o:o + self.G] = bytes(flat[k] | (flat[k + 1] << 4) for k in range(0, 400, 2))


def outline(g):
    """Dark outline (4) around the body (>= 8), like the rest of the font."""
    out = [row[:] for row in g]
    for y in range(20):
        for x in range(20):
            if g[y][x] == 0 and any(0 <= y + dy < 20 and 0 <= x + dx < 20 and g[y + dy][x + dx] >= 8
                                    for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                out[y][x] = 4
    return out


def body_cols(g):
    cols = [x for x in range(20) if any(g[y][x] >= 8 for y in range(20))]
    return min(cols), max(cols)


def put_mark(g, mark, y0):
    x0, x1 = body_cols(g); cx = (x0 + x1 + 1) // 2 - 2
    for dy, row in enumerate(mark):
        for dx, c in enumerate(row):
            if c == 'F': g[y0 + dy][cx + dx] = 15


def shrink_vertical(g, height):
    """Shrinks the letter to 'height' rows, bottom-aligned (so the mark fits on capitals)."""
    out = [[0] * 20 for _ in range(20)]
    for y in range(height):
        sy0 = y * 20 / height; sy1 = (y + 1) * 20 / height
        for x in range(20):
            out[20 - height + y][x] = max(g[min(19, int(sy))][x] for sy in (sy0, (sy0 + sy1) / 2))
    return out


def create(fo, ch):
    b = BASE[ch]
    g = [[v if v >= 8 else 0 for v in row] for row in fo.read(b)]  # body only
    if ch in '¿¡':  # inverted sign, a bit lower
        g = [row[:] for row in g[::-1]]
        x0, x1 = body_cols(g)
        g = [[row[x0 + x1 - x] if x0 <= x <= x1 else 0 for x in range(20)] for row in g]
        return outline([[0] * 20] * 2 + g[:-2])
    if b.isupper(): g = shrink_vertical(g, 16)
    if b in 'ij':  # remove the dot: first block of rows with body, followed by an empty row
        rows = [y for y in range(20) if any(v >= 8 for v in g[y])]
        y = rows[0]
        while y < 20 and any(v >= 8 for v in g[y]): y += 1
        if y < 12:
            for yy in range(rows[0], y): g[yy] = [0] * 20
    put_mark(g, MARK.get(ch, ACUTE), 2 if b == 'n' else 0)
    return outline(g)


def drawing(mark):
    g = [[0] * 20 for _ in range(20)]
    for dy, row in enumerate(mark):
        for dx, c in enumerate(row):
            if c == 'F': g[16 + dy][dx] = 15
    return outline(g)


def proportional(fo, cfg):
    """Shifts each glyph 0x21-0x7E so its body starts at column 1, and returns the advances."""
    f = cfg['font']; widths = {0x20: f['space_px']}
    for c in range(0x21, 0x7f):
        g = fo.read(chr(c))
        cols = [x for x in range(20) if any(g[y][x] >= 8 for y in range(20))]
        if not cols: continue
        dx = cols[0] - 1
        fo.write(chr(c), outline([[(row[x + dx] if 0 <= x + dx < 20 else 0) for x in range(20)] for row in g]))
        widths[c] = cols[-1] - cols[0] + 1 + f['spacing_px']
    return widths


def main(src, dst, widths_js, cfg=None):
    cfg = cfg or load_config()
    fo = Font(bytearray(open(src, 'rb').read()), cfg)
    for ch, m in PUNCTUATION.items(): fo.write(ch, drawing(m))
    fo.write(cfg['font']['ellipsis'], drawing(ELLIPSIS))
    for ch, a in cfg['font']['map'].items():
        if ch not in BASE: sys.exit("font.py can't draw %r: add it to BASE/MARK" % ch)
        fo.write(a, create(fo, ch))
    widths = proportional(fo, cfg)
    json.dump(widths, open(widths_js, 'w'))
    open(dst, 'wb').write(fo.d)
    print('font: %d new letters, advances in %s' % (len(cfg['font']['map']), widths_js))


if __name__ == '__main__':
    if len(sys.argv) < 4: sys.exit(__doc__)
    main(*sys.argv[1:4])
