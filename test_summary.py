import unittest
from events import field_summary

class SummaryTest(unittest.TestCase):
    def test_diagnostic(self):
        packet=bytes.fromhex('00 05 0005 09 04 0001 02')
        self.assertEqual(field_summary(packet),('09/04/1=2',))
        self.assertEqual(field_summary(packet[:-1]),())
        packet=bytes.fromhex('00 23 000d 0000000000 02 02 0004 11111111')
        self.assertEqual(field_summary(packet),('02/02/4',))
        self.assertEqual(field_summary(packet[:-5]+b'\x05'+packet[-4:]),())

    def test_alert_enum(self):
        for value in range(256):
            packet=bytes.fromhex('00 05 0005 09 04 0001')+bytes([value])
            self.assertEqual(field_summary(packet),(f'09/04/1={value}',))
        self.assertEqual(field_summary(bytes.fromhex('00 05 0005 09 02 0001 ff')),('09/02/1',))
        self.assertEqual(field_summary(bytes.fromhex('00 05 0005 02 04 0001 ff')),('02/04/1',))

    def test_short_envelope(self):
        from events import short_header
        self.assertEqual(short_header(bytes.fromhex('a5 11 0000')),17)
        self.assertEqual(short_header(bytes.fromhex('42 00 0000')),0)
        self.assertIsNone(short_header(bytes.fromhex('42 00 0001')))
        self.assertIsNone(short_header(bytes(5)))

    def test_diag(self):
        from events import Diagnostic,inspect_diagnostic
        def read(p):return inspect_diagnostic(0,4000,0,0,p)
        for v in range(256):
            msg=bytes.fromhex('aa 05 0005 13 04 0001')+bytes([v])
            self.assertEqual(read(msg),Diagnostic("RX05/13",v))
            self.assertEqual(field_summary(msg),(f'13/04/1={v}',))
            self.assertEqual(read(bytes([v,0x24,0,0])),Diagnostic("RX24"))
        for address in [(1,4000,0,0),(0,1,0,0),(0,4000,1,0),(0,4000,0,1)]:
            self.assertIsNone(inspect_diagnostic(*address,msg))
        for bad in ['aa240001','aa24000000','aa250000','aa05000513020001fe',
                    'aa05000513040002fe','aa05000413040001fe','aa05000513040001',
                    'aa05000501040001fe','aa23000513040001fe']:
            self.assertIsNone(read(bytes.fromhex(bad)))
