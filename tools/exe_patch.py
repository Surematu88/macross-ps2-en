#!/usr/bin/env python3
"""Patches to the SLPM_654.05 executable (MIPS ELF, little endian, with symbols).

Addresses: 'virtual' = memory address (the one Ghidra shows with the symbols);
file offset = virtual - executable.load_address + executable.elf_header
(0x100000 and 0x80 in this game).

What it does (in this order):
  1. advance(): the advance of single-byte letters is computed as font_width/2 = 10 px in
     createHn (0x2ff698 and 0x2ff6a0: sra v0,v1,1 / sra v0,v0,1). It is replaced by a constant
     (addiu v0,zero,N) so more letters fit per line.
  2. strings(): system strings stored in the ELF itself (memory card, controller, yes/no, missions...),
     translated in place from text_exe.csv. Each translation must fit in the original gap
     (up to the next non-zero byte); if it doesn't, the script warns and stops. An empty cell keeps
     the original; '<empty>' blanks the string.
  3. proportional(): variable-width letters. The advance table (widths.json, from font.py) goes at
     executable.width_table, and two hooks jump to custom code written at executable.code_cave
     (the start of ADXF_AddPartition, a function the game never calls).
  4. config_patches(): the patches in config.json -> exe_patches (each with its explanation and
     the original bytes, which are checked before writing).

Usage: exe_patch.py <original SLPM> <output SLPM> [text_exe.csv] [widths.json]
"""
import csv, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_config, encode, num, char_table

EMPTY = '<empty>'


class Exe:
    def __init__(self, data, cfg):
        e = cfg['executable']
        self.d, self.load, self.hdr = data, num(e['load_address']), num(e['elf_header'])

    def off(self, va): return va - self.load + self.hdr

    def word(self, va): return struct.unpack_from('<I', self.d, self.off(va))[0]

    def put(self, va, value, expected=None):
        if expected is not None:
            assert self.word(va) == expected, 'the ELF is not the original at 0x%x' % va
        struct.pack_into('<I', self.d, self.off(va), value)


def advance(x, px):
    for va, orig in ((0x2ff698, 0x00031043), (0x2ff6a0, 0x00021043)):
        x.put(va, 0x24020000 | px, orig)   # addiu v0,zero,px


def gap(x, va):
    """(offset, available length) of the ELF string at virtual address va."""
    o = x.off(va); end = x.d.index(0, o)
    while x.d[end] == 0: end += 1
    return o, end - o


def read_strings(x, cfg):
    """For extraction: [(address, original text, available bytes)]."""
    res = []
    for va in cfg['executable']['strings']:
        o, n = gap(x, int(va, 16))
        res.append((va, x.d[o:x.d.index(0, o)].decode('cp932'), n - 1))
    return res


def strings(x, csv_tr, cfg):
    table = char_table(cfg); forbidden = set(cfg['executable'].get('forbidden_strings', []))
    with open(csv_tr, newline='', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if not r.get('translation'): continue
            va = r['address'].lower()
            if va in forbidden: sys.exit('%s must not be translated (see FORMAT.md)' % va)
            o, n = gap(x, int(va, 16))
            # '<empty>' blanks the string (an empty cell means "keep the original")
            t = '' if r['translation'].strip() == EMPTY else r['translation'].replace('\r\n', '\n')
            b = encode(t, table)
            if len(b) >= n: sys.exit("%s doesn't fit: %d bytes, %d available: %r" % (va, len(b), n - 1, r['translation']))
            x.d[o:o + n] = b + bytes(n - len(b))


def proportional(x, widths_js, cfg):
    e = cfg['executable']; cave, table = num(e['code_cave']), num(e['width_table'])
    assert x.word(cave) == 0x27bdffb0, 'the code cave is not free'   # addiu sp,sp,-0x50
    w = {int(k): v for k, v in json.load(open(widths_js)).items()}
    x.d[x.off(table):x.off(table) + 256] = bytes(w.get(c, 8) for c in range(256))
    # strPrint, single-byte letter: advance = table[c] * scale (instead of field +0x1bc * scale)
    c1 = [0x9222ffff,                          # lbu   v0,-1(s1)        letter
          0x3c010024, 0x00220821, 0x9022b300,  # lui at,0x24 / addu at,at,v0 / lbu v0,-0x4d00(at) = table[c]
          0x44820800, 0xc64001b0, 0x46800860,  # mtc1 v0,f1 / lwc1 f0,0x1b0(s2) scale / cvt.s.w f1,f1
          0x46000802, 0x080bfc72, 0x4600b580]  # mul.s f0,f1,f0 / j 0x2ff1c8 (return) / add.s f22,f22,f0
    # CRSSTR_WinPrint (language 0), single-byte letter: advance and width for wrapping = table[c] * scale
    c2 = [0x3c010024, 0x00310821, 0x9022b300,  # lui at,0x24 / addu at,at,s1 / lbu v0,-0x4d00(at)
          0x44820000, 0xc60101b0, 0x46800020,  # mtc1 v0,f0 / lwc1 f1,0x1b0(s0) / cvt.s.w f0,f0
          0x46010002, 0x080bfa94, 0x46000546]  # mul.s f0,f0,f1 / j 0x2fea50 (return) / mov.s f21,f0
    for i, v in enumerate(c1): x.put(cave + 4 * i, v)
    for i, v in enumerate(c2): x.put(cave + 0x30 + 4 * i, v)
    # hooks: strPrint 0x2ff1b4 (lwc1 f1,0x1bc(s2) -> j cave) and CRSSTR_WinPrint 0x2fe9a0
    for va, orig, new in ((0x2ff1b4, 0xc64101bc, 0x0808ec94), (0x2ff1b8, 0xc64001b0, 0),
                          (0x2fe9a0, 0x30f100ff, 0x0808eca0), (0x2fe9a4, 0x4600bd46, 0x30f100ff)):
        x.put(va, new, orig)


def config_patches(x, cfg):
    for p in cfg.get('exe_patches', []):
        if not p.get('enabled'): continue
        for c in p['changes']:
            o = num(c['offset']); orig = bytes.fromhex(c['original']); new = bytes.fromhex(c['new'])
            assert x.d[o:o + len(orig)] == orig, '%s: unexpected bytes at 0x%x' % (p['name'], o)
            x.d[o:o + len(new)] = new
        print('  patch %s' % p['name'])


def main(src, dst, csv_tr=None, widths_js=None, cfg=None):
    cfg = cfg or load_config()
    x = Exe(bytearray(open(src, 'rb').read()), cfg)
    advance(x, cfg['executable']['half_width_advance_px'])
    if csv_tr: strings(x, csv_tr, cfg)
    if widths_js: proportional(x, widths_js, cfg)
    config_patches(x, cfg)
    open(dst, 'wb').write(x.d)


if __name__ == '__main__':
    if len(sys.argv) < 3: sys.exit(__doc__)
    main(*sys.argv[1:5])
