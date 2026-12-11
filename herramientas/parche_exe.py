#!/usr/bin/env python3
"""Parches al ejecutable SLPM_654.05 (ELF de MIPS, little endian, con símbolos).

Direcciones: 'virtual' = dirección en memoria (la que muestra Ghidra con los símbolos);
offset en el archivo = virtual - ejecutable.direccion_carga + ejecutable.cabecera_elf
(0x100000 y 0x80 en este juego).

Qué hace (en este orden):
  1. avance(): el avance de las letras de un byte se calcula como ancho_fuente/2 = 10 px en
     createHn (0x2ff698 y 0x2ff6a0: sra v0,v1,1 / sra v0,v0,1). Se cambia por una constante
     (addiu v0,zero,N) para que entren más letras por renglón.
  2. textos(): textos del sistema guardados en el propio ELF (memory card, mando, sí/no, misiones...),
     traducidos en su sitio desde texto_exe.csv. Cada traducción debe caber en el hueco original
     (hasta el siguiente byte no nulo); si no cabe, el script avisa y se detiene. Una celda vacía deja
     el original; '<vacio>' deja el texto en blanco.
  3. proporcional(): letras de ancho variable. La tabla de avances (anchos.json, de fuente.py) va en
     ejecutable.tabla_anchos y dos desvíos saltan a código propio escrito en ejecutable.cueva_codigo
     (el inicio de ADXF_AddPartition, función que el juego nunca llama).
  4. parches_config(): los parches de config.json -> parches_exe (cada uno con su explicación y con
     los bytes originales, que se comprueban antes de escribir).

Uso: parche_exe.py <SLPM original> <SLPM salida> [texto_exe.csv] [anchos.json]
"""
import csv, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import cargar_config, codificar, num, tabla_caracteres

VACIO = '<vacio>'


class Exe:
    def __init__(self, datos, cfg):
        e = cfg['ejecutable']
        self.d, self.carga, self.cab = datos, num(e['direccion_carga']), num(e['cabecera_elf'])

    def off(self, va): return va - self.carga + self.cab

    def palabra(self, va): return struct.unpack_from('<I', self.d, self.off(va))[0]

    def poner(self, va, valor, esperado=None):
        if esperado is not None:
            assert self.palabra(va) == esperado, 'el ELF no es el original en 0x%x' % va
        struct.pack_into('<I', self.d, self.off(va), valor)


def avance(x, px):
    for va, orig in ((0x2ff698, 0x00031043), (0x2ff6a0, 0x00021043)):
        x.poner(va, 0x24020000 | px, orig)   # addiu v0,zero,px


def hueco(x, va):
    """(offset, largo disponible) del texto del ELF en la dirección virtual va."""
    o = x.off(va); fin = x.d.index(0, o)
    while x.d[fin] == 0: fin += 1
    return o, fin - o


def leer_textos(x, cfg):
    """Para extraer: [(dirección, texto original, bytes disponibles)]."""
    res = []
    for va in cfg['ejecutable']['textos']:
        o, n = hueco(x, int(va, 16))
        res.append((va, x.d[o:x.d.index(0, o)].decode('cp932'), n - 1))
    return res


def textos(x, csv_trad, cfg):
    tabla = tabla_caracteres(cfg); prohibidos = set(cfg['ejecutable'].get('textos_prohibidos', []))
    with open(csv_trad, newline='', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if not r.get('traduccion'): continue
            va = r['direccion'].lower()
            if va in prohibidos: sys.exit('no se debe traducir %s (ver FORMATO.md)' % va)
            o, n = hueco(x, int(va, 16))
            # '<vacio>' deja el texto en blanco (una celda vacía significa "dejar el original")
            t = '' if r['traduccion'].strip() == VACIO else r['traduccion'].replace('\r\n', '\n')
            b = codificar(t, tabla)
            if len(b) >= n: sys.exit('no cabe %s: %d bytes, hay %d: %r' % (va, len(b), n - 1, r['traduccion']))
            x.d[o:o + n] = b + bytes(n - len(b))


def proporcional(x, anchos_js, cfg):
    e = cfg['ejecutable']; cueva, tabla = num(e['cueva_codigo']), num(e['tabla_anchos'])
    assert x.palabra(cueva) == 0x27bdffb0, 'la cueva de código no está libre'   # addiu sp,sp,-0x50
    an = {int(k): v for k, v in json.load(open(anchos_js)).items()}
    x.d[x.off(tabla):x.off(tabla) + 256] = bytes(an.get(c, 8) for c in range(256))
    # strPrint, letra de un byte: avance = tabla[c] * escala (en vez del campo +0x1bc * escala)
    c1 = [0x9222ffff,                          # lbu   v0,-1(s1)        letra
          0x3c010024, 0x00220821, 0x9022b300,  # lui at,0x24 / addu at,at,v0 / lbu v0,-0x4d00(at) = tabla[c]
          0x44820800, 0xc64001b0, 0x46800860,  # mtc1 v0,f1 / lwc1 f0,0x1b0(s2) escala / cvt.s.w f1,f1
          0x46000802, 0x080bfc72, 0x4600b580]  # mul.s f0,f1,f0 / j 0x2ff1c8 (vuelve) / add.s f22,f22,f0
    # CRSSTR_WinPrint (idioma 0), letra de un byte: avance y ancho para el corte = tabla[c] * escala
    c2 = [0x3c010024, 0x00310821, 0x9022b300,  # lui at,0x24 / addu at,at,s1 / lbu v0,-0x4d00(at)
          0x44820000, 0xc60101b0, 0x46800020,  # mtc1 v0,f0 / lwc1 f1,0x1b0(s0) / cvt.s.w f0,f0
          0x46010002, 0x080bfa94, 0x46000546]  # mul.s f0,f0,f1 / j 0x2fea50 (vuelve) / mov.s f21,f0
    for i, w in enumerate(c1): x.poner(cueva + 4 * i, w)
    for i, w in enumerate(c2): x.poner(cueva + 0x30 + 4 * i, w)
    # desvíos: strPrint 0x2ff1b4 (lwc1 f1,0x1bc(s2) -> j cueva) y CRSSTR_WinPrint 0x2fe9a0
    for va, orig, nuevo in ((0x2ff1b4, 0xc64101bc, 0x0808ec94), (0x2ff1b8, 0xc64001b0, 0),
                            (0x2fe9a0, 0x30f100ff, 0x0808eca0), (0x2fe9a4, 0x4600bd46, 0x30f100ff)):
        x.poner(va, nuevo, orig)


def parches_config(x, cfg):
    for p in cfg.get('parches_exe', []):
        if not p.get('activo'): continue
        for c in p['cambios']:
            o = num(c['offset']); orig = bytes.fromhex(c['original']); nuevo = bytes.fromhex(c['nuevo'])
            assert x.d[o:o + len(orig)] == orig, '%s: bytes inesperados en 0x%x' % (p['nombre'], o)
            x.d[o:o + len(nuevo)] = nuevo
        print('  parche %s' % p['nombre'])


def main(src, dst, csv_trad=None, anchos_js=None, cfg=None):
    cfg = cfg or cargar_config()
    x = Exe(bytearray(open(src, 'rb').read()), cfg)
    avance(x, cfg['ejecutable']['avance_medio_ancho_px'])
    if csv_trad: textos(x, csv_trad, cfg)
    if anchos_js: proporcional(x, anchos_js, cfg)
    parches_config(x, cfg)
    open(dst, 'wb').write(x.d)


if __name__ == '__main__':
    if len(sys.argv) < 3: sys.exit(__doc__)
    main(*sys.argv[1:5])
