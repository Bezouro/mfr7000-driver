from unittest import TestCase
from events import interpret, Observation

def sample(fmt,body):
    return bytes([fmt])+len(body).to_bytes(2,'big')+body+bytes(9)
def decode(msg):
    return interpret(0,4000,0,0,msg)

class Events(TestCase):
    def test_position(self):
        for v in (0,1):
            expected=Observation(('locked','unlocked')[v])
            self.assertEqual(decode(sample(35,bytes(5)+bytes([8,1,0,1,v]))),expected)
            self.assertEqual(decode(sample(5,bytes([47,4,0,1,1-v]))),expected)
    def test_inside(self):
        msg=sample(35,bytes(5)+bytes([7,2,0,4])+bytes(4))
        self.assertEqual(decode(msg),Observation(None,True))
        self.assertIsNone(interpret(260,4000,0,0,msg))
        for n in range(len(msg)):
            self.assertIsNone(decode(msg[:n]))
    def test_unknown_or_malformed(self):
        field=bytes([8,1,0,1,1])
        for body in [field+field,field[:-1],bytes([8,1,0,1,2]),bytes([99,1,0,1,1])]:
            self.assertIsNone(decode(sample(35,bytes(5)+body)))
        self.assertIsNone(decode(sample(5,bytes([57,1,0,1,1]))))
    def test_plain_7000(self):
        from events import interpret_plain
        for body,fmt,expected in [
            (bytes(5)+bytes([7,2,0,4])+bytes(4),35,Observation(None,True)),
            (bytes(5)+bytes([8,1,0,1,1]),35,Observation('unlocked')),
            (bytes([47,4,0,1,1]),5,Observation('locked'))]:
            msg=bytes([42])+sample(fmt,body)[:-9]
            self.assertEqual(interpret_plain(0,4000,0,0,msg),expected)
            self.assertIsNone(interpret_plain(0,4000,0,0,msg+bytes(9)))
            self.assertIsNone(interpret_plain(0,4000,1,0,msg))
            for i in range(len(msg)):
                self.assertIsNone(interpret_plain(0,4000,0,0,msg[:i]))
