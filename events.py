"""Read-only event mapping for already verified and decoded MFR application data.

This module does not authenticate, decrypt, store or send messages. Never pass
radio ciphertext directly. No observation below establishes physical closure.
"""
from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class Observation:
    mechanism: Optional[str] = None
    inside_handle: bool = False  # Legacy field for DP07, does not identify which control.
    method: Optional[str] = None
    door_open_alert: bool = False
    fingerprint_slot: Optional[int] = None

    @property
    def internal_actuation(self) -> bool:
        return self.inside_handle

def interpret(profile: int, cluster: int, source_ep: int, destination_ep: int,
              message: bytes) -> Optional[Observation]:
    if (profile, cluster, source_ep, destination_ep) != (0, 4000, 0, 0):
        return None
    if not isinstance(message, bytes) or not 16 <= len(message) <= 512:
        return None
    # The integrity trailer must have been verified upstream.
    return _fields(profile,cluster,source_ep,destination_ep,message[:-9])

def _fields(profile,cluster,source_ep,destination_ep,message):
    if (profile,cluster,source_ep,destination_ep) != (0,4000,0,0):
        return None
    end = len(message)
    if int.from_bytes(message[1:3], 'big') != end - 3:
        return None
    if message[0] == 5:
        if message[3:]==bytes((0x09,0x04,0,1,0x0b)):
            return Observation(door_open_alert=True)
        if end != 8 or message[3:7] != bytes((47,4,0,1)):
            return None
        state = {0:'unlocked', 1:'locked', 2:'abnormal'}.get(message[7])
        return Observation(state) if state else None
    if message[0] != 35 or end < 8:
        return None
    fingerprint_slot = None
    cursor = 8
    state, handle, method = None, False, None
    while cursor < end:
        if end - cursor < 4:
            return None
        field, kind, hi, lo = message[cursor:cursor+4]
        size = hi * 256 + lo
        cursor += 4
        if size > end - cursor:
            return None
        if field == 8:
            if (kind,size) != (1,1) or state is not None or message[cursor] > 1:
                return None
            state = ('locked','unlocked')[message[cursor]]
        elif field in (1,2,5):
            if size != 4 or handle or method:
                return None
            method = {1:'fingerprint',2:'keypad',5:'tag'}[field]
            if field==1:
                if kind!=2:return None
                ref=int.from_bytes(message[cursor:cursor+4],'big')
                if 1<=ref<=998:fingerprint_slot=ref
            if field==2 and kind==2 and message[cursor:cursor+4]==bytes(4):
                method='administrator_pin'
        elif field in (3,4):
            if (kind,size)!=(2,4) or handle or method:return None
            if message[cursor:cursor+4]==bytes((0,0,0,1)):
                method={3:'temporary_pin',4:'dynamic_pin'}[field]
        elif field == 7:
            if (kind,size) != (2,4) or handle or method:
                return None
            handle = True
        cursor += size
    return Observation(state,handle,method,fingerprint_slot=fingerprint_slot) if state or handle or method else None

def interpret_plain(profile: int, cluster: int, source_ep: int, destination_ep: int,
                    payload: bytes) -> Optional[Observation]:
    """MFR 7000 candidate: NWK-verified plaintext, sequence byte and no trailer."""
    if not isinstance(payload,bytes) or not 8 <= len(payload) <= 503:
        return None
    if int.from_bytes(payload[2:4],'big') != len(payload)-4:
        return None
    return _fields(profile,cluster,source_ep,destination_ep,payload[1:])

@dataclass(frozen=True)
class Field12:
    opcode: int
    kind: int
    possible_percent: Optional[int]

def inspect_rx05(profile, cluster, source_ep, destination_ep, payload):
    """Whitelisted diagnostics for a verified plaintext RX05 envelope. No raw values."""
    if (profile,cluster,source_ep,destination_ep)!=(0,4000,0,0):
        return None
    if not isinstance(payload,bytes) or len(payload)!=12:
        return None
    if payload[1:4]!=bytes([5,0,8]) or payload[6:8]!=bytes([0,4]):
        return None
    op,kind=payload[4:6]
    percent=None
    if (op,kind)==(10,2):
        value=int.from_bytes(payload[8:12],'big')
        if 0<=value<=100:
            percent=value
    return Field12(op,kind,percent)

def field_summary(payload):
    """Validated MFR plaintext only. Exclude identifiers and credential values."""
    if not isinstance(payload,bytes) or not 8<=len(payload)<=503:
        return ()
    if int.from_bytes(payload[2:4],'big')!=len(payload)-4:
        return ()
    pos={5:4,35:9}.get(payload[1])
    if pos is None:return ()
    diag=_diagnostic_body(payload)
    fields=[]
    while pos<len(payload):
        if pos+4>len(payload):return ()
        op,kind,hi,lo=payload[pos:pos+4]
        size=hi*256+lo
        pos+=4
        if pos+size>len(payload):return ()
        label=f'{op:02X}/{kind:02X}/{size}'
        if diag or (size==1 and op in (8,9,0x2f,0x39) and payload[pos]<=4):
            label+=f'={payload[pos]}'
        fields.append(label)
        pos+=size
    if payload[1]==5 and len(fields)!=1:return ()
    return tuple(fields)

def short_header(payload):
    """Return opcode only for zero-length MFR envelopes, excluding the sequence."""
    if isinstance(payload, bytes) and len(payload)==4 and payload[2:]==bytes(2):
        return payload[1]
    return None

@dataclass(frozen=True)
class Diagnostic:
    """Structure observed on EP0. No inferred contact state or alarm cause."""
    name: str
    value: Optional[int] = None

def inspect_diagnostic(profile, cluster, source_ep, destination_ep, payload):
    """Only call on authenticated plaintext after transport deduplication."""
    if (profile,cluster,source_ep,destination_ep)!=(0,0x0fa0,0,0):
        return None
    return _diagnostic_body(payload)

def _diagnostic_body(payload):
    if short_header(payload)==0x24:
        return Diagnostic("RX24")
    if not isinstance(payload,bytes) or len(payload)!=9:
        return None
    if payload[1:4]!=b'\x05\x00\x05' or payload[5:8]!=b'\x04\x00\x01':
        return None
    code=payload[4]
    if code in (0x13,0x09):
        return Diagnostic(f"RX05/{code:02X}",payload[8])
    return None
