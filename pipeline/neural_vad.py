from pathlib import Path
from typing import Optional, Tuple
import numpy as np
import onnxruntime as ort


class SileroVAD:

    SAMPLE_RATE = 16000
    WINDOW_SAMPLES = 512
    CONTEXT_SAMPLES = 64

    def __init__(self, model_path: Optional[str | Path] = None):
        self.ready = False
        self.session: Optional[ort.InferenceSession] = None

        root_dir = Path(__file__).resolve().parent.parent
        alt_root = Path(str(root_dir).replace("Робот", "Robot"))
        candidates = (
            [Path(model_path)]
            if model_path is not None
            else [
                alt_root / "model_vad" / "silero_vad.onnx",
                root_dir / "model_vad" / "silero_vad.onnx",
                Path(r"C:\Masha_DeployV4.0.0\model_vad\silero_vad.onnx"),
            ]
        )

        resolved: Optional[Path] = None
        for cand in candidates:
            if cand.exists():
                resolved = cand
                break

        self.model_path = resolved
        self.reset()

        if resolved is None:
            print("[VAD Warning] Не найдена модель silero_vad.onnx — будет использован RMS-порог.")
            return

        try:
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 1
            opts.inter_op_num_threads = 1
            opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            opts.add_session_config_entry("session.intra_op.allow_spinning", "0")

            self.session = ort.InferenceSession(
                str(resolved),
                sess_options=opts,
                providers=["CPUExecutionProvider"],
            )
            self.ready = True
        except Exception as e:
            print(f"[VAD Error] Не удалось загрузить Silero VAD ({resolved}): {e}")
            self.session = None
            self.ready = False

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, self.CONTEXT_SAMPLES), dtype=np.float32)
        self._sr = np.array(self.SAMPLE_RATE, dtype=np.int64)
        self._pending = np.zeros(0, dtype=np.float32)

    @staticmethod
    def _to_float32(audio_16k: np.ndarray) -> np.ndarray:
        arr = np.asarray(audio_16k).reshape(-1)
        if arr.size == 0:
            return np.zeros(0, dtype=np.float32)
        if np.issubdtype(arr.dtype, np.integer):
            return arr.astype(np.float32) / 32768.0
        return arr.astype(np.float32, copy=False)

    def process_chunk(self, audio_16k: np.ndarray) -> float:
        if not self.ready or self.session is None or audio_16k is None:
            return 0.0

        samples = self._to_float32(audio_16k)
        if samples.size == 0:
            return 0.0

        buf = np.concatenate((self._pending, samples)) if self._pending.size > 0 else samples
        n_frames = buf.size // self.WINDOW_SAMPLES
        if n_frames == 0:
            self._pending = buf
            return 0.0

        max_prob = 0.0
        offset = 0
        for _ in range(n_frames):
            frame = buf[offset:offset + self.WINDOW_SAMPLES].reshape(1, self.WINDOW_SAMPLES)
            offset += self.WINDOW_SAMPLES
            x = np.concatenate((self._context, frame), axis=1)
            out, self._state = self.session.run(
                None,
                {"input": x, "state": self._state, "sr": self._sr},
            )
            self._context = x[:, -self.CONTEXT_SAMPLES:]
            prob = float(out[0, 0])
            if prob > max_prob:
                max_prob = prob

        self._pending = buf[offset:].copy() if offset < buf.size else np.zeros(0, dtype=np.float32)
        return max_prob

    def is_speech(self, audio_16k: np.ndarray, threshold: float = 0.5) -> Tuple[bool, float]:
        prob = self.process_chunk(audio_16k)
        return (prob >= threshold), prob
