import unittest
from events import interpret_plain

class Access(unittest.TestCase):
    def test_methods(self):
        for dp,ref,method in [(2,0,'administrator_pin'),(2,1,'keypad'),(3,1,'temporary_pin'),(4,1,'dynamic_pin'),(3,2,None),(0x29,1,None)]:
            body=bytes([1,35,0,13])+bytes(5)+bytes([dp,2,0,4,0,0,0,ref])
            event=interpret_plain(0,4000,0,0,body)
            self.assertEqual(event.method if event else None,method)
            self.assertIsNone(interpret_plain(0,4000,0,1,body))
