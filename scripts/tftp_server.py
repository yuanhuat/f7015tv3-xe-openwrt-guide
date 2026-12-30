#!/usr/bin/env python3
"""单端口只读 TFTP 服务端，供 U-Boot / BusyBox tftp 使用。

用法:
    python tftp_server.py <目录> [绑定地址] [端口]

特性:
- 只读，拒绝写入和路径穿越
- 单端口（同一个 socket 收发），避免防火墙只放行主端口时失败
- 处理重复 ACK / 超时重传
"""
import socket, struct, sys, os, time
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
HOST = sys.argv[2] if len(sys.argv) > 2 else '0.0.0.0'
PORT = int(sys.argv[3] if len(sys.argv) > 3 else 69)
BLOCK = 512

def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)

def serve(sock, filename, client):
    name = os.path.basename(filename)
    if name in ('', '.', '..') or '/' in filename or '\\' in filename:
        log('REFUSE bad name', repr(filename)); return
    path = (ROOT / name).resolve()
    if path.parent != ROOT or not path.is_file():
        log('REFUSE missing', name); return
    data = path.read_bytes()
    log('GET', name, len(data), '->', client)
    sock.settimeout(1.5)
    block = 1; pos = 0; retries = 0
    while True:
        chunk = data[pos:pos+BLOCK]
        pkt = struct.pack('!HH', 3, block) + chunk
        acked = False
        sock.sendto(pkt, client)
        while not acked:
            try:
                resp, addr = sock.recvfrom(2048)
            except socket.timeout:
                retries += 1
                if retries > 60:
                    log('TIMEOUT', name, 'block', block); return
                sock.sendto(pkt, client); continue
            if addr[0] != client[0] or len(resp) < 4: continue
            op = struct.unpack('!H', resp[:2])[0]
            if op == 5:
                log('CLIENT ERROR', name, resp[4:].decode('latin1','replace')); return
            if op != 4: continue
            ack = struct.unpack('!H', resp[2:4])[0]
            if ack == block:
                acked = True; retries = 0
            elif ack == ((block-1) & 0xFFFF):
                sock.sendto(pkt, client)
        pos += len(chunk); block = (block + 1) & 0xFFFF
        if len(chunk) < BLOCK:
            log('DONE', name, len(data)); return

def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((HOST, PORT)); sock.settimeout(1.0)
    log('TFTP root', ROOT, 'listening', HOST, PORT)
    while True:
        try:
            pkt, client = sock.recvfrom(2048)
        except socket.timeout:
            continue
        if len(pkt) < 4: continue
        if struct.unpack('!H', pkt[:2])[0] == 1:
            parts = pkt[2:].split(b'\x00')
            serve(sock, parts[0].decode('latin1'), client)

if __name__ == '__main__':
    main()
