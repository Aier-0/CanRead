#!/usr/bin/env python3
import argparse
import os
import queue
import threading
import subprocess
import shutil
import uuid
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


class LivePipe:
    """Independent bounded writer: a slow viewer cannot stall disk capture."""
    def __init__(self, header, executable=None):
        import win32pipe, win32file
        self.api = win32file
        self.name = r"\\.\pipe\CanRead-" + uuid.uuid4().hex
        self.pipe = win32pipe.CreateNamedPipe(
            self.name,
            win32pipe.PIPE_ACCESS_OUTBOUND,
            win32pipe.PIPE_TYPE_BYTE | win32pipe.PIPE_READMODE_BYTE | win32pipe.PIPE_WAIT,
            1, 65536, 65536, 0, None)
        # CreateNamedPipe needs the same name passed to Wireshark.
        self.queue = queue.Queue(maxsize=8192)
        self.dropped = 0
        self.error = None
        self.header = header
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        try:
            self.process = subprocess.Popen([executable, '-k', '-i', self.name])
        except Exception:
            self.close()
            raise

    def run(self):
        import win32pipe, pywintypes
        try:
            try:
                win32pipe.ConnectNamedPipe(self.pipe, None)
            except pywintypes.error as exc:
                if exc.winerror != 535:
                    raise
            self.api.WriteFile(self.pipe, self.header)
            while True:
                item = self.queue.get()
                if item is None:
                    break
                self.api.WriteFile(self.pipe, item)
        except Exception as exc:
            self.error = str(exc)

    def write(self, data):
        if self.error:
            self.dropped += 1
            return
        try:
            self.queue.put_nowait(data)
        except queue.Full:
            self.dropped += 1

    def close(self):
        # Closing the handle also terminates the pipe stream for Wireshark.
        try:
            self.queue.put_nowait(None)
        except queue.Full:
            pass
        self.thread.join(timeout=0.5)
        self.api.CloseHandle(self.pipe)


def find_wireshark():
    found = shutil.which('Wireshark.exe')
    if found:
        return found
    for root in (os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)')):
        if root:
            candidate = Path(root) / 'Wireshark' / 'Wireshark.exe'
            if candidate.is_file():
                return str(candidate)
    raise RuntimeError('Wireshark not found; use --wireshark PATH')


class Capture:
    def __init__(self, path):
        self.file = open(path, 'xb')
        self.header = block(0x0A0D0D0A, struct.pack('<IHHq', 0x1A2B3C4D, 1, 0, -1))
        # LINKTYPE_CAN_SOCKETCAN, microsecond timestamps (default PCAPNG).
        self.header += block(1, struct.pack('<HHI', 227, 0, 16))
        self.file.write(self.header)
        self.live = None

    def write(self, frame, stamp):
        data = block(6, struct.pack('<IIIII', 0, stamp >> 32, stamp & 0xffffffff, 16, 16) + frame)
        self.file.write(data)
        if self.live:
            self.live.write(data)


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
    parser=argparse.ArgumentParser(description='CanRead - Windows')
    parser.add_argument('--port', help='Ex.: COM3')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--wireshark')
    parser.add_argument('--baud', type=int, default=921600)
    parser.add_argument('--bitrate', type=int, choices=[125,250,500,1000], default=250)
    args=parser.parse_args()
    port=args.port or choose_port()
    path=args.output or Path('capturas') / datetime.now().strftime('CanRead_%Y%m%d_%H%M%S.pcapng')
    path.parent.mkdir(parents=True, exist_ok=True)
    esp=serial.Serial(port,args.baud,timeout=.1,write_timeout=1,rtscts=False,dsrdtr=False)
    reader=Reader(esp)
    capture=None
    count=bad=0
    diag={}
    last_debug=None
    try:
        time.sleep(2)
        esp.reset_input_buffer()
        reader.command(b'C', allow_nack=True)
        reader.command({125:b'S4',250:b'S5',500:b'S6',1000:b'S8'}[args.bitrate])
        reader.command(b'Z0')
        capture=Capture(path)
        if args.live:
            capture.live = LivePipe(capture.header, args.wireshark or find_wireshark())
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
                print('CanRead - CAN DEBUG MONITOR\n'+'='*48)
                print(f'ESP32: {port} | CAN: {args.bitrate} kbit/s\nArquivo: {path.resolve()}')
                print(f'Quadros gravados: {count} | Invalidos: {bad} | Tempo: {now-started:.1f}s')
                states={'-1':'DRIVER DESLIGADO','0':'STOPPED','1':'RUNNING','2':'BUS-OFF','3':'RECOVERING'}
                print('\nEstado:',states.get(diag.get('STATE'),'SEM DIAGNOSTICO'))
                for key in ('RX','TXERR','RXERR','BUSERR','MISSED','OVERRUN','PENDING','SERIALDROP','WRITEERR'):
                    print(f'{key:12}: {diag.get(key,"---")}')
                if now-(last_debug if last_debug is not None else started)>6:
                    print('AVISO: sem diagnosticos recentes do ESP32')
                if capture.live:
                    print(f'Live dropped: {capture.live.dropped} | Error: {capture.live.error or "none"}')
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
            if capture.live:
                capture.live.close()
            print(f'Captura: {path.resolve()} | {count} quadros | {bad} invalidos')


if __name__=='__main__':
    try:
        main()
    except (OSError,RuntimeError,serial.SerialException) as e:
        print(f'Erro: {e}')
        raise SystemExit(1)
