#!/usr/bin/env python3
"""Lector TIM2 -> PNG (4/8/16/32 bpp, CLUT CSM1 con swizzle de 8bpp)."""
import struct, sys
from PIL import Image

def _clut(raw, ncol, ctype):
    bpp = ctype & 0x1f  # 1=16bit 2=24 3=32
    cols = []
    for i in range(ncol):
        if bpp == 3:
            r, g, b, a = raw[i*4:i*4+4]; a = min(255, a*2)
        elif bpp == 2:
            r, g, b = raw[i*3:i*3+3]; a = 255
        else:
            v = struct.unpack_from('<H', raw, i*2)[0]
            r, g, b = (v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3; a = 255 if v & 0x8000 else 0
        cols.append((r, g, b, a))
    if ncol == 256 and not (ctype & 0x80):  # CSM1: intercambiar bloques
        c2 = cols[:]
        for i in range(256):
            j = (i & 0xe7) | ((i & 0x08) << 1) | ((i & 0x10) >> 1)
            c2[i] = cols[j]
        cols = c2
    return cols

def leer(d, off=0):
    assert d[off:off+4] == b'TIM2'
    n = struct.unpack_from('<H', d, off+6)[0]
    p = off + (0x80 if d[off+5] == 1 else 0x10)
    imgs = []
    for _ in range(n):
        tot, csz, isz, hsz, ncol, fmt, mip, ctype, itype, w, h = struct.unpack_from('<IIIHHBBBBHH', d, p)
        pix = d[p+hsz:p+hsz+isz]; cl = d[p+hsz+isz:p+hsz+isz+csz]
        im = Image.new('RGBA', (w, h))
        if itype in (4, 5):
            pal = _clut(cl, ncol, ctype)
            if itype == 5: idx = pix[:w*h]
            else: idx = bytes(x for b in pix[:w*h//2] for x in (b & 15, b >> 4))
            im.putdata([pal[i] for i in idx])
        elif itype == 3:
            im.putdata([(pix[i], pix[i+1], pix[i+2], min(255, pix[i+3]*2)) for i in range(0, w*h*4, 4)])
        elif itype == 1:
            im.putdata([((v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3, 255) for v in struct.unpack_from('<%dH' % (w*h), pix)])
        imgs.append((im, dict(w=w, h=h, itype=itype, ncol=ncol, ctype=ctype, pos=p, hsz=hsz, isz=isz, csz=csz)))
        p += tot
    return imgs

if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    for i, (im, inf) in enumerate(leer(d)):
        im.save('%s_%d.png' % (sys.argv[2], i)); print(inf)

def unswizzle8(buf, w, h):
    out = bytearray(w*h)
    for y in range(h):
        for x in range(w):
            bl = (y & ~0xf)*w + (x & ~0xf)*2
            sw = (((y+2) >> 2) & 1)*4
            py = (((y & ~3) >> 1) + (y & 1)) & 7
            cl = py*w*2 + ((x+sw) & 7)*4
            bn = ((y >> 1) & 1) + ((x >> 2) & 2)
            out[y*w+x] = buf[bl+cl+bn]
    return bytes(out)

# Tabla columnTable4 de PCSX2 (GSTables.cpp): indice de nibble dentro de un bloque PSMT4 32x16.
COL4 = [0, 8, 32, 40, 64, 72, 96, 104, 2, 10, 34, 42, 66, 74, 98, 106, 4, 12, 36, 44, 68, 76, 100, 108, 6, 14, 38, 46, 70, 78, 102, 110, 16, 24, 48, 56, 80, 88, 112, 120, 18, 26, 50, 58, 82, 90, 114, 122, 20, 28, 52, 60, 84, 92, 116, 124, 22, 30, 54, 62, 86, 94, 118, 126, 65, 73, 97, 105, 1, 9, 33, 41, 67, 75, 99, 107, 3, 11, 35, 43, 69, 77, 101, 109, 5, 13, 37, 45, 71, 79, 103, 111, 7, 15, 39, 47, 81, 89, 113, 121, 17, 25, 49, 57, 83, 91, 115, 123, 19, 27, 51, 59, 85, 93, 117, 125, 21, 29, 53, 61, 87, 95, 119, 127, 23, 31, 55, 63, 192, 200, 224, 232, 128, 136, 160, 168, 194, 202, 226, 234, 130, 138, 162, 170, 196, 204, 228, 236, 132, 140, 164, 172, 198, 206, 230, 238, 134, 142, 166, 174, 208, 216, 240, 248, 144, 152, 176, 184, 210, 218, 242, 250, 146, 154, 178, 186, 212, 220, 244, 252, 148, 156, 180, 188, 214, 222, 246, 254, 150, 158, 182, 190, 129, 137, 161, 169, 193, 201, 225, 233, 131, 139, 163, 171, 195, 203, 227, 235, 133, 141, 165, 173, 197, 205, 229, 237, 135, 143, 167, 175, 199, 207, 231, 239, 145, 153, 177, 185, 209, 217, 241, 249, 147, 155, 179, 187, 211, 219, 243, 251, 149, 157, 181, 189, 213, 221, 245, 253, 151, 159, 183, 191, 215, 223, 247, 255, 256, 264, 288, 296, 320, 328, 352, 360, 258, 266, 290, 298, 322, 330, 354, 362, 260, 268, 292, 300, 324, 332, 356, 364, 262, 270, 294, 302, 326, 334, 358, 366, 272, 280, 304, 312, 336, 344, 368, 376, 274, 282, 306, 314, 338, 346, 370, 378, 276, 284, 308, 316, 340, 348, 372, 380, 278, 286, 310, 318, 342, 350, 374, 382, 321, 329, 353, 361, 257, 265, 289, 297, 323, 331, 355, 363, 259, 267, 291, 299, 325, 333, 357, 365, 261, 269, 293, 301, 327, 335, 359, 367, 263, 271, 295, 303, 337, 345, 369, 377, 273, 281, 305, 313, 339, 347, 371, 379, 275, 283, 307, 315, 341, 349, 373, 381, 277, 285, 309, 317, 343, 351, 375, 383, 279, 287, 311, 319, 448, 456, 480, 488, 384, 392, 416, 424, 450, 458, 482, 490, 386, 394, 418, 426, 452, 460, 484, 492, 388, 396, 420, 428, 454, 462, 486, 494, 390, 398, 422, 430, 464, 472, 496, 504, 400, 408, 432, 440, 466, 474, 498, 506, 402, 410, 434, 442, 468, 476, 500, 508, 404, 412, 436, 444, 470, 478, 502, 510, 406, 414, 438, 446, 385, 393, 417, 425, 449, 457, 481, 489, 387, 395, 419, 427, 451, 459, 483, 491, 389, 397, 421, 429, 453, 461, 485, 493, 391, 399, 423, 431, 455, 463, 487, 495, 401, 409, 433, 441, 465, 473, 497, 505, 403, 411, 435, 443, 467, 475, 499, 507, 405, 413, 437, 445, 469, 477, 501, 509, 407, 415, 439, 447, 471, 479, 503, 511]
BLK4 = [[0,2,8,10],[1,3,9,11],[4,6,12,14],[5,7,13,15],[16,18,24,26],[17,19,25,27],[20,22,28,30],[21,23,29,31]]

def _addr4(x, y, tbw):
    pag = (y // 128) * (tbw // 2) + x // 128
    return pag*16384 + BLK4[(y % 128)//16][(x % 128)//32]*512 + COL4[(y % 16)*32 + (x % 32)]

def unswizzle4(buf, w, h):
    """buf: datos 4bpp tal como se suben (CT32). Devuelve una lista de indices por pixel."""
    tbw = max(2, w // 64)
    out = []
    for y in range(h):
        for x in range(w):
            n = _addr4(x, y, tbw); b = buf[n >> 1]
            out.append((b >> 4) if n & 1 else (b & 15))
    return out

def swizzle4(idx, w, h, size):
    tbw = max(2, w // 64)
    buf = bytearray(size)
    for y in range(h):
        for x in range(w):
            n = _addr4(x, y, tbw); v = idx[y*w+x]
            buf[n >> 1] = (buf[n >> 1] & 0x0f) | (v << 4) if n & 1 else (buf[n >> 1] & 0xf0) | v
    return bytes(buf)

BLK32 = [[0,1,4,5,16,17,20,21],[2,3,6,7,18,19,22,23],[8,9,12,13,24,25,28,29],[10,11,14,15,26,27,30,31]]
COL32 = [[0,1,4,5,8,9,12,13],[2,3,6,7,10,11,14,15],[16,17,20,21,24,25,28,29],[18,19,22,23,26,27,30,31],
         [32,33,36,37,40,41,44,45],[34,35,38,39,42,43,46,47],[48,49,52,53,56,57,60,61],[50,51,54,55,58,59,62,63]]

def _mapa_ct32(w, h):
    """Para un PSMT4 w x h subido como CT32 (TBW=w/64): lista word_archivo -> word_memoria."""
    tbw = max(2, w // 64)
    pw = tbw // 2 * 64 // 64  # paginas por fila (128 px PSMT4 = 64 px CT32)
    W32 = (w // 128) * 64; H32 = (w * h // 8) // W32
    m = []
    for cy in range(H32):
        for cx in range(W32):
            pag = (cy // 32) * (W32 // 64) + cx // 64
            m.append(pag*2048 + BLK32[(cy % 32)//8][(cx % 64)//8]*64 + COL32[cy % 8][cx % 8])
    return m

def unswizzle4ct(buf, w, h):
    m = _mapa_ct32(w, h); mem = bytearray(len(buf) + 65536)  # margen: imágenes más bajas que una página
    for i, a in enumerate(m): mem[a*4:a*4+4] = buf[i*4:i*4+4]
    return unswizzle4(bytes(mem), w, h)

def swizzle4ct(idx, w, h, size):
    mem = swizzle4(idx, w, h, size + 65536); m = _mapa_ct32(w, h); buf = bytearray(size)
    for i, a in enumerate(m): buf[i*4:i*4+4] = mem[a*4:a*4+4]
    return bytes(buf)
