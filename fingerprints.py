"""Local LC0001 slot mapping. Store only numeric enrollment metadata."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


def valid_id(n):
    return type(n) is int and 1 <= n <= 998


def unique_group(slot, pairs):
    groups = {g for s, g in pairs if s == slot and valid_id(g)}
    return next(iter(groups)) if valid_id(slot) and len(groups) == 1 else None


def read_private(path):
    if path.is_symlink():
        raise ValueError('unsafe path')
    if not path.exists():
        return None
    info = path.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o077 or not path.is_file():
        raise ValueError('unsafe file')
    record = json.loads(path.read_bytes())
    if not isinstance(record, dict):
        raise ValueError('invalid record')
    return record


def sync_fingerprints(peer, base=None):
    """Called with exclusive serial ownership. Never export the source mailbox."""
    if not re.fullmatch(r'0x[0-9a-f]{16}',peer) or int(peer,16) in (0,2**64-1):
        return set()
    directory = (base or Path.home()/'.local/share/mfr7000') / hashlib.sha256(peer.encode()).hexdigest()
    if not directory.exists():
        return set()
    info = directory.stat()
    if directory.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
        return set()
    reset = read_private(directory/'intelbras_mfr_reset_fence.json')
    generation = 0
    if reset is not None:
        if reset.get('ieee_addr') != peer or reset.get('phase') != 'applied':
            return set()
        generation = reset['new_generation']
    row = read_private(directory/'intelbras_mfr_credential_evidence.json')
    if not row or row.get('ieee_addr') != peer or row.get('generation') != generation:
        return set()
    path = directory/'fingerprints-v1.json'
    old = read_private(path)
    pairs = set()
    if old and old.get('generation') == generation:
        for slot, group in old['pairs']:
            if not valid_id(slot) or not valid_id(group):
                return set()
            pairs.add((slot,group))
    action = row.get('action')
    if row.get('kind') == 'bio' or action == 'group_delete':
        if row.get('state') not in ('confirmed','acknowledged'):
            return set()
        slot, group = row['slot'], row['group_id']
        if not valid_id(group):
            return set()
        if action == 'group_delete':
            pairs = {(s,g) for s,g in pairs if g != group}
        elif valid_id(slot) and action == 'enroll':
            pairs.add((slot,group))
        elif valid_id(slot) and action == 'delete':
            pairs.discard((slot,group))
        else:
            return set()
        new = dict(generation=generation,pairs=sorted(map(list,pairs)))
        if old != new:
            with tempfile.NamedTemporaryFile(mode='w',dir=directory,delete=False) as f:
                json.dump(new,f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(f.name,path)
    return pairs
