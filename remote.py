"""LC0001 bench driver. One instance per authenticated pairing.
Protocol observations: intelbras-mfr issue 4 and experimental/mfr7000 (7a6ce02).
No imported credentials, automatic enrollment, blind retries or persistent secrets.
"""
import secrets
import time
from datetime import datetime
from zoneinfo import ZoneInfo

VOLUMES = tuple('volume'+str(n) for n in range(4))

class Session:
    def __init__(self):
        self.volume_until=0
        self._seq=secrets.randbelow(127)
        self._secret=None
        self._start=0
        self._expiry=0
        self._deadline=0
        self._clock_at=None
        self._used=False
        self.registered=False
        self.pending=None
        self.delivery=False
        self.accepted=False
        self.motion=None
        self.result='idle'
        self._aps=None
        self._clock_until=0

    def expire(self,ts):
        if self._secret is not None:
            now=int(time.time())
            if ts>=self._expiry or not self._start<=now<self._start+1800:
                self.close()
                self.result='expired'
        if self.pending and ts>=self._deadline:
            self._finish('volume_unconfirmed' if self.pending in VOLUMES else 'uncertain')

    def close(self):
        self.volume_until=0
        if self._secret is not None:
            self._secret[:]=bytes(len(self._secret))
        self._secret=None
        self.pending=None
        self.registered=False
        self._clock_at=None
        self.result='closed'

    def begin(self,action,model,ts):
        self.expire(ts)
        if model!='LC0001' or self.pending or action not in ('clock','authorize','lock','unlock')+VOLUMES:
            raise ValueError('not ready')
        if self.result=='uncertain' and action!='lock':
            raise ValueError('review outcome first')
        epoch=int(time.time())
        if not 1577836800<=epoch<=4102443000:
            raise ValueError('invalid clock')
        self._seq=self._seq%127+1
        if action in VOLUMES:
            if ts+15>=self.volume_until and (not self.registered or ts+15>=self._expiry):raise ValueError('inactive')
            data=bytes([self._seq,4,0,5,0x13,4,0,1,int(action[-1])])
        elif action=='clock':
            offset=int(datetime.fromtimestamp(epoch,ZoneInfo('America/Sao_Paulo')).utcoffset().total_seconds())
            data=bytes([self._seq,0x24,0,8])+epoch.to_bytes(4,'big')+(epoch+offset).to_bytes(4,'big')
            self._clock_at=None
        else:
            if action=='authorize':
                if self._used or self._clock_at is None or ts>=self._clock_until:
                    raise ValueError('requires recent clock delivery and fresh pairing')
                self._used=True
                self._start=epoch
                self._expiry=ts+1800
                self._secret=bytearray(str(10000000+secrets.randbelow(90000000)),'ascii')
                op=0x30
                content=bytes([1,0,1])+epoch.to_bytes(4,'big')+(epoch+1800).to_bytes(4,'big')+b'\xff\xff'+self._secret
            else:
                if not self.registered or self._secret is None or ts+15>=self._expiry:
                    raise ValueError('no current authorization')
                op=0x31
                content=bytes([int(action=='unlock'),0,1])+self._secret+b'\0\1'
            data=bytes([self._seq,4,0,4+len(content),op,0,0,len(content)])+content
        self._aps=None
        self.delivery=self.accepted=False
        self.motion=None
        self.pending=action
        self.result='submitted'
        self._deadline=ts+(45 if action in VOLUMES else 15)
        return data

    def _finish(self,result):
        if self.pending=='authorize' and result!='registered':
            self.close()
        self.result=result
        self.pending=None

    def transport(self,line,ts):
        self.expire(ts)
        if not self.pending:return
        if line[0]=='XQUEUE' and len(line)==3:
            if line[1]!='1':
                self._finish('not_queued')
                return
            self._aps=int(line[2])
        elif line[0]=='XACK' and len(line)==2 and int(line[1])==self._aps:
            self.delivery=True
            if self.pending=='clock':
                self._clock_at=ts
                self._clock_until=ts+180
                self._finish('clock_delivered')
                return
            self._check()

    def _check(self):
        if not self.delivery or not self.accepted:return
        if self.pending in VOLUMES:
            self._finish('volume_reported')
        elif self.pending=='authorize':
            self.registered=True
            self._finish('registered')
        elif self.motion=={'lock':'locked','unlock':'unlocked'}.get(self.pending):
            self._finish('motion_reported')
        else:self.result='accepted_waiting_motion'

    def receive(self,data,obs,ts):
        """Feed verified, deduplicated EP0 messages only. Never log the payload."""
        self.expire(ts)
        if not self.pending or self._aps is None or self.pending=='clock':return
        if self.pending in VOLUMES:
            if len(data)==9 and data[1:]==bytes([5,0,5,0x13,4,0,1,int(self.pending[-1])]):
                self.accepted=True
                self._check()
            return
        op=0x30 if self.pending=='authorize' else 0x31
        if len(data)==11 and data[1:8]==bytes([5,0,7,op,0,0,3]) and data[9:]==b'\0\1':
            if data[8]!=0:
                self._finish('refused')
                return
            self.accepted=True
            self._check()
        elif self.pending in ('lock','unlock') and obs:
            if obs.internal_actuation or obs.method:
                self._finish('local_intervention')
            elif obs.mechanism=='abnormal':
                self._finish('abnormal')
            elif obs.mechanism and self.accepted:
                self.motion=obs.mechanism
                self._check()
