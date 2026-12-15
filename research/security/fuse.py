from __future__ import annotations

from dataclasses import dataclass

from kardon.core.schemas import Command, DroneState
from research.security.anomaly import AnomalyDetector
from research.security.audit import AuditLog
from research.security.auth import CommandAuthenticator
from research.security.consensus import ConsensusReport, SwarmConsensus
from research.security.trust import TrustManager


@dataclass
class FuseStatus:
    drone_id: str
    tripped: bool = False
    reason: str | None = None
    tripped_at_tick: int | None = None
    last_heartbeat_tick: int = -1
    first_seen_tick: int | None = None


class SafetyFuse:
    def __init__(
        self,
        trust: TrustManager,
        auth: CommandAuthenticator,
        anomaly: AnomalyDetector,
        consensus: SwarmConsensus | None = None,
        audit: AuditLog | None = None,
        ttl_ticks: int = 10,
        anomaly_penalty: str = "gps_jump",
        consensus_penalty: str = "gps_jump",
    ) -> None:
        self.trust = trust
        self.auth = auth
        self.anomaly = anomaly
        self.consensus = consensus
        self.audit = audit or AuditLog()
        self.ttl_ticks = int(ttl_ticks)
        self.anomaly_penalty = anomaly_penalty
        self.consensus_penalty = consensus_penalty
        self._fuses: dict[str, FuseStatus] = {}

    def _status(self, drone_id: str) -> FuseStatus:
        st = self._fuses.get(drone_id)
        if st is None:
            st = FuseStatus(drone_id=drone_id)
            self._fuses[drone_id] = st
        return st

    def is_tripped(self, drone_id: str) -> bool:
        return self._status(drone_id).tripped

    def trip(self, drone_id: str, tick: int, reason: str) -> FuseStatus:
        st = self._status(drone_id)
        if not st.tripped:
            st.tripped = True
            st.reason = reason
            st.tripped_at_tick = tick
            while self.trust.get_level(drone_id) != "revoked":
                self.trust.penalize(drone_id, reason)
            self.audit.record(tick, "fuse_tripped", {"drone_id": drone_id, "reason": reason})
        return st

    def reset(self, drone_id: str, tick: int) -> None:
        self.trust.reset_drone(drone_id)
        self._fuses[drone_id] = FuseStatus(drone_id=drone_id)
        self.audit.record(tick, "fuse_reset", {"drone_id": drone_id})

    def heartbeat(self, drone_id: str, tick: int) -> None:
        self._status(drone_id).last_heartbeat_tick = tick

    def validate_command(self, cmd: Command, current_tick: int) -> tuple[bool, str]:
        drone_id = cmd.drone_id
        st = self._status(drone_id)

        if st.tripped:
            return False, f"fuse_tripped:{st.reason}"

        ok, reason = self.auth.verify_detailed(cmd, consume_tick=False)
        if not ok:
            self.trust.penalize(drone_id, reason)
            self.audit.record(current_tick, "auth_failed", {"drone_id": drone_id, "reason": reason})
            if self.trust.get_level(drone_id) == "revoked":
                self.trip(drone_id, current_tick, "trust_revoked")
            return False, reason

        if self.trust.get_level(drone_id) == "revoked":
            self.trip(drone_id, current_tick, "trust_revoked")
            return False, "trust_revoked"

        self.heartbeat(drone_id, current_tick)
        return True, "ok"

    def check_state(self, state: DroneState) -> bool:
        drone_id = state.drone_id
        st = self._status(drone_id)
        if st.tripped:
            return False

        if st.first_seen_tick is None:
            st.first_seen_tick = state.tick

        if self.anomaly.check(state):
            score = self.trust.penalize(drone_id, self.anomaly_penalty)
            self.audit.record(
                state.tick,
                "anomaly_detected",
                {
                    "drone_id": drone_id,
                    "reason": self.anomaly_penalty,
                    "trust_score": score,
                    "trust_level": self.trust.get_level(drone_id),
                },
            )
            if self.trust.get_level(drone_id) == "revoked":
                self.trip(drone_id, state.tick, "anomaly")
                return False

        last = st.last_heartbeat_tick if st.last_heartbeat_tick >= 0 else st.first_seen_tick
        if state.tick - last > self.ttl_ticks:
            self.trip(drone_id, state.tick, "deadman_timeout")
            return False

        return True

    def apply_consensus(self, report: ConsensusReport, tick: int) -> list[str]:
        if report is None:
            return []
        tripped: list[str] = []
        for drone_id in report.suspect_ids:
            self.trust.penalize(drone_id, self.consensus_penalty)
            self.audit.record(tick, "consensus_suspect", {"drone_id": drone_id})
            if self.trust.get_level(drone_id) == "revoked":
                self.trip(drone_id, tick, "consensus_spoofing")
                tripped.append(drone_id)
        return tripped