import os
import traceback
from pathlib import Path
import numpy as np
import onnxruntime as ort
import onnx_asr

CTC_CONFIDENCE_THRESHOLD = 0.55

_cpu_threads = min(4, max(2, os.cpu_count() or 4))

RAW_DIR = Path(__file__).resolve().parent
cand_dir = Path(str(RAW_DIR).replace("Робот", "Robot"))
CURRENT_DIR = cand_dir if cand_dir.exists() else RAW_DIR


class STTEngine:

    def __init__(self):
        self.ready = False
        self.use_onnx = False
        self.asr = None
        self.model_dir = None

        try:
            print("[STT] Поиск локальной модели GigaAM v3 CTC (int8)...")
            candidates = [
                CURRENT_DIR / "model_stt" / "gigaam_v3_ctc",
                RAW_DIR / "model_stt" / "gigaam_v3_ctc",
                Path(r"C:\Masha_DeployV4.0.0\model_stt\gigaam_v3_ctc"),
            ]
            stt_dir = None
            for cand in candidates:
                if (cand / "v3_ctc.int8.onnx").exists():
                    stt_dir = cand
                    break

            if stt_dir is None:
                print(
                    "[STT Error] Не найдена локальная модель v3_ctc.int8.onnx "
                    f"(ожидалась в {candidates[0]})."
                )
                return

            print(f"[STT] Загрузка квантованного ONNX-графа (v3_ctc.int8.onnx, потоков={_cpu_threads})...")
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = _cpu_threads
            opts.inter_op_num_threads = 1
            opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            opts.add_session_config_entry("session.intra_op.allow_spinning", "0")

            self.asr = onnx_asr.load_model(
                "gigaam-v3-ctc",
                path=str(stt_dir),
                quantization="int8",
                sess_options=opts,
                providers=["CPUExecutionProvider"],
            )
            self.model_dir = stt_dir
            self.use_onnx = True
            self.ready = True
            print("[STT] 🚀 GigaAM v3 CTC (int8) успешно запущен на ONNX Runtime (без PyTorch)!")

        except Exception as e:
            print(f"[STT Error] Сбой загрузки GigaAM v3: {e}")
            traceback.print_exc()

    def transcribe(self, audio_int16: np.ndarray, sample_rate: int = 16000) -> str:
        if not self.ready or self.asr is None or audio_int16 is None:
            return ""
        if len(audio_int16) < 400:
            return ""

        try:
            audio_float = np.asarray(audio_int16, dtype=np.float32) / 32768.0
            if float(np.sqrt(np.mean(audio_float ** 2))) < 1e-4:
                return ""

            res = self.asr.recognize(audio_float, sample_rate=sample_rate)
            return res.strip() if isinstance(res, str) else ""
        except Exception:
            print("[STT Error] Критическая ошибка при распознавании:")
            traceback.print_exc()
            return ""
