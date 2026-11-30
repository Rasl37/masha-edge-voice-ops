import time
from dataclasses import dataclass, field
import numpy as np


@dataclass
class Frame:
    id: str = field(default_factory=lambda: hex(int(time.time() * 1000))[2:])
    timestamp: float = field(default_factory=time.time)


@dataclass
class DataFrame(Frame):
    pass


@dataclass
class AudioRawFrame(DataFrame):
    audio: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int16))
    sample_rate: int = 16000
    duration: float = 0.0

    def __post_init__(self):
        if len(self.audio) > 0 and self.sample_rate > 0:
            self.duration = len(self.audio) / float(self.sample_rate)


@dataclass
class TextFrame(DataFrame):
    text: str = ""
    is_final: bool = True
    source: str = "stt"


@dataclass
class LLMTokenFrame(DataFrame):
    token: str = ""
    accumulated_text: str = ""
    is_first: bool = False
    is_last: bool = False


@dataclass
class TTSAudioFrame(DataFrame):
    audio: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float32))
    sample_rate: int = 24000
    sentence: str = ""
    sentence_idx: int = 0
    engine: str = "Kokoro-RU"
    duration: float = 0.0

    def __post_init__(self):
        if len(self.audio) > 0 and self.sample_rate > 0:
            self.duration = len(self.audio) / float(self.sample_rate)


@dataclass
class SystemFrame(Frame):
    pass


@dataclass
class InterruptionFrame(SystemFrame):
    reason: str = "user_speech"
    cleared_items_count: int = 0


@dataclass
class StatusFrame(SystemFrame):
    status: str = "LISTENING"
    detail: str = ""
