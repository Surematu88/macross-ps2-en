#!/usr/bin/env python3
"""Cadena completa: de la ISO japonesa original al texto editable, y de vuelta a una ISO traducida.

  traducir.py extraer  <ISO japonesa> <carpeta de trabajo> [--todo]
      Saca de tu ISO los archivos que tienen texto y genera dos planillas para traducir:
        <trabajo>/texto_bootdat.csv   diálogos, menús y misiones (BOOTDAT.CMP)
        <trabajo>/texto_exe.csv       textos del sistema guardados en el ejecutable
      Con --todo también copia todos los archivos de JPN.CVM y BIN.CVM a <trabajo>/original/
      (para buscar imágenes con graficos.py).

  traducir.py construir <ISO japonesa> <carpeta de trabajo> <ISO salida>
      Lee las planillas (columna 'traduccion'; si está vacía queda el original), arma la fuente, el
      ejecutable y BOOTDAT en <trabajo>/parcheado/ y escribe la ISO nueva. Todo lo que ya esté en
      <trabajo>/parcheado/JPN/, BIN/ o en la raíz (por ejemplo imágenes hechas con graficos.py) también
      entra en la ISO.

Parámetros: config.json (o --config <archivo>). Formato y detalles: FORMATO.md.
"""
import csv, os, shutil, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bootdat, fuente, iso_parche, parche_exe
from comun import cargar_config

SECT = iso_parche.SECT


def archivos_iso(f):
    """{NOMBRE: (lba, tamaño)} de la raíz de la ISO."""
    f.seek(0); cab = f.read(17 * SECT)
    rl, rt = struct.unpack_from('<I', cab, 16 * SECT + 158)[0], struct.unpack_from('<I', cab, 16 * SECT + 166)[0]
    f.seek(0); cab = bytearray(f.read(rl * SECT + rt))
    return {n: (l, t) for n, (p, l, t) in iso_parche.registros(cab).items()}


def leer(f, lba, tam):
    f.seek(lba * SECT); return f.read(tam)


def archivos_cvm(cvm):
    """{NOMBRE: bytes} de un .CVM (cabecera CRI de 0x1800 bytes + ISO9660 sin cifrar)."""
    b = iso_parche.CVM_HDR
    return {n: cvm[b + l * SECT:b + l * SECT + t] for n, (p, l, t) in iso_parche.registros(cvm, b).items()}


def extraer(iso, trabajo, todo=False, cfg=None):
    cfg = cfg or cargar_config()
    orig = os.path.join(trabajo, 'original'); os.makedirs(os.path.join(orig, 'JPN'), exist_ok=True)
    exe = cfg['ejecutable']['nombre']
    with open(iso, 'rb') as f:
        raiz = archivos_iso(f)
        open(os.path.join(orig, exe), 'wb').write(leer(f, *raiz[exe]))
        open(os.path.join(orig, cfg['fuente']['archivo']), 'wb').write(leer(f, *raiz[cfg['fuente']['archivo']]))
        for cvm in (['JPN', 'BIN'] if todo else ['JPN']):
            arch = archivos_cvm(leer(f, *raiz[cvm + '.CVM']))
            os.makedirs(os.path.join(orig, cvm), exist_ok=True)
            for n, d in arch.items():
                if todo or n in (cfg['bootdat']['archivo'], cfg['fuente']['archivo']):
                    open(os.path.join(orig, cvm, n), 'wb').write(d)
    bootdat.extraer(os.path.join(orig, 'JPN', cfg['bootdat']['archivo']), os.path.join(trabajo, 'texto_bootdat.csv'))
    x = parche_exe.Exe(bytearray(open(os.path.join(orig, exe), 'rb').read()), cfg)
    filas = parche_exe.leer_textos(x, cfg)
    with open(os.path.join(trabajo, 'texto_exe.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(['direccion', 'original', 'bytes_max', 'traduccion'])
        for va, s, n in filas: w.writerow([va, s, n, ''])
    print('%s: %d textos' % (os.path.join(trabajo, 'texto_exe.csv'), len(filas)))


def construir(iso, trabajo, salida, cfg=None):
    cfg = cfg or cargar_config()
    orig = os.path.join(trabajo, 'original'); par = os.path.join(trabajo, 'parcheado')
    os.makedirs(os.path.join(par, 'JPN'), exist_ok=True)
    exe, fnt, bd = cfg['ejecutable']['nombre'], cfg['fuente']['archivo'], cfg['bootdat']['archivo']
    anchos = os.path.join(trabajo, 'anchos.json')
    # 1. fuente con letras acentuadas y avances proporcionales (la misma va en la raíz y en JPN.CVM)
    fuente.main(os.path.join(orig, fnt), os.path.join(par, fnt), anchos, cfg)
    shutil.copyfile(os.path.join(par, fnt), os.path.join(par, 'JPN', fnt))
    # 2. ejecutable
    parche_exe.main(os.path.join(orig, exe), os.path.join(par, exe), os.path.join(trabajo, 'texto_exe.csv'), anchos, cfg)
    # 3. texto de BOOTDAT
    bootdat.insertar(os.path.join(orig, 'JPN', bd), os.path.join(trabajo, 'texto_bootdat.csv'),
                     os.path.join(par, 'JPN', bd), anchos, cfg)
    # 4. ISO: copia la original y reemplaza lo que haya en parcheado/
    iso_parche.main(iso, salida, par)


if __name__ == '__main__':
    a = sys.argv[1:]; cfg = None
    if '--config' in a:
        i = a.index('--config'); cfg = cargar_config(a[i + 1]); del a[i:i + 2]
    if len(a) >= 3 and a[0] == 'extraer': extraer(a[1], a[2], '--todo' in a, cfg)
    elif len(a) >= 4 and a[0] == 'construir': construir(a[1], a[2], a[3], cfg)
    else: print(__doc__)
