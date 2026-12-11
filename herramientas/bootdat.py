#!/usr/bin/env python3
"""Texto de diálogos y menús: JPN.CVM/BOOTDAT.CMP.

BOOTDAT.CMP está comprimido con CRICMP (cricmp.py). Descomprimido es un MRG (comun.leer_mrg):
  - entrada 0: otro MRG con 11 tablas de cadenas. Cada tabla = [punteros u32 relativos a la tabla]
    + cadenas Shift-JIS terminadas en 0.
  - entradas 1-5: datos que no se tocan (la 5 es la sincronía de labios por línea).
Tablas 0-4 = diálogos (cada cadena empieza con un código de 6 caracteres: prioridad, atributo de
pantalla y retrato); 5-10 = menús, títulos de misión y objetivos. Ver FORMATO.md.

Uso:
  bootdat.py extraer <BOOTDAT.CMP> <texto.csv>
  bootdat.py insertar <BOOTDAT.CMP original> <texto.csv> <BOOTDAT.CMP salida> [anchos.json]
"""
import csv, json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cricmp
from comun import cargar_config, codificar, escribir_mrg, leer_mrg, num, tabla_caracteres

DIALOGO = range(0, 5)
COLUMNAS = ['id', 'codigo', 'original', 'traduccion']
# Las sesiones informativas empiezan con fecha y hora "AAAAMMDD<hora estándar>HHMM<coma japonesa>",
# que el juego lee aparte: se conserva tal cual delante de la traducción.
FECHA = re.compile('^\\d{8}' + '\\u6a19\\u6e96\\u6642' + '\\d{4}' + '\\u3001')


def leer_tabla(t):
    n = struct.unpack_from('<I', t, 0)[0] // 4
    return [t[o:t.index(b'\0', o)] for o in struct.unpack_from('<%dI' % n, t, 0)]


def escribir_tabla(cads):
    """Punteros + cadenas sin alinear (el juego las lee byte a byte). Las cadenas repetidas, o que son
    el final de otra más larga, comparten memoria: BOOTDAT descomprimido no puede pasar de
    bootdat.limite_descomprimido (búfer fijo del juego)."""
    out = bytearray(4 * len(cads)); pos = {}
    unicas = list(dict.fromkeys(cads))
    largas = sorted(unicas, key=len, reverse=True)
    for c in unicas:
        if c in pos: continue
        if c is not cads[0]:  # la primera fija el tamaño de la cabecera: va siempre propia
            madre = next((m for m in largas if len(m) > len(c) and m.endswith(c) and m in pos), None)
            if madre is not None:
                pos[c] = pos[madre] + len(madre) - len(c); continue
        pos[c] = len(out); out += c + b'\0'
        for m in largas:  # sufijos de esta cadena que ya no necesitan sitio propio
            if len(m) < len(c) and m not in pos and c.endswith(m) and m != cads[0]:
                pos[m] = len(out) - 1 - len(m)
    for i, c in enumerate(cads):
        struct.pack_into('<I', out, 4 * i, pos[c])
    return bytes(out)


def abrir(ruta):
    raw, _ = cricmp.descomprimir(open(ruta, 'rb').read())
    top, _, tams = leer_mrg(raw, 0, len(raw))
    tablas, _, ttams = leer_mrg(top[0], 0, tams[0])
    return raw, top, tams, [t[:m] for t, m in zip(tablas, ttams)]


def extraer(ruta, csv_salida):
    _, _, _, tablas = abrir(ruta)
    filas = []
    for ti, t in enumerate(tablas):
        for i, c in enumerate(leer_tabla(t)):
            s = c.decode('cp932'); cod = ''
            if ti in DIALOGO and len(s) >= 6 and all(ch.isdigit() or ch == ' ' for ch in s[:6]):
                cod, s = s[:6], s[6:]
            filas.append({'id': '%d-%d' % (ti, i), 'codigo': cod, 'original': s, 'traduccion': ''})
    with open(csv_salida, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, COLUMNAS); w.writeheader(); w.writerows(filas)
    print('%s: %d cadenas' % (csv_salida, len(filas)))


class Medidor:
    """Ancho en píxeles de un renglón con las letras proporcionales (anchos.json de fuente.py)."""
    def __init__(self, tabla, anchos):
        self.tabla, self.anchos = tabla, anchos

    def px(self, s):
        t = 0
        for ch in s:
            if ch in self.tabla: c = int(self.tabla[ch], 16)
            elif ord(ch) < 0x80: c = ord(ch)
            else: t += 16; continue  # ancho completo
            t += self.anchos.get(c, 8)
        return t

    def envolver(self, texto, ancho, lineas, ident=''):
        """Corta por palabras (el juego corta letra a letra). 'ancho' = letras de 8 px por renglón."""
        out = []; lim = ancho * 8
        for parrafo in texto.split('\n'):
            linea = ''
            for pal in parrafo.split(' '):
                if not linea: linea = pal
                elif self.px(linea + ' ' + pal) <= lim: linea += ' ' + pal
                else: out.append(linea); linea = pal
            out.append(linea)
        if len(out) > lineas or any(self.px(l) > lim for l in out):
            print('AVISO %s no cabe (%d renglones de máx. %d): %r' % (ident, len(out), lineas, texto))
        return '\n'.join(out)


def leer_csv(ruta):
    with open(ruta, newline='', encoding='utf-8-sig') as f:
        return {r['id']: r for r in csv.DictReader(f)}


def insertar(ruta, csv_trad, salida, anchos_js=None, cfg=None):
    cfg = cfg or cargar_config(); b = cfg['bootdat']
    raw, top, tams, tablas = abrir(ruta)
    tabla = tabla_caracteres(cfg)
    anchos = {int(k): v for k, v in json.load(open(anchos_js)).items()} if anchos_js else {}
    med = Medidor(tabla, anchos)
    cajas = {int(k): v for k, v in b['cajas'].items()}
    tr = leer_csv(csv_trad)
    nuevas = []
    for ti, t in enumerate(tablas):
        cads = leer_tabla(t)
        for i in range(len(cads)):
            e = tr.get('%d-%d' % (ti, i))
            if not e or not e.get('traduccion'): continue  # sin traducir: queda el original
            es = e['traduccion'].replace('\r\n', '\n').replace('...', '…')
            if ti == 1 and b.get('radio_un_parrafo'): es = es.replace('\n', ' ')
            if ti in cajas: es = med.envolver(es, *cajas[ti], ident=e['id'])
            m = FECHA.match(e['original'])
            cod = e.get('codigo', '')
            # 3.er carácter del código = atributo de pantalla (bit 1 = mostrar texto). En la radio en
            # vuelo (tabla 1) viene en '0' (solo voz): con '1' el juego muestra la línea como subtítulo.
            if ti == 1 and b.get('activar_texto_radio') and len(cod) == 6 and cod[2] == '0':
                cod = cod[:2] + '1' + cod[3:]
            cads[i] = codificar(cod + (m.group() if m else '') + es, tabla)
        nuevas.append(escribir_tabla(cads))
    e0 = escribir_mrg(nuevas)
    # relleno para que lo que sigue se desplace un múltiplo de 64 bytes (las TIM2 van alineadas)
    t0 = len(e0) + (-len(e0)) % 4
    t0 += (-(t0 - len(top[0]))) % 64
    nuevo = escribir_mrg([e0 + b'\0' * (t0 - len(e0))] + top[1:], [len(e0)] + tams[1:])
    for p in b.get('parches', []):  # cambios fuera del texto (ver config.json y FORMATO.md)
        if not p.get('activo'): continue
        viejo, nue = bytes.fromhex(p['buscar']), bytes.fromhex(p['reemplazar'])
        assert nuevo.count(viejo) == 1, '%s: no se encontró una sola vez' % p['nombre']
        nuevo = nuevo.replace(viejo, nue); print('  parche %s' % p['nombre'])
    limite = num(b['limite_descomprimido'])
    print('BOOTDAT descomprimido: %d bytes (original %d, máximo %d)' % (len(nuevo), len(raw), limite))
    assert len(nuevo) <= limite, 'BOOTDAT no cabe en el búfer del juego: hay que acortar texto'
    c = cricmp.comprimir(nuevo)
    assert cricmp.descomprimir(c)[0] == nuevo
    open(salida, 'wb').write(c)


if __name__ == '__main__':
    if len(sys.argv) >= 4 and sys.argv[1] == 'extraer': extraer(*sys.argv[2:4])
    elif len(sys.argv) >= 5 and sys.argv[1] == 'insertar': insertar(*sys.argv[2:6])
    else: print(__doc__)
