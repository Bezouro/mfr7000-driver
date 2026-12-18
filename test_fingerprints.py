import hashlib,json,tempfile,unittest
from pathlib import Path
from events import interpret_plain
from fingerprints import sync_fingerprints,unique_group

class Fingerprints(unittest.TestCase):
    def test_reference(self):
        for ref in (0,1,3,259,998,999,65539,4294967295):
            body=bytes.fromhex('0123000d000000000001020004')+ref.to_bytes(4,'big')
            obs=interpret_plain(0,4000,0,0,body)
            self.assertEqual(obs.fingerprint_slot,ref if 1<=ref<=998 else None)
            self.assertIsNone(interpret_plain(0,4000,0,0,body[:-1]))
            self.assertIsNone(interpret_plain(0,4000,0,0,body[:10]+b'\x01'+body[11:]))
            self.assertIsNone(interpret_plain(0,4000,0,0,body[:9]+b'\x02'+body[10:]).fingerprint_slot)

    def test_slots(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            peer='0x0000000000000001'
            folder=base/hashlib.sha256(peer.encode()).hexdigest()
            folder.mkdir(mode=0o700)
            def update(action='enroll',group=5,kind='bio',state='confirmed',gen=0):
                path=folder/'intelbras_mfr_credential_evidence.json'
                path.write_text(json.dumps(dict(ieee_addr=peer,generation=gen,kind=kind,state=state,action=action,slot=3,group_id=group)))
                path.chmod(0o600)
                return sync_fingerprints(peer,base)
            pairs=update()
            self.assertEqual(unique_group(3,pairs),5)
            self.assertIsNone(unique_group(4,pairs))
            self.assertEqual(update(kind='rfid'),pairs)
            self.assertFalse(update(state='pending'))
            self.assertIsNone(unique_group(3,update(group=6)))
            self.assertEqual(update('delete',6),pairs)
            self.assertFalse(update('group_delete'))
            self.assertFalse(update(gen=1))
            self.assertFalse(sync_fingerprints('0x0000000000000002',base))
