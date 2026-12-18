import unittest
from mfr7000 import MFR7000
from events import Observation,inspect_rx05
class Priority(unittest.TestCase):
 def test_precedence(self):
  m=MFR7000()
  m.update(1,257,0,48,1)
  self.assertEqual(m.lock,'locked')
  m.observe(Observation('unlocked'),'RX23',5)
  m.update(1,257,0,48,1)
  self.assertEqual((m.lock,m.standard_lock),('unlocked','locked'))
  m.observe(Observation('locked'),'RX05',4)
  self.assertEqual(m.lock,'unlocked')
  m.observe(Observation('abnormal'),'RX05',6)
  self.assertEqual(m.lock,'abnormal')
  m.observe(Observation('locked'),'RX05',7)
  self.assertEqual(m.lock,'locked')
 def test_timing(self):
  for delay,expected in [(0.1,'turn'),(5,'button'),(3,None),(12,None)]:
   m=MFR7000()
   m.observe(Observation(None,True),'RX23',5)
   for fmt in ('RX23','RX05'):m.observe(Observation('unlocked'),fmt,5+delay)
   self.assertEqual(m.method_hint,expected)
   m.observe(Observation('locked'),'RX05',20)
   self.assertIsNone(m.method_hint)
 def test_rx05(self):
  p=bytes([1,5,0,8,10,2,0,4,0,0,0,90])
  def read(data):return inspect_rx05(0,4000,0,0,data)
  self.assertEqual(read(p).possible_percent,90)
  for i in range(len(p)):self.assertIsNone(read(p[:i]))
  self.assertIsNone(read(p[:-1]+bytes([101])).possible_percent)
  self.assertIsNone(read(p[:4]+bytes([9])+p[5:]).possible_percent)
  self.assertIsNone(read(p[:7]+bytes([3])+p[8:]))
