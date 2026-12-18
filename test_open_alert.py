import unittest
from events import interpret_plain, Observation
from mfr7000 import MFR7000

def decode(raw):
    return interpret_plain(0,4000,0,0,bytes.fromhex(raw))

class OpenAlert(unittest.TestCase):
    def test_exact_envelope(self):
        self.assertEqual(decode('00 05 0005 09 04 0001 0b'), Observation(door_open_alert=True))
        for x in ('00 05 0005 09 04 0001 07','00 05 0005 13 04 0001 0b',
                  '00 05 0005 09 02 0001 0b','00 05 0005 09 04 0002 0b',
                  '00 05 0005 09 04 0001 0b00','00 05 0005 09 04 0001'):
            self.assertIsNone(decode(x))

    def test_sequence(self):
        m=MFR7000()
        alert=Observation(door_open_alert=True)
        m.observe(Observation('unlocked'),'RX23',0)
        for i in range(6):
            m.observe(alert,'RX05',10+i*9.49)
        self.assertEqual(m.open_alert_count,6)
        self.assertTrue(m.open_alert_recent(60))
        self.assertFalse(m.open_alert_recent(73))
        self.assertIsNone(m.door_report)
        self.assertEqual(m.lock,'unlocked')
        m.observe(alert,'RX05',90)
        m.observe(alert,'RX05',99)
        m.observe(alert,'RX05',98)
        self.assertEqual((m.open_alert_series,m.open_alert_count),(2,2))
        m.update(1,257,3,48,1)
        self.assertTrue(m.open_alert_recent(100))
        m.observe(Observation('locked'),'RX05',101)
        self.assertFalse(m.open_alert_recent(102))
        self.assertEqual(m.last_open_alert,99)
