from .frames import (
    Frame,
    AudioRawFrame,
    TextFrame,
    LLMTokenFrame,
    TTSAudioFrame,
    InterruptionFrame,
    StatusFrame,
)
from .sentence_aggregator import SentenceAggregator
from .barge_in import BargeInController
from .turn_detector import AdaptiveTurnDetector
from .neural_vad import SileroVAD
from .denoiser import DPDFNetDenoiser, GTCRNDenoiser, SpeechDenoiser

_DIAGNOSTICS_EXPORTS = {
    "DiagnosticsManager",
    "TraceLogger",
    "DebugAudioRingBuffer",
    "save_wav",
    "summarize_metrics",
}


def __getattr__(name: str):
    if name in _DIAGNOSTICS_EXPORTS:
        from . import diagnostics

        val = getattr(diagnostics, name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "Frame",
    "AudioRawFrame",
    "TextFrame",
    "LLMTokenFrame",
    "TTSAudioFrame",
    "InterruptionFrame",
    "StatusFrame",
    "SentenceAggregator",
    "BargeInController",
    "AdaptiveTurnDetector",
    "SileroVAD",
    "DPDFNetDenoiser",
    "GTCRNDenoiser",
    "SpeechDenoiser",
    "DiagnosticsManager",
    "TraceLogger",
    "DebugAudioRingBuffer",
    "save_wav",
    "summarize_metrics",
]
