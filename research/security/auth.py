from __future__ import annotations

import hashlib
import hmac
from typing import Protocol, runtime_checkable

from kardon.core.schemas import Command


@runtime_checkable
class CommandSigner(Protocol):
    """Сменный интерфейс подписи команд (HMAC-SHA256 / ГОСТ / ViPNet SIES)."""

    def sign(self, drone_id: str, tick: int, target_x: float, target_y: float) -> Command: ...

    def verify(self, cmd: Command) -> bool: ...

    def verify_detailed(
        self,
        cmd: Command,
        *,
        consume_tick: bool = True,
    ) -> tuple[bool, str]: ...


class CommandAuthenticator:
    def __init__(self, keys: dict[str, str]):
        self._keys = {drone_id: key.encode('utf-8') for drone_id, key in keys.items()}
        self._last_tick: dict[str, int] = {}

    def _make_signature(self, drone_id: str, tick: int, target_x: float, target_y: float) -> str:
        key = self._keys.get(drone_id)
        if key is None:
            raise KeyError(f'unknown drone_id: {drone_id}')
        payload = f'{drone_id}:{tick}:{target_x:.6f}:{target_y:.6f}'.encode('utf-8')
        return hmac.new(key, payload, hashlib.sha256).hexdigest()

    def sign(self, drone_id: str, tick: int, target_x: float, target_y: float) -> Command:
        sig = self._make_signature(drone_id, tick, target_x, target_y)
        return Command(
            drone_id=drone_id,
            tick=tick,
            target_x=target_x,
            target_y=target_y,
            signature=sig,
        )

    def verify_detailed(
        self,
        cmd: Command,
        *,
        consume_tick: bool = True,
    ) -> tuple[bool, str]:
        if cmd.drone_id not in self._keys:
            return False, 'unknown_drone'
        expected = self._make_signature(cmd.drone_id, cmd.tick, cmd.target_x, cmd.target_y)
        if not hmac.compare_digest(cmd.signature, expected):
            return False, 'bad_hmac'
        if cmd.tick <= self._last_tick.get(cmd.drone_id, -1):
            return False, 'replay'
        if consume_tick:
            self._last_tick[cmd.drone_id] = cmd.tick
        return True, 'ok'

    def verify(self, cmd: Command) -> bool:
        ok, _ = self.verify_detailed(cmd, consume_tick=True)
        return ok