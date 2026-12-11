#!/usr/bin/env python3
"""Dialogue and menu text: JPN.CVM/BOOTDAT.CMP.

BOOTDAT.CMP is CRICMP-compressed (cricmp.py). Decompressed, it is an MRG (common.read_mrg):
  - entry 0: another MRG with 11 string tables. Each table = [u32 pointers relative to the table]
    + null-terminated Shift-JIS strings.
  - entries 1-5: data that is left alone (entry 5 is the per-line lip sync).
Tables 0-4 = dialogue (each string starts with a 6-character code: priority, display attribute
and portrait); 5-10 = menus, mission titles and objectives. See FORMAT.md.

Usage:
  bootdat.py extract <BOOTDAT.CMP> <text.csv>
  bootdat.py insert <original BOOTDAT.CMP> <text.csv> <output BOOTDAT.CMP> [widths.json]
"""
import csv, json, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cricmp
from common import load_config, encode, write_mrg, read_mrg, num, char_table

DIALOGUE = range(0, 5)
COLUMNS = ['id', 'code', 'original', 'translation']
# Briefings start with a date and time "YYYYMMDD<standard time>HHMM<Japanese comma>",
# which the game reads separately: it is kept as is in front of the translation.
DATE = re.compile('^\\d{8}' + '\\u6a19\\u6e96\\u6642' + '\\d{4}' + '\\u3001')


def read_table(t):
    n = struct.unpack_from('<I', t, 0)[0] // 4
    return [t[o:t.index(b'\0', o)] for o in struct.unpack_from('<%dI' % n, t, 0)]


def write_table(strs):
    """Pointers + unaligned strings (the game reads them byte by byte). Repeated strings, or strings
    that are the tail of a longer one, share memory: decompressed BOOTDAT must not exceed
    bootdat.decompressed_limit (fixed game buffer)."""
    out = bytearray(4 * len(strs)); pos = {}
    unique = list(dict.fromkeys(strs))
    longest = sorted(unique, key=len, reverse=True)
    for c in unique:
        if c in pos: continue
        if c is not strs[0]:  # the first one sets the header size: it always gets its own copy
            parent = next((m for m in longest if len(m) > len(c) and m.endswith(c) and m in pos), None)
            if parent is not None:
                pos[c] = pos[parent] + len(parent) - len(c); continue
        pos[c] = len(out); out += c + b'\0'
        for m in longest:  # suffixes of this string no longer need their own space
            if len(m) < len(c) and m not in pos and c.endswith(m) and m != strs[0]:
                pos[m] = len(out) - 1 - len(m)
    for i, c in enumerate(strs):
        struct.pack_into('<I', out, 4 * i, pos[c])
    return bytes(out)


def open_bootdat(path):
    raw, _ = cricmp.decompress(open(path, 'rb').read())
    top, _, sizes = read_mrg(raw, 0, len(raw))
    tables, _, tsizes = read_mrg(top[0], 0, sizes[0])
    return raw, top, sizes, [t[:m] for t, m in zip(tables, tsizes)]


def extract(path, csv_out):
    _, _, _, tables = open_bootdat(path)
    rows = []
    for ti, t in enumerate(tables):
        for i, c in enumerate(read_table(t)):
            s = c.decode('cp932'); code = ''
            if ti in DIALOGUE and len(s) >= 6 and all(ch.isdigit() or ch == ' ' for ch in s[:6]):
                code, s = s[:6], s[6:]
            rows.append({'id': '%d-%d' % (ti, i), 'code': code, 'original': s, 'translation': ''})
    with open(csv_out, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, COLUMNS); w.writeheader(); w.writerows(rows)
    print('%s: %d strings' % (csv_out, len(rows)))


class Measurer:
    """Pixel width of a line with proportional letters (widths.json from font.py)."""
    def __init__(self, table, widths):
        self.table, self.widths = table, widths

    def px(self, s):
        t = 0
        for ch in s:
            if ch in self.table: c = int(self.table[ch], 16)
            elif ord(ch) < 0x80: c = ord(ch)
            else: t += 16; continue  # full width
            t += self.widths.get(c, 8)
        return t

    def wrap(self, text, width, lines, ident=''):
        """Wraps by words (the game wraps letter by letter). 'width' = 8 px letters per line."""
        out = []; lim = width * 8
        for paragraph in text.split('\n'):
            line = ''
            for word in paragraph.split(' '):
                if not line: line = word
                elif self.px(line + ' ' + word) <= lim: line += ' ' + word
                else: out.append(line); line = word
            out.append(line)
        if len(out) > lines or any(self.px(l) > lim for l in out):
            print('WARNING %s does not fit (%d lines, max %d): %r' % (ident, len(out), lines, text))
        return '\n'.join(out)


def read_csv(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return {r['id']: r for r in csv.DictReader(f)}


def insert(path, csv_tr, output, widths_js=None, cfg=None):
    cfg = cfg or load_config(); b = cfg['bootdat']
    raw, top, sizes, tables = open_bootdat(path)
    table = char_table(cfg)
    widths = {int(k): v for k, v in json.load(open(widths_js)).items()} if widths_js else {}
    meas = Measurer(table, widths)
    boxes = {int(k): v for k, v in b['boxes'].items()}
    tr = read_csv(csv_tr)
    new_tables = []
    for ti, t in enumerate(tables):
        strs = read_table(t)
        for i in range(len(strs)):
            e = tr.get('%d-%d' % (ti, i))
            if not e or not e.get('translation'): continue  # untranslated: the original stays
            s = e['translation'].replace('\r\n', '\n').replace('...', '…')
            if ti == 1 and b.get('radio_single_paragraph'): s = s.replace('\n', ' ')
            if ti in boxes: s = meas.wrap(s, *boxes[ti], ident=e['id'])
            m = DATE.match(e['original'])
            code = e.get('code', '')
            # 3rd character of the code = display attribute (bit 1 = show text). For the in-flight radio
            # (table 1) it is '0' (voice only): with '1' the game shows the line as a subtitle.
            if ti == 1 and b.get('enable_radio_text') and len(code) == 6 and code[2] == '0':
                code = code[:2] + '1' + code[3:]
            strs[i] = encode(code + (m.group() if m else '') + s, table)
        new_tables.append(write_table(strs))
    e0 = write_mrg(new_tables)
    # padding so that what follows moves by a multiple of 64 bytes (the TIM2 images are aligned)
    t0 = len(e0) + (-len(e0)) % 4
    t0 += (-(t0 - len(top[0]))) % 64
    new = write_mrg([e0 + b'\0' * (t0 - len(e0))] + top[1:], [len(e0)] + sizes[1:])
    for p in b.get('patches', []):  # changes outside the text (see config.json and FORMAT.md)
        if not p.get('enabled'): continue
        old, rep = bytes.fromhex(p['find']), bytes.fromhex(p['replace'])
        assert new.count(old) == 1, '%s: not found exactly once' % p['name']
        new = new.replace(old, rep); print('  patch %s' % p['name'])
    limit = num(b['decompressed_limit'])
    print('BOOTDAT decompressed: %d bytes (original %d, max %d)' % (len(new), len(raw), limit))
    assert len(new) <= limit, "BOOTDAT doesn't fit in the game's buffer: shorten some text"
    c = cricmp.compress(new)
    assert cricmp.decompress(c)[0] == new
    open(output, 'wb').write(c)


if __name__ == '__main__':
    if len(sys.argv) >= 4 and sys.argv[1] == 'extract': extract(*sys.argv[2:4])
    elif len(sys.argv) >= 5 and sys.argv[1] == 'insert': insert(*sys.argv[2:6])
    else: print(__doc__)
