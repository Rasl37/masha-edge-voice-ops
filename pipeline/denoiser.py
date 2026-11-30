from collections import deque
from pathlib import Path
from typing import Optional
import numpy as np
import onnxruntime as ort


def _create_cpu_session_options() -> ort.SessionOptions:
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return opts


def _resolve_model_path(model_path: Optional[str | Path], filename: str) -> Optional[Path]:
    root_dir = Path(__file__).resolve().parent.parent
    alt_root = Path(str(root_dir).replace("Робот", "Robot"))
    candidates = (
        [Path(model_path)]
        if model_path is not None
        else [
            alt_root / "model_denoise" / filename,
            root_dir / "model_denoise" / filename,
            Path(r"C:\Masha_DeployV4.0.0\model_denoise") / filename,
        ]
    )
    for cand in candidates:
        if cand.exists():
            return cand
    return None


def _build_window(window_type: str, win_len: int) -> np.ndarray:
    if window_type == "vorbis":
        half = float(win_len) / 2.0
        n = np.arange(win_len, dtype=np.float32)
        s = np.sin(0.5 * np.pi * (n + 0.5) / half)
        return np.sin(0.5 * np.pi * s * s).astype(np.float32)
    hann = 0.5 - 0.5 * np.cos(
        2.0 * np.pi * np.arange(win_len, dtype=np.float32) / float(win_len)
    )
    return np.sqrt(np.maximum(hann, 0.0)).astype(np.float32)


class DPDFNetDenoiser:

    SAMPLE_RATE = 16000
    HOP_LENGTH = 160

    def __init__(self, model_path: Optional[str | Path] = None):
        self.ready = False
        self.session: Optional[ort.InferenceSession] = None
        self.backend_label = "DPDFNet-baseline ONNX (16 кГц, 1 поток)"
        self.n_fft = 320
        self.hop_length = self.HOP_LENGTH
        self.win_len = 320
        self.window_type = "vorbis"
        self.freq_bins = 161
        self.state_size = 38256
        self._erb_n = 32
        self._spec_n = 96
        self._erb_init = np.zeros(self._erb_n, dtype=np.float32)
        self._spec_init = np.zeros(self._spec_n, dtype=np.float32)
        self._in_spec = "spec"
        self._in_state = "state_in"
        self._lookahead_hops = 4

        resolved = _resolve_model_path(model_path, "dpdfnet_baseline.onnx")
        self.model_path = resolved
        if resolved is None:
            self._win = _build_window(self.window_type, self.win_len)
            self.reset()
            print("[Denoiser Warning] Не найдена модель dpdfnet_baseline.onnx — DPDFNet отключён.")
            return

        try:
            sess = ort.InferenceSession(
                str(resolved),
                sess_options=_create_cpu_session_options(),
                providers=["CPUExecutionProvider"],
            )
            meta = sess.get_modelmeta().custom_metadata_map
            if meta.get("model_type") != "dpdfnet" or int(meta.get("sample_rate", 0)) != self.SAMPLE_RATE:
                raise ValueError(f"Некорректные метаданные DPDFNet: {meta.get('model_type')}, sr={meta.get('sample_rate')}")

            self.n_fft = int(meta["n_fft"])
            self.hop_length = int(meta["hop_length"])
            self.win_len = int(meta["window_length"])
            self.window_type = str(meta.get("window_type", "vorbis"))
            self.freq_bins = int(meta["freq_bins"])
            self.state_size = int(meta["state_size"])
            self._erb_n = int(meta["erb_norm_state_size"])
            self._spec_n = int(meta["spec_norm_state_size"])
            self._erb_init = np.fromstring(meta["erb_norm_init"], sep=",", dtype=np.float32)
            self._spec_init = np.fromstring(meta["spec_norm_init"], sep=",", dtype=np.float32)
            if self._erb_init.size != self._erb_n or self._spec_init.size != self._spec_n:
                raise ValueError("Несовпадение размеров norm_init в DPDFNet ONNX")
            if self.state_size < self._erb_n + self._spec_n:
                raise ValueError("Некорректный state_size в DPDFNet ONNX")

            inputs = sess.get_inputs()
            outputs = sess.get_outputs()
            if len(inputs) != 2 or len(outputs) != 2:
                raise ValueError("Ожидались 2 входа и 2 выхода у DPDFNet ONNX")
            self._in_spec = inputs[0].name
            self._in_state = inputs[1].name
            self._win = _build_window(self.window_type, self.win_len)
            self.session = sess
            self.reset()
            self.ready = True
        except Exception as e:
            print(f"[Denoiser Error] Не удалось загрузить DPDFNet ({resolved}): {e}")
            self.session = None
            self.ready = False
            self._win = _build_window(self.window_type, self.win_len)
            self.reset()

    def reset(self) -> None:
        self._state = np.zeros((self.state_size,), dtype=np.float32)
        self._state[:self._erb_n] = self._erb_init
        self._state[self._erb_n:self._erb_n + self._spec_n] = self._spec_init
        self._analysis_buf = np.zeros(self.win_len, dtype=np.float32)
        self._ola_buf = np.zeros(self.win_len, dtype=np.float32)
        self._pending = np.zeros(0, dtype=np.float32)
        self._started = False
        self._dry_ring = deque(
            [np.zeros(self.hop_length, dtype=np.float32) for _ in range(self._lookahead_hops)]
        )

    def _run_hop(self, cur_hop: np.ndarray, wet: float) -> Optional[np.ndarray]:
        self._analysis_buf[:-self.hop_length] = self._analysis_buf[self.hop_length:]
        self._analysis_buf[-self.hop_length:] = cur_hop

        frame = self._analysis_buf * self._win
        spec = np.fft.rfft(frame, n=self.n_fft)
        x = np.empty((1, 1, self.freq_bins, 2), dtype=np.float32)
        x[0, 0, :, 0] = spec.real.astype(np.float32)
        x[0, 0, :, 1] = spec.imag.astype(np.float32)

        enh, next_state = self.session.run(
            None,
            {self._in_spec: x, self._in_state: self._state},
        )
        self._state = next_state
        enh_spec = enh[0, 0, :, 0] + 1j * enh[0, 0, :, 1]
        ifft_out = np.fft.irfft(enh_spec, n=self.n_fft).astype(np.float32)[:self.win_len]

        self._ola_buf[:-self.hop_length] = self._ola_buf[self.hop_length:]
        self._ola_buf[-self.hop_length:] = 0.0
        self._ola_buf += ifft_out * self._win

        if not self._started:
            self._dry_ring.append(cur_hop.copy())
            self._started = True
            return None

        delayed_dry = self._dry_ring.popleft()
        self._dry_ring.append(cur_hop.copy())
        out_hop = self._ola_buf[:self.hop_length].copy()
        if wet < 1.0:
            out_hop = wet * out_hop + (1.0 - wet) * delayed_dry
        return out_hop

    def process_chunk(self, audio_16k: np.ndarray, wet: float = 1.0) -> np.ndarray:
        if not self.ready or self.session is None or audio_16k is None:
            return audio_16k
        arr = np.asarray(audio_16k).reshape(-1)
        if arr.size == 0:
            return audio_16k

        is_int = np.issubdtype(arr.dtype, np.integer)
        samples = (arr.astype(np.float32) / 32768.0) if is_int else arr.astype(np.float32, copy=False)
        buf = np.concatenate((self._pending, samples)) if self._pending.size > 0 else samples
        n_hops = buf.size // self.hop_length
        if n_hops == 0:
            self._pending = buf.copy()
            return np.zeros(0, dtype=arr.dtype)

        wet_clamped = max(0.0, min(1.0, float(wet)))
        out_hops = []
        offset = 0
        for _ in range(n_hops):
            cur_hop = buf[offset:offset + self.hop_length]
            offset += self.hop_length
            y_hop = self._run_hop(cur_hop, wet_clamped)
            if y_hop is not None:
                out_hops.append(y_hop)

        self._pending = buf[offset:].copy() if offset < buf.size else np.zeros(0, dtype=np.float32)
        out = np.concatenate(out_hops) if out_hops else np.zeros(0, dtype=np.float32)
        if is_int:
            return np.clip(np.rint(out * 32768.0), -32768, 32767).astype(np.int16)
        return out.astype(np.float32)

    def denoise_utterance(self, audio_16k: np.ndarray, wet: float = 1.0) -> np.ndarray:
        if not self.ready or self.session is None or audio_16k is None:
            return audio_16k
        arr = np.asarray(audio_16k).reshape(-1)
        orig_len = arr.size
        if orig_len == 0:
            return audio_16k

        saved_state = (
            self._state.copy(),
            self._analysis_buf.copy(),
            self._ola_buf.copy(),
            self._pending.copy(),
            self._started,
            deque(h.copy() for h in self._dry_ring),
        )
        try:
            self.reset()
            rem = orig_len % self.hop_length
            tail_zeros = (self.hop_length - rem) if rem > 0 else 0
            pad_len = tail_zeros + 12 * self.hop_length
            padded = np.concatenate((arr, np.zeros(pad_len, dtype=arr.dtype)))
            processed = self.process_chunk(padded, wet=wet)
            start = self._lookahead_hops * self.hop_length
            seg = processed[start:start + orig_len]
            if seg.size < orig_len:
                seg = np.concatenate((seg, np.zeros(orig_len - seg.size, dtype=processed.dtype)))
            return seg.copy()
        finally:
            (
                self._state,
                self._analysis_buf,
                self._ola_buf,
                self._pending,
                self._started,
                self._dry_ring,
            ) = saved_state


class GTCRNDenoiser:

    SAMPLE_RATE = 16000
    N_FFT = 512
    HOP_LENGTH = 256
    WIN_LENGTH = 512

    def __init__(self, model_path: Optional[str | Path] = None):
        self.ready = False
        self.session: Optional[ort.InferenceSession] = None
        self.backend_label = "GTCRN ONNX (16 кГц, 1 поток)"
        self.hop_length = self.HOP_LENGTH

        resolved = _resolve_model_path(model_path, "gtcrn_simple.onnx")
        self.model_path = resolved
        self._win = _build_window("hann_sqrt", self.WIN_LENGTH)
        self.reset()

        if resolved is None:
            print("[Denoiser Warning] Не найдена модель gtcrn_simple.onnx — шумоподавление отключено.")
            return

        try:
            self.session = ort.InferenceSession(
                str(resolved),
                sess_options=_create_cpu_session_options(),
                providers=["CPUExecutionProvider"],
            )
            self.ready = True
        except Exception as e:
            print(f"[Denoiser Error] Не удалось загрузить GTCRN ({resolved}): {e}")
            self.session = None
            self.ready = False

    def reset(self) -> None:
        self._conv_cache = np.zeros((2, 1, 16, 16, 33), dtype=np.float32)
        self._tra_cache = np.zeros((2, 3, 1, 1, 16), dtype=np.float32)
        self._inter_cache = np.zeros((2, 1, 33, 16), dtype=np.float32)
        self._in_overlap = np.zeros(self.HOP_LENGTH, dtype=np.float32)
        self._out_overlap = np.zeros(self.HOP_LENGTH, dtype=np.float32)
        self._pending = np.zeros(0, dtype=np.float32)

    def _run_hop(self, cur_hop: np.ndarray, wet: float) -> np.ndarray:
        prev_hop = self._in_overlap
        frame = np.concatenate((prev_hop, cur_hop)) * self._win
        spec = np.fft.rfft(frame, n=self.N_FFT)
        mix = np.empty((1, 257, 1, 2), dtype=np.float32)
        mix[0, :, 0, 0] = spec.real.astype(np.float32)
        mix[0, :, 0, 1] = spec.imag.astype(np.float32)
        enh, self._conv_cache, self._tra_cache, self._inter_cache = self.session.run(
            None,
            {
                "mix": mix,
                "conv_cache": self._conv_cache,
                "tra_cache": self._tra_cache,
                "inter_cache": self._inter_cache,
            },
        )
        enh_spec = enh[0, :, 0, 0] + 1j * enh[0, :, 0, 1]
        out_frame = np.fft.irfft(enh_spec, n=self.N_FFT).astype(np.float32) * self._win
        out_hop = self._out_overlap + out_frame[:self.HOP_LENGTH]
        self._out_overlap = out_frame[self.HOP_LENGTH:].copy()
        self._in_overlap = cur_hop.copy()
        if wet < 1.0:
            out_hop = wet * out_hop + (1.0 - wet) * prev_hop
        return out_hop

    def process_chunk(self, audio_16k: np.ndarray, wet: float = 0.90) -> np.ndarray:
        if not self.ready or self.session is None or audio_16k is None:
            return audio_16k
        arr = np.asarray(audio_16k).reshape(-1)
        if arr.size == 0:
            return audio_16k

        is_int = np.issubdtype(arr.dtype, np.integer)
        samples = (arr.astype(np.float32) / 32768.0) if is_int else arr.astype(np.float32, copy=False)
        buf = np.concatenate((self._pending, samples)) if self._pending.size > 0 else samples
        n_hops = buf.size // self.HOP_LENGTH
        if n_hops == 0:
            self._pending = buf.copy()
            return np.zeros(0, dtype=arr.dtype)

        wet_clamped = max(0.0, min(1.0, float(wet)))
        out_hops = []
        offset = 0
        for _ in range(n_hops):
            cur_hop = buf[offset:offset + self.HOP_LENGTH]
            offset += self.HOP_LENGTH
            out_hops.append(self._run_hop(cur_hop, wet_clamped))

        self._pending = buf[offset:].copy() if offset < buf.size else np.zeros(0, dtype=np.float32)
        out = np.concatenate(out_hops)
        if is_int:
            return np.clip(np.rint(out * 32768.0), -32768, 32767).astype(np.int16)
        return out.astype(np.float32)

    def denoise_utterance(self, audio_16k: np.ndarray, wet: float = 0.90) -> np.ndarray:
        if not self.ready or self.session is None or audio_16k is None:
            return audio_16k
        arr = np.asarray(audio_16k).reshape(-1)
        orig_len = arr.size
        if orig_len == 0:
            return audio_16k

        saved_state = (
            self._conv_cache.copy(),
            self._tra_cache.copy(),
            self._inter_cache.copy(),
            self._in_overlap.copy(),
            self._out_overlap.copy(),
            self._pending.copy(),
        )
        try:
            self.reset()
            rem = orig_len % self.HOP_LENGTH
            tail_zeros = (self.HOP_LENGTH - rem) if rem > 0 else 0
            pad_len = self.HOP_LENGTH + tail_zeros
            padded = np.concatenate((arr, np.zeros(pad_len, dtype=arr.dtype)))
            processed = self.process_chunk(padded, wet=wet)
            return processed[self.HOP_LENGTH:self.HOP_LENGTH + orig_len].copy()
        finally:
            (
                self._conv_cache,
                self._tra_cache,
                self._inter_cache,
                self._in_overlap,
                self._out_overlap,
                self._pending,
            ) = saved_state


class SpeechDenoiser:

    def __init__(self, model_path: Optional[str | Path] = None):
        explicit_gtcrn = model_path is not None and "gtcrn" in Path(model_path).name.lower()
        if explicit_gtcrn:
            impl = GTCRNDenoiser(model_path)
        else:
            dpdf = DPDFNetDenoiser(model_path)
            if dpdf.ready:
                impl = dpdf
            else:
                fb_path = None if (model_path is not None and "dpdfnet" in Path(model_path).name.lower()) else model_path
                impl = GTCRNDenoiser(fb_path)
        self.impl = impl
        self.ready = bool(impl.ready)
        self.backend_label = getattr(impl, "backend_label", type(impl).__name__)
        self.hop_length = int(getattr(impl, "hop_length", 160))
        self.model_path = getattr(impl, "model_path", None)

    def reset(self) -> None:
        self.impl.reset()

    def process_chunk(self, audio_16k: np.ndarray, wet: float = 1.0) -> np.ndarray:
        return self.impl.process_chunk(audio_16k, wet=wet)

    def denoise_utterance(self, audio_16k: np.ndarray, wet: float = 1.0) -> np.ndarray:
        return self.impl.denoise_utterance(audio_16k, wet=wet)
