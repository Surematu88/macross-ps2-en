#!/usr/bin/env python3
"""Extracts and reinserts the TIM2 images inside the game's .CMP files (textures with labels).

  graphics.py extract <file.CMP> <folder>
      Saves each 4/8 bpp TIM2 as <folder>/<hex offset>.png (RGBA, already unswizzled).
  graphics.py insert <original file.CMP> <folder with edited PNGs> <output file.CMP>
      Replaces the TIM2 images whose PNG is in the folder. Each pixel is matched to the closest color
      of the original palette (the palette doesn't change), swizzled again and recompressed.

4 bpp images are uploaded as CT32 with a width that depends on the image (256x256 -> 128,
256x64 -> 32...): each width is tried and the one giving the "smoothest" image wins. 8 bpp images
are either linear or swizzled.
"""
import os, re, struct, sys
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cricmp, tim2

def tims(d):
    for m in re.finditer(b'TIM2', d):
        o = m.start()
        try: im, inf = tim2.read(d, o)[0]
        except Exception: continue
        if inf['itype'] in (4, 5): yield o, inf

def _map(n_words, W32):
    """File word i (CT32 of width W32) -> GS memory word."""
    pp = max(1, W32 // 64)
    return [((cy//32)*pp + cx//64)*2048 + tim2.BLK32[(cy%32)//8][(cx%64)//8]*64 + tim2.COL32[cy%8][cx%8]
            for cy, cx in (divmod(i, W32) for i in range(n_words))]

def _reading(w, h):
    tbw = max(2, w // 64)
    return [tim2._addr4(x, y, tbw) for y in range(h) for x in range(w)]

def dec4(pix, w, h, W32):
    if W32 == 0: return bytes(x for b in pix[:w*h//2] for x in (b & 15, b >> 4))
    mem = bytearray(max(len(pix), 16384) * 4)
    for i, a in enumerate(_map(len(pix)//4, W32)): mem[a*4:a*4+4] = pix[i*4:i*4+4]
    return bytes((mem[n >> 1] >> 4) if n & 1 else (mem[n >> 1] & 15) for n in _reading(w, h))

def enc4(idx, w, h, W32, size):
    if W32 == 0:
        b = bytes(idx[i] | idx[i+1] << 4 for i in range(0, len(idx), 2)); return b + bytes(size - len(b))
    mem = bytearray(max(size, 16384) * 4)
    for n, v in zip(_reading(w, h), idx):
        mem[n >> 1] = (mem[n >> 1] & 0x0f) | (v << 4) if n & 1 else (mem[n >> 1] & 0xf0) | v
    out = bytearray(size)
    for i, a in enumerate(_map(size//4, W32)): out[i*4:i*4+4] = mem[a*4:a*4+4]
    return bytes(out)

def smoothness(idx, w):
    return sum(idx[i] == idx[i+1] for i in range(0, len(idx)-1) if (i+1) % w)

def width32(pix, w, h):
    """CT32 width it was uploaded with: the one that covers exactly the words a w x h PSMT4 reads."""
    if w < 128 and h < 128: return 0  # small ones: no swizzle
    touched = set(n >> 3 for n in _reading(w, h)); nw = len(pix) // 4
    for W in [(w // 128) * 64] + [8, 16, 32, 64, 128, 256, 512]:  # the usual width (w/2) first
        if W and nw % W == 0 and set(_map(nw, W)) == touched: return W
    cands = [0] + [W for W in (32, 64, 128, 256) if nw % W == 0]
    return max(cands, key=lambda W: smoothness(dec4(pix, w, h, W), w))

def _map8(w, h):
    """File position of each pixel (reading order) of a swizzled 8 bpp image."""
    out = []
    for y in range(h):
        for x in range(w):
            bl = (y & ~0xf)*w + (x & ~0xf)*2
            sw = (((y+2) >> 2) & 1)*4
            py = (((y & ~3) >> 1) + (y & 1)) & 7
            cl = py*w*2 + ((x+sw) & 7)*4
            bn = ((y >> 1) & 1) + ((x >> 2) & 2)
            out.append(bl+cl+bn)
    return out

def swz8(pix, w, h):
    """Is the 8 bpp image swizzled? The smoothest reading wins."""
    if w < 16 or h < 16: return False
    m = _map8(w, h)
    return smoothness(bytes(pix[i] for i in m), w) > smoothness(pix[:w*h], w)

def indices(d, inf, W32=None):
    p, w, h = inf['pos'], inf['w'], inf['h']
    pix = d[p+inf['hsz']:p+inf['hsz']+inf['isz']]
    if inf['itype'] == 4:
        if W32 is None: W32 = width32(pix, w, h)
        return dec4(pix, w, h, W32), W32
    if swz8(pix, w, h): return bytes(pix[i] for i in _map8(w, h)), 'swz'
    return pix[:w*h], None

def palette(d, inf):
    p = inf['pos'] + inf['hsz'] + inf['isz']
    return tim2._clut(d[p:p+inf['csz']], inf['ncol'], inf['ctype'])

def extract(cmp, folder):
    d = cricmp.decompress(open(cmp, 'rb').read())[0]
    os.makedirs(folder, exist_ok=True)
    for o, inf in tims(d):
        pal = palette(d, inf); idx, W32 = indices(d, inf)
        im = Image.new('RGBA', (inf['w'], inf['h'])); im.putdata([pal[i] for i in idx[:inf['w']*inf['h']]])
        im.save('%s/%x.png' % (folder, o))
        print('%x %dx%d %dbpp W32=%s' % (o, inf['w'], inf['h'], 4 if inf['itype'] == 4 else 8, W32))

def nearest(pal, cache, c):
    if c not in cache:
        r, g, b, a = c
        cache[c] = min(range(len(pal)), key=lambda i: (pal[i][0]-r)**2 + (pal[i][1]-g)**2 + (pal[i][2]-b)**2 + 2*(pal[i][3]-a)**2)
    return cache[c]

def insert(cmp, folder, output):
    d = bytearray(cricmp.decompress(open(cmp, 'rb').read())[0])
    n = 0
    for o, inf in list(tims(bytes(d))):
        f = '%s/%x.png' % (folder, o)
        if not os.path.exists(f): continue
        w, h = inf['w'], inf['h']
        im = Image.open(f).convert('RGBA'); assert im.size == (w, h), f
        pal = palette(d, inf); cache = {}
        idx = bytes(nearest(pal, cache, c) for c in im.getdata())
        p = inf['pos'] + inf['hsz']
        if inf['itype'] == 4:
            W32 = width32(bytes(d[p:p+inf['isz']]), w, h)
            new = enc4(idx, w, h, W32, inf['isz'])
        elif swz8(bytes(d[p:p+inf['isz']]), w, h):
            new = bytearray(d[p:p+inf['isz']])
            for k, i in enumerate(_map8(w, h)): new[i] = idx[k]
            new = bytes(new)
        else:
            new = idx + bytes(inf['isz'] - len(idx))
        d[p:p+inf['isz']] = new; n += 1
    c = cricmp.compress(bytes(d))
    open(output, 'wb').write(c)
    print('%s: %d images, %d bytes' % (os.path.basename(output), n, len(c)))

if __name__ == '__main__':
    if len(sys.argv) < 4 or sys.argv[1] not in ('extract', 'insert'): sys.exit(__doc__)
    {'extract': extract, 'insert': insert}[sys.argv[1]](*sys.argv[2:])
