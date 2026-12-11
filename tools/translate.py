#!/usr/bin/env python3
"""Full pipeline: from the original Japanese ISO to editable text, and back to a translated ISO.

  translate.py extract <Japanese ISO> <work folder> [--all]
      Pulls the files that contain text out of your ISO and creates two spreadsheets to translate:
        <work>/text_bootdat.csv   dialogue, menus and missions (BOOTDAT.CMP)
        <work>/text_exe.csv       system strings stored in the executable
      With --all it also copies every file of JPN.CVM and BIN.CVM to <work>/original/
      (to look for images with graphics.py).

  translate.py build <Japanese ISO> <work folder> <output ISO>
      Reads the spreadsheets ('translation' column; if empty, the original stays), builds the font,
      the executable and BOOTDAT in <work>/patched/ and writes the new ISO. Anything already in
      <work>/patched/JPN/, BIN/ or its root (for example images made with graphics.py) also goes
      into the ISO.

Parameters: config.json (or --config <file>). Format and details: FORMAT.md.
"""
import csv, os, shutil, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bootdat, font, iso_patch, exe_patch
from common import load_config

SECT = iso_patch.SECT


def iso_files(f):
    """{NAME: (lba, size)} of the ISO root."""
    f.seek(0); hdr = f.read(17 * SECT)
    rl, rt = struct.unpack_from('<I', hdr, 16 * SECT + 158)[0], struct.unpack_from('<I', hdr, 16 * SECT + 166)[0]
    f.seek(0); hdr = bytearray(f.read(rl * SECT + rt))
    return {n: (l, t) for n, (p, l, t) in iso_patch.records(hdr).items()}


def read(f, lba, size):
    f.seek(lba * SECT); return f.read(size)


def cvm_files(cvm):
    """{NAME: bytes} of a .CVM (0x1800-byte CRI header + unencrypted ISO9660)."""
    b = iso_patch.CVM_HDR
    return {n: cvm[b + l * SECT:b + l * SECT + t] for n, (p, l, t) in iso_patch.records(cvm, b).items()}


def extract(iso, work, everything=False, cfg=None):
    cfg = cfg or load_config()
    orig = os.path.join(work, 'original'); os.makedirs(os.path.join(orig, 'JPN'), exist_ok=True)
    exe = cfg['executable']['name']
    with open(iso, 'rb') as f:
        root = iso_files(f)
        open(os.path.join(orig, exe), 'wb').write(read(f, *root[exe]))
        open(os.path.join(orig, cfg['font']['file']), 'wb').write(read(f, *root[cfg['font']['file']]))
        for cvm in (['JPN', 'BIN'] if everything else ['JPN']):
            files = cvm_files(read(f, *root[cvm + '.CVM']))
            os.makedirs(os.path.join(orig, cvm), exist_ok=True)
            for n, d in files.items():
                if everything or n in (cfg['bootdat']['file'], cfg['font']['file']):
                    open(os.path.join(orig, cvm, n), 'wb').write(d)
    bootdat.extract(os.path.join(orig, 'JPN', cfg['bootdat']['file']), os.path.join(work, 'text_bootdat.csv'))
    x = exe_patch.Exe(bytearray(open(os.path.join(orig, exe), 'rb').read()), cfg)
    rows = exe_patch.read_strings(x, cfg)
    with open(os.path.join(work, 'text_exe.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(['address', 'original', 'max_bytes', 'translation'])
        for va, s, n in rows: w.writerow([va, s, n, ''])
    print('%s: %d strings' % (os.path.join(work, 'text_exe.csv'), len(rows)))


def build(iso, work, output, cfg=None):
    cfg = cfg or load_config()
    orig = os.path.join(work, 'original'); pat = os.path.join(work, 'patched')
    os.makedirs(os.path.join(pat, 'JPN'), exist_ok=True)
    exe, fnt, bd = cfg['executable']['name'], cfg['font']['file'], cfg['bootdat']['file']
    widths = os.path.join(work, 'widths.json')
    # 1. font with accented letters and proportional advances (the same file goes in the root and in JPN.CVM)
    font.main(os.path.join(orig, fnt), os.path.join(pat, fnt), widths, cfg)
    shutil.copyfile(os.path.join(pat, fnt), os.path.join(pat, 'JPN', fnt))
    # 2. executable
    exe_patch.main(os.path.join(orig, exe), os.path.join(pat, exe), os.path.join(work, 'text_exe.csv'), widths, cfg)
    # 3. BOOTDAT text
    bootdat.insert(os.path.join(orig, 'JPN', bd), os.path.join(work, 'text_bootdat.csv'),
                   os.path.join(pat, 'JPN', bd), widths, cfg)
    # 4. ISO: copy the original and replace whatever is in patched/
    iso_patch.main(iso, output, pat)


if __name__ == '__main__':
    a = sys.argv[1:]; cfg = None
    if '--config' in a:
        i = a.index('--config'); cfg = load_config(a[i + 1]); del a[i:i + 2]
    if len(a) >= 3 and a[0] == 'extract': extract(a[1], a[2], '--all' in a, cfg)
    elif len(a) >= 4 and a[0] == 'build': build(a[1], a[2], a[3], cfg)
    else: print(__doc__)
