import threading
import time

class AutoFlightLoop:
    def __init__(self, step_fn, interval=0.5):
        self.step_fn = step_fn
        self.interval = float(interval)
        self._stop_event = threading.Event()
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def _run(self):
        while not self._stop_event.is_set():
            self.step_fn()
            self._stop_event.wait(self.interval)