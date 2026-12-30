#!/usr/bin/env python3
"""从原厂 U-Boot env 备份生成新的 env，用于 ZWRT 启动链。

用法:
    python make_env.py mtd1_u-boot.gz env_new.bin --serverip 192.168.1.100

只修改 mtdparts / bootcmd / serverip / bootdelay / initrd_high，
其余变量保持原厂值，并重算 CRC32。
"""
import argparse, gzip, struct, zlib

ENV_OFF, ENV_LEN = 0x280000, 0x20000

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('backup', help='mtd1 u-boot 备份 (.gz 或裸 bin)')
    ap.add_argument('output')
    ap.add_argument('--serverip', default='192.168.1.100')
    ap.add_argument('--bootdelay', default='2')
    args = ap.parse_args()

    raw = gzip.open(args.backup, 'rb').read() if args.backup.endswith('.gz') else open(args.backup, 'rb').read()
    blob = raw[ENV_OFF:ENV_OFF+ENV_LEN]
    assert len(blob) == ENV_LEN, '备份大小不对'
    stored = struct.unpack('<I', blob[:4])[0]
    assert stored == zlib.crc32(blob[4:]) & 0xffffffff, '原厂 env CRC 无效'

    body = blob[4:]
    end = body.find(b'\x00\x00')
    env = {}
    for item in body[:end].split(b'\x00'):
        if item:
            k, _, v = item.partition(b'=')
            env[k.decode()] = v.decode()

    new = dict(env)
    new['mtdparts'] = ('mtdparts=spi-nand0:256m@0x0(whole flash),3m@0x0(u-boot),'
                       '2m@0x300000(others),4m@0x500000(parameter tags),'
                       '16m@0x900000(kernel),230m@0x1900000(ubi)')
    new['bootcmd'] = ('mtd read kernel 0x88000000; bootm 0x88000000#config-1; '
                      'tftpboot 0x88000000 test.itb; bootm 0x88000000#config-1; zxboot')
    new['serverip'] = args.serverip
    new['bootdelay'] = args.bootdelay
    new['initrd_high'] = '0x8f800000'

    payload = b''.join(k.encode()+b'='+v.encode()+b'\x00' for k, v in new.items())
    data = payload + b'\x00' * (ENV_LEN - 4 - len(payload))
    out = struct.pack('<I', zlib.crc32(data) & 0xffffffff) + data
    open(args.output, 'wb').write(out)
    print('wrote', args.output, len(out), 'crc', hex(struct.unpack('<I', out[:4])[0]))
    print('changed:', sorted(k for k in new if env.get(k) != new[k]))

if __name__ == '__main__':
    main()
