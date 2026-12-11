#!/usr/bin/env python3
"""Creates the patched ISO from the original one, without rebuilding it.

Usage: python3 iso_patch.py <original_iso> <output_iso> <patched_dir>
  <patched_dir>/JPN/<FILE>  -> replaces that file inside JPN.CVM (same for BIN/ -> BIN.CVM)
  <patched_dir>/<FILE>      -> replaces that file in the ISO root (e.g. SLPM_654.05)

Inside the CVM (0x1800-byte CRI header + ISO9660): if the new file fits in its sectors it is
written in place; if not, it is appended to the end of the image and the directory record, the
volume size and the CVM header sizes are updated. If the CVM grows beyond its gap in the ISO,
it is moved to the end of the ISO (its record and the volume size are updated).
"""
import os, shutil, struct, sys

SECT = 2048
CVM_HDR = 0x1800

def records(img, base=0):
    """Root directory records: {NAME: (record_pos, lba, size)}."""
    pvd = base + 16 * SECT
    root = img[pvd+156:pvd+156+34]
    lba, size = struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0]
    res = {}; p = base + lba * SECT; end = p + size
    while p < end:
        ln = img[p]
        if ln == 0:
            p = (p // SECT + 1) * SECT; continue
        nl = img[p+32]; name = bytes(img[p+33:p+33+nl]).decode('ascii', 'replace').split(';')[0]
        if name not in ('\x00', '\x01'):
            res[name] = (p, struct.unpack_from('<I', img, p+2)[0], struct.unpack_from('<I', img, p+10)[0])
        p += ln
    return res

def set_record(img, pos, lba, size):
    struct.pack_into('<I', img, pos+2, lba); struct.pack_into('>I', img, pos+6, lba)
    struct.pack_into('<I', img, pos+10, size); struct.pack_into('>I', img, pos+14, size)

def set_volume(img, base, sectors):
    pvd = base + 16 * SECT
    struct.pack_into('<I', img, pvd+80, sectors); struct.pack_into('>I', img, pvd+84, sectors)

def get_volume(img, base):
    return struct.unpack_from('<I', img, base + 16*SECT + 80)[0]

def pad(b):
    return b + b'\0' * (-len(b) % SECT)

def patch_image(img, base, new_files, limit_lba=None):
    """Replaces files in the ISO9660 image starting at img[base:]. Returns the image."""
    regs = records(img, base)
    lbas = sorted(set(r[1] for r in regs.values()))
    for name, data in new_files.items():
        pos, lba, size = regs[name]
        nxt = [l for l in lbas if l > lba]
        gap = ((nxt[0] if nxt else get_volume(img, base)) - lba) * SECT
        if len(data) <= gap and not os.environ.get('FORCE_MOVE'):
            img[base+lba*SECT:base+lba*SECT+gap] = pad(data).ljust(gap, b'\0')
            set_record(img, pos, lba, len(data)); print('  %s: in place (%d/%d bytes)' % (name, len(data), gap))
        else:
            vol = get_volume(img, base); nl = vol
            img[base+nl*SECT:] = pad(data)
            set_record(img, pos, nl, len(data)); set_volume(img, base, nl + len(pad(data)) // SECT)
            print("  %s: doesn't fit (%d > %d), moved to the end, LBA %d" % (name, len(data), gap, nl))
    return img

def patch_cvm(cvm, new_files):
    img = bytearray(cvm)
    size0 = len(img)
    patch_image(img, CVM_HDR, new_files)
    total = CVM_HDR + get_volume(img, CVM_HDR) * SECT
    del img[total:]
    if total != size0:  # CVM header sizes (big endian)
        struct.pack_into('>I', img, 0x20, total)
        struct.pack_into('>I', img, 0x808, total - 0x80c)
        struct.pack_into('>I', img, 0x834, total - CVM_HDR)
    return bytes(img)

def main(orig, output, dirp):
    print('copying ISO...'); shutil.copyfile(orig, output)
    with open(output, 'r+b') as f:
        pvd = bytearray(f.read(17 * SECT))
        rl, rt = struct.unpack_from('<I', pvd, 16*SECT+158)[0], struct.unpack_from('<I', pvd, 16*SECT+166)[0]
        f.seek(0); hdr = bytearray(f.read(rl * SECT + rt))
        regs = records(hdr)
        root = {}
        for n in os.listdir(dirp):
            p = os.path.join(dirp, n)
            if os.path.isfile(p): root[n] = open(p, 'rb').read()
        for d in sorted(os.listdir(dirp)):  # <dir>/JPN/ -> JPN.CVM, <dir>/BIN/ -> BIN.CVM...
            sub = os.path.join(dirp, d)
            if not (os.path.isdir(sub) and d + '.CVM' in regs): continue
            new_files = {n: open(os.path.join(sub, n), 'rb').read() for n in os.listdir(sub) if os.path.isfile(os.path.join(sub, n))}
            if not new_files: continue
            pos, lba, size = regs[d + '.CVM']
            f.seek(lba * SECT); cvm = f.read(size)
            print(d + '.CVM:')
            root[d + '.CVM'] = patch_cvm(cvm, new_files)
        f.seek(0, 2); end = f.tell() // SECT
        lbas = sorted(set(r[1] for r in regs.values()))
        for name, data in root.items():
            pos, lba, size = regs[name]
            nxt = [l for l in lbas if l > lba]
            gap = ((nxt[0] if nxt else end) - lba) * SECT
            if len(data) <= gap:
                f.seek(lba * SECT); f.write(pad(data)); nl = lba
            else:
                nl = end; f.seek(nl * SECT); f.write(pad(data)); end += len(pad(data)) // SECT
            set_record(hdr, pos, nl, len(data)); print('%s -> LBA %d (%d bytes)' % (name, nl, len(data)))
        set_volume(hdr, 0, end)
        f.seek(0); f.write(hdr)
    print('done:', output)

if __name__ == '__main__':
    main(*sys.argv[1:4])
