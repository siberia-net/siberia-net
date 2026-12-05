from __future__ import annotations

PENALTIES: dict[str, float] = {
    'bad_hmac': 25.0,
    'replay': 30.0,
    'unknown_drone': 25.0,
    'wrong_drone': 25.0,
    'geofence_violation': 20.0,
    'gps_jump': 70.0,
    'consensus_mismatch': 35.0
}

SAFE_ACTIONS = frozenset({'hold', 'land', 'rtl', 'status'})

_FULL = 80.0
_RESTRICTED = 40.0


class TrustManager:
    """Оценка доверия к борту: полный доступ, урезанные команды или отзыв."""

    def __init__(self, initial: float = 100.0):
        self._initial = float(initial)
        self._drones: dict[str, dict] = {}

    def _entry(self, drone_id: str) -> dict:
        entry = self._drones.get(drone_id)
        if entry is None:
            entry = {
                'score': self._initial,
                'violations': 0,
                'last_reason': None,
            }
            self._drones[drone_id] = entry
        return entry

    def get_score(self, drone_id: str) -> float:
        entry = self._drones.get(drone_id)
        if entry is None:
            return self._initial
        return float(entry['score'])

    def get_level(self, drone_id: str) -> str:
        score = self.get_score(drone_id)
        if score < _RESTRICTED:
            return 'revoked'
        if score < _FULL:
            return 'restricted'
        return 'full'

    def can_execute(self, drone_id: str, action: str) -> bool:
        level = self.get_level(drone_id)
        if level == 'full':
            return True
        if level == 'restricted':
            return action in SAFE_ACTIONS
        return False

    def penalize(self, drone_id: str, reason: str) -> float:
        entry = self._entry(drone_id)
        entry['score'] = max(0.0, float(entry['score']) - PENALTIES.get(reason, 20.0))
        entry['violations'] = int(entry['violations']) + 1
        entry['last_reason'] = reason
        return float(entry['score'])

    def reward_clean_tick(self, drone_id: str) -> float:
        entry = self._entry(drone_id)
        if self.get_level(drone_id) == 'revoked':
            return float(entry['score'])
        entry['score'] = min(self._initial, float(entry['score']) + 1.0)
        return float(entry['score'])

    def reset_drone(self, drone_id: str) -> None:
        self._drones[drone_id] = {
            'score': self._initial,
            'violations': 0,
            'last_reason': None,
        }

    def snapshot(self) -> dict[str, dict]:
        result: dict[str, dict] = {}
        for drone_id, entry in self._drones.items():
            level = self.get_level(drone_id)
            result[drone_id] = {
                'score': float(entry['score']),
                'level': level,
                'revoked': level == 'revoked',
                'violations': int(entry['violations']),
                'last_reason': entry['last_reason'],
            }
        return result
