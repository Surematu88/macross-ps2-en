#!/usr/bin/env python3
"""Extrae y reinserta las imágenes TIM2 de los .CMP del juego (texturas con rótulos).

  graficos.py extraer <archivo.CMP> <carpeta>
      Guarda cada TIM2 de 4/8 bpp como <carpeta>/<desplazamiento hex>.png (RGBA, ya sin swizzle).
  graficos.py insertar <archivo.CMP original> <carpeta con PNG editados> <archivo.CMP salida>
      Reemplaza las TIM2 cuyos PNG estén en la carpeta. Cada píxel se ajusta al color más cercano de
      la paleta original (la paleta no cambia), se vuelve a aplicar el swizzle y se recomprime.

Las de 4 bpp vienen subidas como CT32 con un ancho que depende de la imagen (256x256 -> 128,
256x64 -> 32...): se prueba cada ancho y se queda el que da la imagen más "lisa". Las de 8 bpp van
en orden lineal.
"""
import os, re, struct, sys
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cricmp, tim2

def tims(d):
    for m in re.finditer(b'TIM2', d):
        o = m.start()
        try: im, inf = tim2.leer(d, o)[0]
        except Exception: continue
        if inf['itype'] in (4, 5): yield o, inf

def _mapa(n_words, W32):
    """Palabra i del archivo (CT32 de ancho W32) -> palabra de memoria GS."""
    pp = max(1, W32 // 64)
    return [((cy//32)*pp + cx//64)*2048 + tim2.BLK32[(cy%32)//8][(cx%64)//8]*64 + tim2.COL32[cy%8][cx%8]
            for cy, cx in (divmod(i, W32) for i in range(n_words))]

def _lectura(w, h):
    tbw = max(2, w // 64)
    return [tim2._addr4(x, y, tbw) for y in range(h) for x in range(w)]

def des4(pix, w, h, W32):
    if W32 == 0: return bytes(x for b in pix[:w*h//2] for x in (b & 15, b >> 4))
    mem = bytearray(max(len(pix), 16384) * 4)
    for i, a in enumerate(_mapa(len(pix)//4, W32)): mem[a*4:a*4+4] = pix[i*4:i*4+4]
    return bytes((mem[n >> 1] >> 4) if n & 1 else (mem[n >> 1] & 15) for n in _lectura(w, h))

def enc4(idx, w, h, W32, size):
    if W32 == 0:
        b = bytes(idx[i] | idx[i+1] << 4 for i in range(0, len(idx), 2)); return b + bytes(size - len(b))
    mem = bytearray(max(size, 16384) * 4)
    for n, v in zip(_lectura(w, h), idx):
        mem[n >> 1] = (mem[n >> 1] & 0x0f) | (v << 4) if n & 1 else (mem[n >> 1] & 0xf0) | v
    out = bytearray(size)
    for i, a in enumerate(_mapa(size//4, W32)): out[i*4:i*4+4] = mem[a*4:a*4+4]
    return bytes(out)

def lisura(idx, w):
    return sum(idx[i] == idx[i+1] for i in range(0, len(idx)-1) if (i+1) % w)

def ancho32(pix, w, h):
    """Ancho CT32 con el que se subió: el que cubre justo las palabras que lee el PSMT4 w x h."""
    if w < 128 and h < 128: return 0  # chicas: sin swizzle
    tocadas = set(n >> 3 for n in _lectura(w, h)); nw = len(pix) // 4
    for W in [(w // 128) * 64] + [8, 16, 32, 64, 128, 256, 512]:  # primero el ancho habitual (w/2)
        if W and nw % W == 0 and set(_mapa(nw, W)) == tocadas: return W
    cands = [0] + [W for W in (32, 64, 128, 256) if nw % W == 0]
    return max(cands, key=lambda W: lisura(des4(pix, w, h, W), w))

def _mapa8(w, h):
    """Posición en el archivo de cada píxel (orden de lectura) de una 8 bpp con swizzle."""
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
    """¿La 8 bpp tiene swizzle? Se elige la lectura más lisa."""
    if w < 16 or h < 16: return False
    m = _mapa8(w, h)
    return lisura(bytes(pix[i] for i in m), w) > lisura(pix[:w*h], w)

def indices(d, inf, W32=None):
    p, w, h = inf['pos'], inf['w'], inf['h']
    pix = d[p+inf['hsz']:p+inf['hsz']+inf['isz']]
    if inf['itype'] == 4:
        if W32 is None: W32 = ancho32(pix, w, h)
        return des4(pix, w, h, W32), W32
    if swz8(pix, w, h): return bytes(pix[i] for i in _mapa8(w, h)), 'swz'
    return pix[:w*h], None

def paleta(d, inf):
    p = inf['pos'] + inf['hsz'] + inf['isz']
    return tim2._clut(d[p:p+inf['csz']], inf['ncol'], inf['ctype'])

def extraer(cmp, carpeta):
    d = cricmp.descomprimir(open(cmp, 'rb').read())[0]
    os.makedirs(carpeta, exist_ok=True)
    for o, inf in tims(d):
        pal = paleta(d, inf); idx, W32 = indices(d, inf)
        im = Image.new('RGBA', (inf['w'], inf['h'])); im.putdata([pal[i] for i in idx[:inf['w']*inf['h']]])
        im.save('%s/%x.png' % (carpeta, o))
        print('%x %dx%d %dbpp W32=%s' % (o, inf['w'], inf['h'], 4 if inf['itype'] == 4 else 8, W32))

def cercano(pal, cache, c):
    if c not in cache:
        r, g, b, a = c
        cache[c] = min(range(len(pal)), key=lambda i: (pal[i][0]-r)**2 + (pal[i][1]-g)**2 + (pal[i][2]-b)**2 + 2*(pal[i][3]-a)**2)
    return cache[c]

def insertar(cmp, carpeta, salida):
    d = bytearray(cricmp.descomprimir(open(cmp, 'rb').read())[0])
    n = 0
    for o, inf in list(tims(bytes(d))):
        f = '%s/%x.png' % (carpeta, o)
        if not os.path.exists(f): continue
        w, h = inf['w'], inf['h']
        im = Image.open(f).convert('RGBA'); assert im.size == (w, h), f
        pal = paleta(d, inf); cache = {}
        idx = bytes(cercano(pal, cache, c) for c in im.getdata())
        p = inf['pos'] + inf['hsz']
        if inf['itype'] == 4:
            W32 = ancho32(bytes(d[p:p+inf['isz']]), w, h)
            nuevo = enc4(idx, w, h, W32, inf['isz'])
        elif swz8(bytes(d[p:p+inf['isz']]), w, h):
            nuevo = bytearray(d[p:p+inf['isz']])
            for k, i in enumerate(_mapa8(w, h)): nuevo[i] = idx[k]
            nuevo = bytes(nuevo)
        else:
            nuevo = idx + bytes(inf['isz'] - len(idx))
        d[p:p+inf['isz']] = nuevo; n += 1
    c = cricmp.comprimir(bytes(d))
    open(salida, 'wb').write(c)
    print('%s: %d imágenes, %d bytes' % (os.path.basename(salida), n, len(c)))

if __name__ == '__main__':
    {'extraer': extraer, 'insertar': insertar}[sys.argv[1]](*sys.argv[2:])
