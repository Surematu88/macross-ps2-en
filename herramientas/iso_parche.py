#!/usr/bin/env python3
"""Genera el ISO parcheado a partir del original, sin reconstruirlo.

Uso: python3 iso_parche.py <iso_original> <iso_salida> <dir_parcheado>
  <dir_parcheado>/JPN/<ARCHIVO>  -> reemplaza ese archivo dentro de JPN.CVM (igual BIN/ -> BIN.CVM)
  <dir_parcheado>/<ARCHIVO>      -> reemplaza ese archivo de la raíz del ISO (p. ej. SLPM_654.05)

Dentro del CVM (cabecera CRI de 0x1800 bytes + ISO9660): si el archivo nuevo cabe en sus sectores se
escribe en su sitio; si no, se agrega al final de la imagen y se actualizan el registro de directorio,
el tamaño del volumen y los tamaños de la cabecera CVM. Si el CVM crece más que su hueco en el ISO,
se mueve al final del ISO (se actualiza su registro y el tamaño del volumen).
"""
import os, shutil, struct, sys

SECT = 2048
CVM_HDR = 0x1800

def registros(img, base=0):
    """Registros de la raíz: {NOMBRE: (pos_registro, lba, tam)}."""
    pvd = base + 16 * SECT
    root = img[pvd+156:pvd+156+34]
    lba, tam = struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0]
    res = {}; p = base + lba * SECT; fin = p + tam
    while p < fin:
        ln = img[p]
        if ln == 0:
            p = (p // SECT + 1) * SECT; continue
        nl = img[p+32]; nom = bytes(img[p+33:p+33+nl]).decode('ascii', 'replace').split(';')[0]
        if nom not in ('\x00', '\x01'):
            res[nom] = (p, struct.unpack_from('<I', img, p+2)[0], struct.unpack_from('<I', img, p+10)[0])
        p += ln
    return res

def set_reg(img, pos, lba, tam):
    struct.pack_into('<I', img, pos+2, lba); struct.pack_into('>I', img, pos+6, lba)
    struct.pack_into('<I', img, pos+10, tam); struct.pack_into('>I', img, pos+14, tam)

def set_vol(img, base, sectores):
    pvd = base + 16 * SECT
    struct.pack_into('<I', img, pvd+80, sectores); struct.pack_into('>I', img, pvd+84, sectores)

def get_vol(img, base):
    return struct.unpack_from('<I', img, base + 16*SECT + 80)[0]

def pad(b):
    return b + b'\0' * (-len(b) % SECT)

def parchear_imagen(img, base, nuevos, limite_lba=None):
    """Reemplaza archivos en la imagen ISO9660 que empieza en img[base:]. Devuelve la imagen."""
    regs = registros(img, base)
    lbas = sorted(set(r[1] for r in regs.values()))
    for nom, datos in nuevos.items():
        pos, lba, tam = regs[nom]
        sig = [l for l in lbas if l > lba]
        hueco = ((sig[0] if sig else get_vol(img, base)) - lba) * SECT
        if len(datos) <= hueco and not os.environ.get('FORZAR_MOVER'):
            img[base+lba*SECT:base+lba*SECT+hueco] = pad(datos).ljust(hueco, b'\0')
            set_reg(img, pos, lba, len(datos)); print('  %s: en su sitio (%d/%d bytes)' % (nom, len(datos), hueco))
        else:
            vol = get_vol(img, base); nl = vol
            img[base+nl*SECT:] = pad(datos)
            set_reg(img, pos, nl, len(datos)); set_vol(img, base, nl + len(pad(datos)) // SECT)
            print('  %s: no cabe (%d > %d), movido al final, LBA %d' % (nom, len(datos), hueco, nl))
    return img

def parchear_cvm(cvm, nuevos):
    img = bytearray(cvm)
    tam0 = len(img)
    parchear_imagen(img, CVM_HDR, nuevos)
    total = CVM_HDR + get_vol(img, CVM_HDR) * SECT
    del img[total:]
    if total != tam0:  # tamaños de la cabecera CVM (big endian)
        struct.pack_into('>I', img, 0x20, total)
        struct.pack_into('>I', img, 0x808, total - 0x80c)
        struct.pack_into('>I', img, 0x834, total - CVM_HDR)
    return bytes(img)

def main(orig, salida, dirp):
    print('copiando ISO...'); shutil.copyfile(orig, salida)
    with open(salida, 'r+b') as f:
        pvd = bytearray(f.read(17 * SECT))
        rl, rt = struct.unpack_from('<I', pvd, 16*SECT+158)[0], struct.unpack_from('<I', pvd, 16*SECT+166)[0]
        f.seek(0); cab = bytearray(f.read(rl * SECT + rt))
        regs = registros(cab)
        raiz = {}
        for n in os.listdir(dirp):
            p = os.path.join(dirp, n)
            if os.path.isfile(p): raiz[n] = open(p, 'rb').read()
        for d in sorted(os.listdir(dirp)):  # <dir>/JPN/ -> JPN.CVM, <dir>/BIN/ -> BIN.CVM...
            sub = os.path.join(dirp, d)
            if not (os.path.isdir(sub) and d + '.CVM' in regs): continue
            nuevos = {n: open(os.path.join(sub, n), 'rb').read() for n in os.listdir(sub) if os.path.isfile(os.path.join(sub, n))}
            if not nuevos: continue
            pos, lba, tam = regs[d + '.CVM']
            f.seek(lba * SECT); cvm = f.read(tam)
            print(d + '.CVM:')
            raiz[d + '.CVM'] = parchear_cvm(cvm, nuevos)
        f.seek(0, 2); fin = f.tell() // SECT
        lbas = sorted(set(r[1] for r in regs.values()))
        for nom, datos in raiz.items():
            pos, lba, tam = regs[nom]
            sig = [l for l in lbas if l > lba]
            hueco = ((sig[0] if sig else fin) - lba) * SECT
            if len(datos) <= hueco:
                f.seek(lba * SECT); f.write(pad(datos)); nl = lba
            else:
                nl = fin; f.seek(nl * SECT); f.write(pad(datos)); fin += len(pad(datos)) // SECT
            set_reg(cab, pos, nl, len(datos)); print('%s -> LBA %d (%d bytes)' % (nom, nl, len(datos)))
        set_vol(cab, 0, fin)
        f.seek(0); f.write(cab)
    print('listo:', salida)

if __name__ == '__main__':
    main(*sys.argv[1:4])
