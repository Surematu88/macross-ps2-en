#!/usr/bin/env python3
"""CRICMP 2.10 decompressor and compressor (CMP_DecSlideStd / CMP_DecSdBlkStd in the Macross ELF)."""
import struct, sys

def decompress(d):
    assert d[:6] == b'CRICMP', 'not CRICMP'
    usize = struct.unpack_from('<I', d, 0x14)[0]
    p = struct.unpack_from('<I', d, 0x18)[0] + 2
    nblk = struct.unpack_from('>I', d, p)[0]; p += 4
    out = bytearray()
    def block(p, n):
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
        p = block(p, 16)
    rest = d[p+1]; p += 2
    if rest: p = block(p, rest)
    return bytes(out[:usize]), usize

if __name__ == '__main__':
    for f in sys.argv[1:]:
        o, u = decompress(open(f, 'rb').read())
        print(f, len(o), u)


def compress(src, window=4095, chain=4096):
    """Compressor compatible with CMP_DecSdBlkStd. 2-byte units:
    flag 1 = 2 literal bytes; flag 0 = BE word w: w<0x1000 repeats the previous byte w+3 times,
    otherwise copies (w>>12)+2 bytes from distance w&0xfff.
    Every unit costs the same (17 bits), so their number is minimized with an optimal parse."""
    n = len(src); table = {}
    best = [(0, 0)] * n       # (length, dist) of the longest copy at each position
    run = [0] * n             # repeat of the previous byte available at each position
    for i in range(n):
        if i > 0:
            if i >= 2 and run[i-1] > 0 and src[i-1] == src[i-2]:
                r = run[i-1] - 1
            else:
                b = src[i-1]; r = 0
                while i + r < n and r < 0xfff + 3 and src[i+r] == b: r += 1
            run[i] = r
        if i + 3 <= n:
            k3 = src[i:i+3]; lst = table.get(k3)
            if lst:
                bl, bd = 0, 0
                for k in reversed(lst[-chain:]):
                    dist = i - k
                    if dist > window: break
                    l = 3
                    while l < 17 and i + l < n and src[k+l] == src[i+l]: l += 1
                    if l > bl:
                        bl, bd = l, dist
                        if l == 17: break
                if bl >= 3: best[i] = (bl, bd)
                lst.append(i)
            else:
                table[k3] = [i]
    INF = 1 << 30
    cost = [INF] * (n + 1); choice = [None] * (n + 1); cost[n] = 0
    for i in range(n - 1, -1, -1):
        c = cost[min(i + 2, n)] + 1; e = ('L',)
        bl, bd = best[i]
        for l in range(3, bl + 1):
            if cost[i+l] + 1 < c: c = cost[i+l] + 1; e = ('M', l, bd)
        r = run[i]
        if r >= 3:
            for l in range(r, max(2, r - 18), -1):
                if cost[i+l] + 1 < c: c = cost[i+l] + 1; e = ('R', l)
        cost[i] = c; choice[i] = e
    toks = []; i = 0
    while i < n:
        e = choice[i]
        if e[0] == 'L': toks.append((1, src[i:i+2])); i += 2
        elif e[0] == 'M': toks.append((0, ((e[1] - 2) << 12) | e[2])); i += e[1]
        else: toks.append((0, e[1] - 3)); i += e[1]
    def block(ts):
        fl = 0; body = bytearray()
        for j, (t, v) in enumerate(ts):
            if t: fl |= 1 << j; body += v if len(v) == 2 else v + b'\0'
            else: body += bytes((v >> 8, v & 0xff))
        return bytes((fl >> 8, fl & 0xff)) + body
    nb = len(toks) // 16
    out = bytearray(b'CRICMP\0\0' + b'2.10'.ljust(8, b'\0'))
    out += struct.pack('<IIII', 0x20, n, 0x20, 0) + b'\x10\x00' + struct.pack('>I', nb)
    for b in range(nb): out += block(toks[b*16:(b+1)*16])
    rest = toks[nb*16:]
    odd = 1 if (rest and rest[-1][0] == 1 and len(rest[-1][1]) == 1) else 0
    out += bytes((odd, len(rest)))
    if rest: out += block(rest)
    while len(out) % 4: out.append(0)
    return bytes(out)
