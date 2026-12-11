#!/usr/bin/env python3
"""Reinserta las pantallas de carga (LOAD_xx.CMP de BIN.CVM) desde PNG.

  cargas.py <carpeta BIN original> <carpeta con LOAD_xx.png> <carpeta de salida>

  Ejemplo: cargas.py trabajo/original/BIN ../arte/pantallas_carga trabajo/parcheado/BIN

Cada LOAD_xx.CMP es una textura 512x512 de 8 bits; la imagen ocupa las filas 28-419 (512x392) y el
juego la muestra a pantalla completa. El PNG puede ser de cualquier tamaño 4:3 (las de la v1.0 son
1448x1086): se escala a 512x392, se pone en esas filas (el resto de la textura queda como en el
original), se arma una paleta nueva de 256 colores y se escribe <salida>/LOAD_xx.CMP.
Junto a cada .CMP deja LOAD_xx_vista.png, que muestra cómo queda con la paleta reducida.
Requiere Pillow con soporte de libimagequant.

The PNG can be any 4:3 size. It is scaled to 512x392 into rows 28-419 of the 512x512 8 bpp
texture with a new 256-color palette. Output: <output>/LOAD_xx.CMP (+ LOAD_xx_vista.png preview).
"""
import os, sys, glob
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cricmp, graficos as G

Y0, Y1 = 28, 420


def procesar(png, BIN, SAL):
    n = os.path.basename(png)[:-4]
    d = bytearray(cricmp.descomprimir(open('%s/%s.CMP' % (BIN, n), 'rb').read())[0])
    (o, inf), = list(G.tims(bytes(d)))
    w, h = inf['w'], inf['h']
    pal = G.paleta(d, inf); idx, _ = G.indices(d, inf)
    base = Image.new('RGBA', (w, h)); base.putdata([pal[i] for i in idx[:w * h]])
    nueva = Image.open(png).convert('RGB').resize((w, Y1 - Y0), Image.LANCZOS)
    base.paste(nueva.convert('RGBA'), (0, Y0))
    # libimagequant (sobre RGBA) da ~3 dB más que FASTOCTREE: menos bandas en degradados y cielos
    q = base.convert('RGBA').quantize(256, method=Image.Quantize.LIBIMAGEQUANT, dither=Image.Dither.FLOYDSTEINBERG)
    qp = q.getpalette(rawmode='RGBA')[:256 * 4]
    qp += [0] * (1024 - len(qp))
    cols = [tuple(qp[i * 4:i * 4 + 4]) for i in range(256)]
    assert inf['ctype'] & 0x1f == 3 and inf['ncol'] == 256 and not (inf['ctype'] & 0x80)
    p = inf['pos'] + inf['hsz'] + inf['isz']
    for i, (r, g, b, a) in enumerate(cols):  # CSM1: el intercambio de bloques es su propia inversa
        j = (i & 0xe7) | ((i & 0x08) << 1) | ((i & 0x10) >> 1)
        d[p + j * 4:p + j * 4 + 4] = bytes((r, g, b, min(128, (a + 1) // 2)))
    ni = bytes(q.getdata())
    p = inf['pos'] + inf['hsz']
    if G.swz8(bytes(d[p:p + inf['isz']]), w, h):
        for k, i in enumerate(G._mapa8(w, h)): d[p + i] = ni[k]
    else:
        d[p:p + w * h] = ni
    os.makedirs(SAL, exist_ok=True)
    open('%s/%s.CMP' % (SAL, n), 'wb').write(cricmp.comprimir(bytes(d)))
    q.convert('RGB').save('%s/%s_vista.png' % (SAL, n))
    return n


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    bin_, ent, sal = sys.argv[1:]
    for f in sorted(glob.glob(os.path.join(ent, 'LOAD_*.png'))):
        print('carga:', procesar(f, bin_, sal))
