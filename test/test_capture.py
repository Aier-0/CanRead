import sys
import unittest
import struct
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from can_bridge_windows import decode, Capture

class CaptureTests(unittest.TestCase):
    def test_standard(self):
        self.assertEqual(decode(b't1232ABCD'), struct.pack('>IB3x8s',0x123,2,b'\xab\xcd'))
    def test_extended(self):
        self.assertEqual(decode(b'T0CFF103D0'), struct.pack('>IB3x8s',0x8cff103d,0,b''))
    def test_remote(self):
        self.assertEqual(decode(b'R000001238'), struct.pack('>IB3x8s',0xc0000123,8,b''))
    def test_invalid(self):
        for line in (b't8000', b't1239', b't1232AA', b'TFFFFFFFF0'):
            with self.assertRaises(ValueError): decode(line)
    def test_pcapng(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'test.pcapng'
            c = Capture(path)
            c.write(decode(b't1230'),1234567)
            c.file.close()
            data = path.read_bytes()
            kinds = []
            while data:
                kind, size = struct.unpack_from('<II',data)
                self.assertEqual(struct.unpack_from('<I',data,size-4)[0],size)
                kinds.append(kind)
                data = data[size:]
            self.assertEqual(kinds,[0x0a0d0d0a,1,6])
