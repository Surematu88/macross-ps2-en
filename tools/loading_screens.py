#!/usr/bin/env python3
"""Reinserts the loading screens (LOAD_xx.CMP in BIN.CVM) from PNG files.

  loading_screens.py <original BIN folder> <folder with LOAD_xx.png> <output folder>

  Example: loading_screens.py work/original/BIN ../art/loading_screens work/patched/BIN

Each LOAD_xx.CMP is a 512x512 8-bit texture; the image takes rows 28-419 (512x392) and the game
shows it full screen. The PNG can be any 4:3 size: it is scaled to 512x392 and placed in those rows
(the rest of the texture stays as in the original), a new 256-color palette is built and
<output>/LOAD_xx.CMP is written. Next to each .CMP it leaves LOAD_xx_preview.png, showing how it
looks with the reduced palette. Requires Pillow with libimagequant support.
"""
import os, sys, glob
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cricmp, graphics as G

Y0, Y1 = 28, 420


def process(png, BIN, OUT):
    n = os.path.basename(png)[:-4]
    d = bytearray(cricmp.decompress(open('%s/%s.CMP' % (BIN, n), 'rb').read())[0])
    (o, inf), = list(G.tims(bytes(d)))
    w, h = inf['w'], inf['h']
    pal = G.palette(d, inf); idx, _ = G.indices(d, inf)
    base = Image.new('RGBA', (w, h)); base.putdata([pal[i] for i in idx[:w * h]])
    new = Image.open(png).convert('RGB').resize((w, Y1 - Y0), Image.LANCZOS)
    base.paste(new.convert('RGBA'), (0, Y0))
    # libimagequant (on RGBA) gives ~3 dB more than FASTOCTREE: less banding in gradients and skies
    q = base.convert('RGBA').quantize(256, method=Image.Quantize.LIBIMAGEQUANT, dither=Image.Dither.FLOYDSTEINBERG)
    qp = q.getpalette(rawmode='RGBA')[:256 * 4]
    qp += [0] * (1024 - len(qp))
    cols = [tuple(qp[i * 4:i * 4 + 4]) for i in range(256)]
    assert inf['ctype'] & 0x1f == 3 and inf['ncol'] == 256 and not (inf['ctype'] & 0x80)
    p = inf['pos'] + inf['hsz'] + inf['isz']
    for i, (r, g, b, a) in enumerate(cols):  # CSM1: the block swap is its own inverse
        j = (i & 0xe7) | ((i & 0x08) << 1) | ((i & 0x10) >> 1)
        d[p + j * 4:p + j * 4 + 4] = bytes((r, g, b, min(128, (a + 1) // 2)))
    ni = bytes(q.getdata())
    p = inf['pos'] + inf['hsz']
    if G.swz8(bytes(d[p:p + inf['isz']]), w, h):
        for k, i in enumerate(G._map8(w, h)): d[p + i] = ni[k]
    else:
        d[p:p + w * h] = ni
    os.makedirs(OUT, exist_ok=True)
    open('%s/%s.CMP' % (OUT, n), 'wb').write(cricmp.compress(bytes(d)))
    q.convert('RGB').save('%s/%s_preview.png' % (OUT, n))
    return n


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    bin_, src, out = sys.argv[1:]
    for f in sorted(glob.glob(os.path.join(src, 'LOAD_*.png'))):
        print('loading screen:', process(f, bin_, out))
