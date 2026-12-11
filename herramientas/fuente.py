#!/usr/bin/env python3
"""Fuente del texto (CRSDAT.MRG, fuente fsi4ha22e.fnt): letras acentuadas y avance proporcional.

La fuente es de 20x20 px, 4 bits por píxel (nibble bajo primero), 200 bytes por glifo, desde
fuente.offset dentro de CRSDAT.MRG (sin comprimir). Los caracteres de un byte 0x20-0x7E usan el
glifo fuente.glifo_base_un_byte + código (medio ancho, en la mitad izquierda de la celda).

Qué hace:
  1. Redibuja '.', ',' y el símbolo de fuente.puntos_suspensivos (tres puntos en una celda).
  2. Dibuja cada letra de fuente.mapa (á, ñ, ¿...) sobre el glifo del símbolo ASCII indicado,
     a partir de la letra base y una marca (tilde, virgulilla, diéresis).
  3. Corre todos los glifos de un byte a la izquierda y calcula su avance en px (anchos.json),
     que parche_exe.py mete en el ejecutable y bootdat.py usa para cortar renglones.

Uso: fuente.py <CRSDAT.MRG original> <CRSDAT.MRG salida> <anchos.json salida>
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import cargar_config, num

BASE = {'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u', 'ñ': 'n', 'Á': 'A', 'É': 'E', 'Í': 'I',
        'Ó': 'O', 'Ú': 'U', 'Ñ': 'N', 'ü': 'u', '¿': '?', '¡': '!', 'à': 'a', 'è': 'e', 'ò': 'o',
        'ö': 'o', 'ä': 'a', 'â': 'a', 'ê': 'e', 'ô': 'o', 'ï': 'i'}
# marcas de 3 filas x 5 columnas (F = cuerpo); el contorno oscuro se agrega solo
AGUDO = ['..FF.', '.FF..', 'FF...']
GRAVE = ['.FF..', '..FF.', '...FF']
CIRCUNFLEJO = ['..F..', '.F.F.', 'F...F']
TILDE = ['.FF.F', 'F.FF.', '.....']
DIERESIS = ['FF.FF', 'FF.FF', '.....']
MARCA = {'à': GRAVE, 'è': GRAVE, 'ò': GRAVE, 'â': CIRCUNFLEJO, 'ê': CIRCUNFLEJO, 'ô': CIRCUNFLEJO,
         'ü': DIERESIS, 'ö': DIERESIS, 'ä': DIERESIS, 'ï': DIERESIS, 'ñ': TILDE, 'Ñ': TILDE}
# punto y coma al pie de la letra (fila 16), algo separados de la letra anterior
PUNTUACION = {'.': ['....FF', '....FF'], ',': ['....FF', '....FF', '.....F', '....F.']}
SUSPENSIVOS = ['...FF.FF.FF', '...FF.FF.FF']


class Fuente:
    def __init__(self, datos, cfg):
        f = cfg['fuente']
        self.d, self.base, self.G = datos, num(f['offset']), f['bytes_por_glifo']
        self.g0 = num(f['glifo_base_un_byte'])

    def idx(self, ch): return self.g0 + ord(ch)

    def leer(self, ch):
        o = self.base + self.idx(ch) * self.G; px = []
        for b in self.d[o:o + self.G]: px += [b & 15, b >> 4]
        return [px[y * 20:(y + 1) * 20] for y in range(20)]

    def escribir(self, ch, g):
        o = self.base + self.idx(ch) * self.G
        flat = [v for fila in g for v in fila]
        self.d[o:o + self.G] = bytes(flat[k] | (flat[k + 1] << 4) for k in range(0, 400, 2))


def contorno(g):
    """Contorno oscuro (4) alrededor del cuerpo (>= 8), como el resto de la fuente."""
    out = [fila[:] for fila in g]
    for y in range(20):
        for x in range(20):
            if g[y][x] == 0 and any(0 <= y + dy < 20 and 0 <= x + dx < 20 and g[y + dy][x + dx] >= 8
                                    for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                out[y][x] = 4
    return out


def cuerpo_cols(g):
    cols = [x for x in range(20) if any(g[y][x] >= 8 for y in range(20))]
    return min(cols), max(cols)


def poner_marca(g, marca, y0):
    x0, x1 = cuerpo_cols(g); cx = (x0 + x1 + 1) // 2 - 2
    for dy, fila in enumerate(marca):
        for dx, c in enumerate(fila):
            if c == 'F': g[y0 + dy][cx + dx] = 15


def achicar_vertical(g, alto):
    """Reduce la letra a 'alto' filas, alineada abajo (para que quepa la marca en las mayúsculas)."""
    out = [[0] * 20 for _ in range(20)]
    for y in range(alto):
        sy0 = y * 20 / alto; sy1 = (y + 1) * 20 / alto
        for x in range(20):
            out[20 - alto + y][x] = max(g[min(19, int(sy))][x] for sy in (sy0, (sy0 + sy1) / 2))
    return out


def crear(fu, ch):
    b = BASE[ch]
    g = [[v if v >= 8 else 0 for v in fila] for fila in fu.leer(b)]  # solo el cuerpo
    if ch in '¿¡':  # signo invertido y un poco más abajo
        g = [fila[:] for fila in g[::-1]]
        x0, x1 = cuerpo_cols(g)
        g = [[fila[x0 + x1 - x] if x0 <= x <= x1 else 0 for x in range(20)] for fila in g]
        return contorno([[0] * 20] * 2 + g[:-2])
    if b.isupper(): g = achicar_vertical(g, 16)
    if b in 'ij':  # quitar el punto: primer bloque de filas con cuerpo, separado por una fila vacía
        filas = [y for y in range(20) if any(v >= 8 for v in g[y])]
        y = filas[0]
        while y < 20 and any(v >= 8 for v in g[y]): y += 1
        if y < 12:
            for yy in range(filas[0], y): g[yy] = [0] * 20
    poner_marca(g, MARCA.get(ch, AGUDO), 2 if b == 'n' else 0)
    return contorno(g)


def dibujo(marca):
    g = [[0] * 20 for _ in range(20)]
    for dy, fila in enumerate(marca):
        for dx, c in enumerate(fila):
            if c == 'F': g[16 + dy][dx] = 15
    return contorno(g)


def proporcional(fu, cfg):
    """Corre cada glifo 0x21-0x7E para que el cuerpo empiece en la columna 1 y devuelve los avances."""
    f = cfg['fuente']; anchos = {0x20: f['espacio_px']}
    for c in range(0x21, 0x7f):
        g = fu.leer(chr(c))
        cols = [x for x in range(20) if any(g[y][x] >= 8 for y in range(20))]
        if not cols: continue
        dx = cols[0] - 1
        fu.escribir(chr(c), contorno([[(fila[x + dx] if 0 <= x + dx < 20 else 0) for x in range(20)] for fila in g]))
        anchos[c] = cols[-1] - cols[0] + 1 + f['separacion_px']
    return anchos


def main(src, dst, anchos_js, cfg=None):
    cfg = cfg or cargar_config()
    fu = Fuente(bytearray(open(src, 'rb').read()), cfg)
    for ch, m in PUNTUACION.items(): fu.escribir(ch, dibujo(m))
    fu.escribir(cfg['fuente']['puntos_suspensivos'], dibujo(SUSPENSIVOS))
    for ch, a in cfg['fuente']['mapa'].items():
        if ch not in BASE: sys.exit('fuente.py no sabe dibujar %r: agrégalo a BASE/MARCA' % ch)
        fu.escribir(a, crear(fu, ch))
    anchos = proporcional(fu, cfg)
    json.dump(anchos, open(anchos_js, 'w'))
    open(dst, 'wb').write(fu.d)
    print('fuente: %d letras nuevas, avances en %s' % (len(cfg['fuente']['mapa']), anchos_js))


if __name__ == '__main__':
    if len(sys.argv) < 4: sys.exit(__doc__)
    main(*sys.argv[1:4])
