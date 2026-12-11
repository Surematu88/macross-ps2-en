"""Funciones comunes: lectura de config.json, contenedores MRG y codificación del texto."""
import json, os, struct

AQUI = os.path.dirname(os.path.abspath(__file__))


def num(v):
    """'0x1f' o 31 -> 31."""
    return int(v, 0) if isinstance(v, str) else v


def cargar_config(ruta=None):
    with open(ruta or os.path.join(AQUI, 'config.json'), encoding='utf-8') as f:
        return json.load(f)


def tabla_caracteres(cfg):
    """Carácter -> byte (hex) para los caracteres que no existen en Shift-JIS de medio ancho.
    Cada letra acentuada ocupa el glifo de un símbolo ASCII que el juego no usa (ver fuente.py)."""
    f = cfg['fuente']
    t = {ch: '%02x' % ord(a) for ch, a in f['mapa'].items()}
    t['…'] = '%02x' % ord(f['puntos_suspensivos'])
    return t


def codificar(texto, tabla):
    """Texto -> bytes del juego: primero la tabla propia, si no Shift-JIS (cp932)."""
    out = bytearray()
    for ch in texto:
        out += bytes.fromhex(tabla[ch]) if ch in tabla else ch.encode('cp932')
    return bytes(out)


def leer_mrg(d, base, fin):
    """MRG = [n][off_0..off_n-1] y, antes de cada entrada, un u32 con su tamaño real.
    Devuelve (tramos, offset de la primera entrada, tamaños). El tramo k va desde su offset hasta el
    u32 de tamaño de la entrada siguiente (incluye el relleno)."""
    n = struct.unpack_from('<I', d, base)[0]
    offs = list(struct.unpack_from('<%dI' % n, d, base + 4))
    tramos = []
    for k, o in enumerate(offs):
        e = offs[k + 1] - 4 if k + 1 < n else fin - base
        tramos.append(d[base + o:base + e])
    tams = [struct.unpack_from('<I', d, base + o - 4)[0] for o in offs]
    return tramos, offs[0], tams


def escribir_mrg(tramos, tams=None):
    """Arma un MRG. Sin 'tams', cada entrada se alinea a 4 bytes y su tamaño es su largo."""
    n = len(tramos); out = bytearray(4 + 4 * n); offs = []
    for k, e in enumerate(tramos):
        out += struct.pack('<I', tams[k] if tams else len(e)); offs.append(len(out)); out += e
        if tams is None: out += b'\0' * (-len(out) % 4)
    struct.pack_into('<I%dI' % n, out, 0, n, *offs)
    return bytes(out)
