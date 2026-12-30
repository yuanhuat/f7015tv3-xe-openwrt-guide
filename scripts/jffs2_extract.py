#!/usr/bin/env python3
"""从原厂 mtd5 usercfg (jffs2) 备份中提取 db_user_cfg.xml。

用法:
    python jffs2_extract.py mtd5_usercfg.gz db_user_cfg.xml

注意 jffs2 的 CRC 算法：
    (zlib.crc32(data, 0xffffffff) ^ 0xffffffff) & 0xffffffff
"""
import gzip, struct, zlib, sys

def jffs2_crc(data):
    return (zlib.crc32(data, 0xffffffff) ^ 0xffffffff) & 0xffffffff

def main():
    src, outname = sys.argv[1], sys.argv[2]
    d = gzip.open(src, 'rb').read() if src.endswith('.gz') else open(src, 'rb').read()
    pos = 0; nodes = []
    while pos + 12 <= len(d):
        m = struct.unpack_from('<H', d, pos)[0]
        if m != 0x1985:
            pos += 1; continue
        nt = struct.unpack_from('<H', d, pos+2)[0]
        tl = struct.unpack_from('<I', d, pos+4)[0]
        if tl < 12 or pos + tl > len(d):
            pos += 1; continue
        nodes.append((pos, nt, tl)); pos += tl

    names = {}
    for off, nt, tl in nodes:
        if nt != 0xe001: continue
        pino, ver, ino, mt = struct.unpack_from('<IIII', d, off+12)
        ns = d[off+28]
        name = d[off+40:off+40+ns].decode('utf-8', 'replace')
        if ino not in names or ver > names[ino][0]:
            names[ino] = (ver, name)

    target = [k for k, v in names.items() if v[1] == outname]
    if not target:
        raise SystemExit('file not found: ' + outname)
    ino = target[0]

    chunks = {}
    for off, nt, tl in nodes:
        if nt != 0xe002: continue
        i_ino, v, mode = struct.unpack_from('<III', d, off+12)
        if i_ino != ino: continue
        offset, cs, ds = struct.unpack_from('<III', d, off+44)
        compr = d[off+56]
        want = struct.unpack_from('<I', d, off+60)[0]
        if cs == 0: continue
        body = d[off+68:off+68+cs]
        if jffs2_crc(body) != want:
            continue
        if offset not in chunks or v > chunks[offset][0]:
            chunks[offset] = (v, compr, ds, body)

    out = bytearray()
    for offset in sorted(chunks):
        v, compr, ds, body = chunks[offset]
        if offset > len(out):
            out.extend(b'\x00' * (offset - len(out)))
        if compr == 0:
            raw = body[:ds]
        elif compr == 6:
            raw = zlib.decompress(body)
        else:
            raise SystemExit('unsupported compression %d' % compr)
        out.extend(raw)
    open(outname, 'wb').write(bytes(out))
    print('wrote', outname, len(out), 'bytes, blocks', len(chunks))

if __name__ == '__main__':
    main()
