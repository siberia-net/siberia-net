import numpy as np
from kardon.core.schemas import DroneState


class AnomalyDetector:
    def __init__(
        self,
        max_speed: float = 0.005,
        max_drain: float = 1.5,
        max_charge: float = 20.0,
    ):
        self.max_speed = max_speed
        self.max_drain = max_drain
        self.max_charge = max_charge
        self._last_state: dict[str, DroneState] = {}
        self._model: object | None = None

    def fit(self, normal_samples: list[tuple[float, float]]) -> None:
        """Обучить модель, если scikit-learn доступен; иначе остаются правила."""
        try:
            from sklearn.ensemble import IsolationForest
        except ImportError:
            self._model = None
            return
        model = IsolationForest(contamination=0.01, random_state=42)
        model.fit(np.array(normal_samples, dtype=float))
        self._model = model

    def _violates_physics(self, prev: DroneState, curr: DroneState, speed: float, dbat: float) -> bool:
        if curr.tick <= prev.tick:
            return True
        if speed > self.max_speed * 1.5 + 1e-6:
            return True
        if prev.status == 'active' and curr.status == 'active':
            if dbat > 1e-6 or dbat < -(self.max_drain * 1.5 + 1e-6):
                return True
        if (prev.status == 'charging' or curr.status == 'charging') and dbat > self.max_charge * 1.2 + 1e-6:
            return True
        return False

    def check(self, state: DroneState) -> bool:
        prev = self._last_state.get(state.drone_id)
        if prev is None:
            self._last_state[state.drone_id] = state
            return False

        dt = max(1, state.tick - prev.tick)
        speed = float(np.hypot(state.x - prev.x, state.y - prev.y)) / dt
        dbat = (state.battery - prev.battery) / dt

        if self._violates_physics(prev, state, speed, dbat):
            return True
        if (
            self._model is not None
            and prev.status == 'active'
            and state.status == 'active'
            and int(self._model.predict([[speed, dbat]])[0]) == -1
        ):
            return True

        self._last_state[state.drone_id] = state
        return False