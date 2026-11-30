import time
import queue
import threading
from typing import List
import sounddevice as sd
from .frames import InterruptionFrame

class BargeInController:

    def __init__(self, robot_body=None, use_sd_stop: bool = True):
        self.robot_body = robot_body
        self.use_sd_stop = use_sd_stop
        self.abort_event = threading.Event()
        self.managed_queues: List[queue.Queue] = []
        self._lock = threading.Lock()
        
        self.last_interrupt_time = 0.0
        self.last_speech_stop_time = 0.0
        self.is_speaking = False

    def register_queue(self, q: queue.Queue):
        with self._lock:
            if q not in self.managed_queues:
                self.managed_queues.append(q)

    def unregister_queue(self, q: queue.Queue):
        with self._lock:
            try:
                self.managed_queues.remove(q)
            except ValueError:
                pass

    def set_speaking_state(self, speaking: bool):
        self.is_speaking = speaking
        if not speaking:
            self.last_speech_stop_time = time.time()

    def is_echo_window_active(self, cooldown_sec: float = 0.22) -> bool:
        now = time.time()
        return (now - self.last_speech_stop_time < cooldown_sec) or (now - self.last_interrupt_time < cooldown_sec)

    def trigger_interruption(self, reason: str = "user_speech") -> InterruptionFrame:
        now = time.time()
        self.last_interrupt_time = now
        self.abort_event.set()

        if self.use_sd_stop:
            try:
                sd.stop()
            except Exception:
                pass

        self.is_speaking = False
        self.last_speech_stop_time = now

        total_dropped = 0
        with self._lock:
            for q in self.managed_queues:
                dropped_in_q = 0
                while True:
                    try:
                        q.get_nowait()
                        dropped_in_q += 1
                    except queue.Empty:
                        break
                total_dropped += dropped_in_q

        frame = InterruptionFrame(reason=reason, cleared_items_count=total_dropped)
        print(f"\n[Barge-In] ⚡ Прерывание речи ({reason})! Очищено элементов из очереди: {total_dropped}")
        return frame

    def reset_abort_flag(self):
        self.abort_event.clear()
