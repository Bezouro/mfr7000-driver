"""Portable, read-only driver for the MFR 7000 Zigbee Home Automation profile."""
from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class Read:
    endpoint: int
    cluster: int
    attribute: int

READS = {"door_report": Read(1, 0x0101, 3), "lock": Read(1, 0x0101, 0), "battery": Read(1, 0x0001, 0x21)}

@dataclass
class MFR7000:
    standard_lock: Optional[str] = None
    battery: Optional[float] = None

    # Raw report only. Do not infer physical closure from this device.
    door_report: Optional[str] = None

    mechanism: Optional[str] = None
    mechanism_format: Optional[str] = None
    method_hint: Optional[str] = None
    delay: Optional[float] = None
    _internal: Optional[float] = None
    _last: Optional[float] = None
    last_open_alert: Optional[float] = None
    open_alert_count: int = 0
    open_alert_series: int = 0
    _alert_interrupted: bool = False

    # UI freshness heuristic, based on ~9.5 s between reports. Never infers closure.
    ALERT_WINDOW = 15

    def open_alert_recent(self, now):
        return (self.last_open_alert is not None and not self._alert_interrupted
                and 0 <= now-self.last_open_alert < self.ALERT_WINDOW)


    @property
    def lock(self):
        return self.mechanism if self.mechanism is not None else self.standard_lock

    def observe(self, obs, fmt, now):
        """One instance per session. now is a monotonic receipt time in seconds."""
        if obs is None or fmt not in ('RX05','RX23'):
            return
        if self._last is not None and now<self._last:
            return
        self._last=now
        if obs.door_open_alert and fmt=='RX05':
            if self.open_alert_recent(now):
                self.open_alert_count+=1
            else:
                self.open_alert_series+=1
                self.open_alert_count=1
            self.last_open_alert=now
            self._alert_interrupted=False
            return
        if obs.mechanism in ('locked','unlocked') and obs.mechanism!=self.mechanism:
            self._alert_interrupted=True
        if obs.internal_actuation or obs.method:
            self._internal=now if obs.internal_actuation else None
            self.method_hint=self.delay=None
        if obs.mechanism not in ('locked','unlocked','abnormal'):
            return
        if self.mechanism!=obs.mechanism or self._internal is not None:
            self.method_hint=self.delay=None
        self.mechanism=obs.mechanism
        self.mechanism_format=fmt
        if self.mechanism=='unlocked' and self._internal is not None:
            delta=now-self._internal
            if 0<=delta<=8:
                self.delay=round(delta,3)
                if delta<1:
                    self.method_hint='turn'
                elif 4<=delta<=6:
                    self.method_hint='button'
        self._internal=None

    def request(self, name: str) -> Read:
        """The host decides how to deliver this ZCL Read Attributes request."""
        return READS[name]

    def update(self, endpoint, cluster, attribute, data_type, value):
        """Call only with validated, authenticated HA attributes from this device."""
        spec = Read(endpoint, cluster, attribute)
        if spec == READS['door_report'] and data_type == 0x30:
            states = {0:'open',1:'closed',2:'jammed',3:'forced',4:'error',255:None}
            if value not in states:
                return None
            self.door_report=states[value]
            return 'door_report'
        if spec == READS['lock'] and data_type == 0x30:
            if value not in (0, 1, 2, 255):
                return None
            self.standard_lock = {0: 'not_fully_locked', 1: 'locked', 2: 'unlocked', 255: None}[value]
            return 'lock'
        if spec == READS['battery'] and data_type == 0x20:
            if not 0 <= value <= 200 and value != 255:
                return None
            self.battery = None if value == 255 else value / 2
            return 'battery'
        return None
