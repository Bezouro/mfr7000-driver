import unittest
from mfr7000 import MFR7000, Read
class TestDriver(unittest.TestCase):
    def test_reads(self):
        d=MFR7000()
        self.assertEqual(d.request('lock'),Read(1,257,0))
        self.assertEqual(d.request('battery'),Read(1,1,33))
        with self.assertRaises(KeyError): d.request('unlock')
    def test_values(self):
        d=MFR7000()
        for v,label in [(1,'locked'),(2,'unlocked'),(0,'not_fully_locked'),(255,None)]:
            self.assertEqual(d.update(1,257,0,48,v),'lock')
            self.assertEqual(d.lock,label)
        for v in [0,51,150,200,255]:
            d.update(1,1,33,32,v)
            self.assertEqual(d.battery,None if v==255 else v/2)
    def test_invalid(self):
        d=MFR7000()
        for item in [(2,1,33,32,50),(1,257,1,48,2),(1,1,33,32,210),(1,1,33,48,80)]:
            self.assertIsNone(d.update(*item))
    def test_later_battery_value_preserves_lock_state(self):
        d=MFR7000()
        d.update(1,1,33,32,180)
        self.assertEqual(d.battery,90)
        d.update(1,257,0,48,1)
        d.update(1,1,33,32,200)
        self.assertEqual((d.battery,d.lock),(100,'locked'))
    def test_door_is_independent(self):
        d=MFR7000()
        self.assertEqual(d.request('door_report'),Read(1,257,3))
        d.update(1,257,0,48,1)
        for v,expected in [(1,'closed'),(0,'open'),(255,None)]:
            self.assertEqual(d.update(1,257,3,48,v),'door_report')
            self.assertEqual((d.lock,d.door_report),('locked',expected))
        self.assertIsNone(d.update(1,257,3,48,9))
