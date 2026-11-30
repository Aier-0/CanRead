#!/usr/bin/env python3
import argparse
import os
import struct
import time
from pathlib import Path
from datetime import datetime
import serial
from serial.tools import list_ports


def block(kind, body):
    body += b'\0' * (-len(body) % 4)
    size = len(body) + 12
    return struct.pack('<II', kind, size) + body + struct.pack('<I', size)


class Capture:
    def __init__(self, path):
        self.file = open(path, 'xb')
        self.file.write(block(0x0A0D0D0A, struct.pack('<IHHq', 0x1A2B3C4D, 1, 0, -1)))
        # LINKTYPE_CAN_SOCKETCAN, microsecond timestamps (default PCAPNG).
        self.file.write(block(1, struct.pack('<HHI', 227, 0, 16)))

    def write(self, frame, stamp):
        self.file.write(block(6, struct.pack('<IIIII', 0, stamp >> 32, stamp & 0xffffffff, 16, 16) + frame))


def decode(line):
    if not line or line[:1] not in (b't', b'T', b'r', b'R'):
        raise ValueError('Not a CAN frame')
    extended = line[:1] in (b'T', b'R')
    remote = line[:1] in (b'r', b'R')
    n = 8 if extended else 3
    ident = int(line[1:1+n], 16)
    dlc = int(line[1+n:2+n], 16)
    if ident > (0x1fffffff if extended else 0x7ff) or dlc > 8:
        raise ValueError('Invalid ID/DLC')
    end = 2+n+(0 if remote else 2*dlc)
    if len(line) not in (end, end+4):
        raise ValueError('Invalid length')
    payload = bytes.fromhex(line[2+n:end].decode('ascii'))
    if len(payload) != (0 if remote else dlc):
        raise ValueError('Invalid payload')
    if len(line) == end+4:
        int(line[end:], 16)
    flags = ident | (0x80000000 if extended else 0) | (0x40000000 if remote else 0)
    return struct.pack('>IB3x8s', flags, dlc, payload)


def choose_port():
    ports = sorted(list_ports.comports(), key=lambda p:p.device)
    if not ports:
        raise RuntimeError('Nenhuma porta serial encontrada.')
    for i,p in enumerate(ports,1):
        print(f'[{i}] {p.device} - {p.description}')
    while True:
        s = input('Selecione a porta COM: ').strip()
        if s.isdigit() and 1 <= int(s) <= len(ports):
            return ports[int(s)-1].device


class Reader:
    def __init__(self, esp):
        self.esp = esp
        self.buf = bytearray()

    def read(self):
        data = self.esp.read(min(self.esp.in_waiting or 1, 8192))
        for b in data:
            if b in (13,7):
                line = bytes(self.buf).strip(b'\n')
                self.buf.clear()
                yield (b'\x07' if b == 7 else line, time.time_ns()//1000)
            else:
                self.buf.append(b)
                if len(self.buf)>4096:
                    self.buf.clear()

    def command(self, cmd, allow_nack=False):
        self.esp.write(cmd+b'\r')
        deadline = time.monotonic()+3
        while time.monotonic()<deadline:
            for line,_ in self.read():
                if line == b'':
                    return
                if line == b'\x07':
                    if allow_nack:
                        return
                    raise RuntimeError(f'ESP32 recusou {cmd!r}')
        raise RuntimeError(f'Sem resposta ao comando {cmd!r}')


def main():
    parser=argparse.ArgumentParser(description='Volvo FH2 CAN Analyzer - Windows')
    parser.add_argument('--port', help='Ex.: COM3')
    parser.add_argument('--output', type=Path)
    args=parser.parse_args()
    port=args.port or choose_port()
    path=args.output or Path('capturas') / datetime.now().strftime('FH2_%Y%m%d_%H%M%S.pcapng')
    path.parent.mkdir(parents=True, exist_ok=True)
    esp=serial.Serial(port,115200,timeout=.1,write_timeout=1,rtscts=False,dsrdtr=False)
    reader=Reader(esp)
    capture=None
    count=bad=0
    diag={}
    last_debug=None
    try:
        time.sleep(2)
        esp.reset_input_buffer()
        reader.command(b'C', allow_nack=True)
        reader.command(b'S5')
        capture=Capture(path)
        # O is listen-only ONLY because the existing firmware implements it that way.
        reader.command(b'O')
        started=time.monotonic()
        next_update=started
        while True:
            for line,stamp in reader.read():
                if line.startswith(b'@DBG,'):
                    diag=dict(part.split('=',1) for part in line.decode('ascii',errors='replace').split(',')[1:] if '=' in part)
                    last_debug=time.monotonic()
                elif line[:1] in (b't',b'T',b'r',b'R'):
                    try:
                        frame=decode(line)
                    except ValueError:
                        bad+=1
                        continue
                    capture.write(frame,stamp)
                    count+=1
            now=time.monotonic()
            if now>=next_update:
                capture.file.flush()
                os.system('cls' if os.name=='nt' else 'clear')
                print('VOLVO FH2 - CAN DEBUG MONITOR\n'+'='*48)
                print(f'ESP32: {port} | CAN: 250 kbit/s\nArquivo: {path.resolve()}')
                print(f'Quadros gravados: {count} | Invalidos: {bad} | Tempo: {now-started:.1f}s')
                states={'-1':'DRIVER DESLIGADO','0':'STOPPED','1':'RUNNING','2':'BUS-OFF','3':'RECOVERING'}
                print('\nEstado:',states.get(diag.get('STATE'),'SEM DIAGNOSTICO'))
                for key in ('RX','TXERR','RXERR','BUSERR','MISSED','OVERRUN','PENDING','SERIALDROP','WRITEERR'):
                    print(f'{key:12}: {diag.get(key,"---")}')
                if now-(last_debug if last_debug is not None else started)>6:
                    print('AVISO: sem diagnosticos recentes do ESP32')
                print('\nCtrl+C para encerrar')
                next_update=now+2
    except KeyboardInterrupt:
        print('\nEncerrando...')
    finally:
        try:
            esp.write(b'C\r')
        except (OSError,serial.SerialException):
            pass
        esp.close()
        if capture:
            capture.file.close()
            print(f'Captura: {path.resolve()} | {count} quadros | {bad} invalidos')


if __name__=='__main__':
    try:
        main()
    except (OSError,RuntimeError,serial.SerialException) as e:
        print(f'Erro: {e}')
        raise SystemExit(1)
