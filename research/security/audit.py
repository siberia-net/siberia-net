import hashlib
import json

class AuditLog:
    def __init__(self):
        self.entries: list[dict] = []

    def _calc_hash(self, prev_hash: str, tick: int, event: str, data: dict) -> str:
        raw = json.dumps(
            {'prev': prev_hash, 'tick': tick, 'event': event, 'data': data},
            sort_keys=True,
        ).encode('utf-8')
        return hashlib.sha256(raw).hexdigest()

    def record(self, tick: int, event: str, data: dict) -> dict:
        prev_hash = self.entries[-1]['hash'] if self.entries else '0' * 64
        entry_hash = self._calc_hash(prev_hash, tick, event, data)
        entry = {
            'tick': tick,
            'event': event,
            'data': dict(data),
            'prev_hash': prev_hash,
            'hash': entry_hash,
        }
        self.entries.append(entry)
        return entry

    def verify_chain(self) -> bool:
        prev_hash = '0' * 64
        for entry in self.entries:
            if entry['prev_hash'] != prev_hash:
                return False
            expected = self._calc_hash(prev_hash, entry['tick'], entry['event'], entry['data'])
            if entry['hash'] != expected:
                return False
            prev_hash = entry['hash']
        return True