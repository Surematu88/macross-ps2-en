#!/usr/bin/env python3
"""Descompresor CRICMP 2.10 (CMP_DecSlideStd / CMP_DecSdBlkStd del ELF de Macross)."""
import struct, sys

def descomprimir(d):
    assert d[:6] == b'CRICMP', 'no es CRICMP'
    usize = struct.unpack_from('<I', d, 0x14)[0]
    p = struct.unpack_from('<I', d, 0x18)[0] + 2
    nblk = struct.unpack_from('>I', d, p)[0]; p += 4
    out = bytearray()
    def bloque(p, n):
        flags = (d[p] << 8) | d[p+1]; p += 2
        for i in range(n):
            a, b = d[p], d[p+1]; p += 2
            if flags & (1 << i):
                out.extend((a, b))
            else:
                w = (a << 8) | b
                if w & 0xf000 == 0:
                    out.extend(bytes([out[-1]]) * (w + 3))
                else:
                    ln = (w >> 12) + 2; dist = w & 0xfff
                    for _ in range(ln): out.append(out[-dist])
        return p
    for _ in range(nblk):
        p = bloque(p, 16)
    resto = d[p+1]; p += 2
    if resto: p = bloque(p, resto)
    return bytes(out[:usize]), usize

if __name__ == '__main__':
    for f in sys.argv[1:]:
        o, u = descomprimir(open(f, 'rb').read())
        print(f, len(o), u)


def comprimir(src, ventana=4095, cadena=4096):
    """Compresor compatible con CMP_DecSdBlkStd. Unidades de 2 bytes:
    flag 1 = 2 bytes literales; flag 0 = palabra BE w: w<0x1000 repite el byte previo w+3 veces,
    si no copia (w>>12)+2 bytes desde distancia w&0xfff.
    Todas las unidades cuestan lo mismo (17 bits), así que se minimiza su número con un análisis óptimo."""
    n = len(src); tabla = {}
    mejor = [(0, 0)] * n      # (largo, dist) de la copia más larga en cada posición
    run = [0] * n             # repetición del byte previo disponible en cada posición
    for i in range(n):
        if i > 0:
            if i >= 2 and run[i-1] > 0 and src[i-1] == src[i-2]:
                r = run[i-1] - 1
            else:
                b = src[i-1]; r = 0
                while i + r < n and r < 0xfff + 3 and src[i+r] == b: r += 1
            run[i] = r
        if i + 3 <= n:
            k3 = src[i:i+3]; lst = tabla.get(k3)
            if lst:
                bl, bd = 0, 0
                for k in reversed(lst[-cadena:]):
                    dist = i - k
                    if dist > ventana: break
                    l = 3
                    while l < 17 and i + l < n and src[k+l] == src[i+l]: l += 1
                    if l > bl:
                        bl, bd = l, dist
                        if l == 17: break
                if bl >= 3: mejor[i] = (bl, bd)
                lst.append(i)
            else:
                tabla[k3] = [i]
    INF = 1 << 30
    coste = [INF] * (n + 1); elec = [None] * (n + 1); coste[n] = 0
    for i in range(n - 1, -1, -1):
        c = coste[min(i + 2, n)] + 1; e = ('L',)
        bl, bd = mejor[i]
        for l in range(3, bl + 1):
            if coste[i+l] + 1 < c: c = coste[i+l] + 1; e = ('M', l, bd)
        r = run[i]
        if r >= 3:
            for l in range(r, max(2, r - 18), -1):
                if coste[i+l] + 1 < c: c = coste[i+l] + 1; e = ('R', l)
        coste[i] = c; elec[i] = e
    toks = []; i = 0
    while i < n:
        e = elec[i]
        if e[0] == 'L': toks.append((1, src[i:i+2])); i += 2
        elif e[0] == 'M': toks.append((0, ((e[1] - 2) << 12) | e[2])); i += e[1]
        else: toks.append((0, e[1] - 3)); i += e[1]
    def bloque(ts):
        fl = 0; body = bytearray()
        for j, (t, v) in enumerate(ts):
            if t: fl |= 1 << j; body += v if len(v) == 2 else v + b'\0'
            else: body += bytes((v >> 8, v & 0xff))
        return bytes((fl >> 8, fl & 0xff)) + body
    nb = len(toks) // 16
    out = bytearray(b'CRICMP\0\0' + b'2.10'.ljust(8, b'\0'))
    out += struct.pack('<IIII', 0x20, n, 0x20, 0) + b'\x10\x00' + struct.pack('>I', nb)
    for b in range(nb): out += bloque(toks[b*16:(b+1)*16])
    resto = toks[nb*16:]
    impar = 1 if (resto and resto[-1][0] == 1 and len(resto[-1][1]) == 1) else 0
    out += bytes((impar, len(resto)))
    if resto: out += bloque(resto)
    while len(out) % 4: out.append(0)
    return bytes(out)
