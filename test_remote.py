from remote import Session
from events import Observation
import unittest
from unittest.mock import patch

@patch('remote.time.time',return_value=1800000000)
class RemoteTests(unittest.TestCase):
 def setUp(self):
  self.r=Session()
 def start(self):
  r=self.r
  self.assertEqual(len(r.begin('clock','LC0001',1)),12)
  r.transport('XQUEUE 1 98'.split(),1)
  r.transport('XACK 98'.split(),2)
  self.assertEqual(r.result,'clock_delivered')
  p=r.begin('authorize','LC0001',4)
  self.assertEqual(len(p),29)
  self.assertEqual(int.from_bytes(p[15:19],'big')-int.from_bytes(p[11:15],'big'),1800)
  r.transport('XQUEUE 1 99'.split(),4)
 def approve(self):
  self.start()
  self.r.receive(bytes.fromhex('aa05000730000003000001'),None,5)
  self.assertFalse(self.r.registered)
  self.r.transport('XACK 99'.split(),6)
  self.assertTrue(self.r.registered)
 def test_no_implicit_registration(self,_):
  for op in ('lock','authorize','unlock','bogus'):
   with self.assertRaises(ValueError):self.r.begin(op,'LC0001',1)
  with self.assertRaises(ValueError):self.r.begin('clock','other',1)
 def test_refusal(self,_):
  self.start()
  self.r.receive(bytes.fromhex('0005000730000003030001'),None,5)
  self.assertEqual(self.r.result,'refused')
  self.assertIsNone(self.r._secret)
 def test_timeout(self,_):
  self.start()
  self.r.transport('XACK 100'.split(),5)
  self.r.expire(20)
  self.assertEqual(self.r.result,'uncertain')
  self.assertFalse(self.r.registered)
 def test_sequence(self,_):
  self.approve()
  r=self.r
  for i,op in enumerate(('unlock','lock')):
   t=10+i*10
   self.assertEqual(len(r.begin(op,'LC0001',t)),21)
   with self.assertRaises(ValueError):r.begin(op,'LC0001',t)
   r.transport('XQUEUE 1 101'.split(),t)
   r.transport('XACK 101'.split(),t+1)
   r.receive(bytes.fromhex('0105000731000003000001'),None,t+2)
   self.assertEqual(r.result,'accepted_waiting_motion')
   r.receive(b'',Observation(('unlocked','locked')[i]),t+3)
   self.assertEqual(r.result,'motion_reported')
  r.expire(1805)
  self.assertFalse(r.registered)
  self.assertIsNone(r._secret)
 def test_no_optimistic(self,_):
  self.approve()
  r=self.r
  r.begin('unlock','LC0001',9)
  r.transport('XQUEUE 1 111'.split(),9)
  r.receive(b'',Observation('unlocked'),10)
  r.receive(bytes.fromhex('aa05000731000003000001'),None,11)
  r.transport('XACK 111'.split(),12)
  r.expire(25)
  self.assertEqual(r.result,'uncertain')
