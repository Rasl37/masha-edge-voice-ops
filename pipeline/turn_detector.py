class AdaptiveTurnDetector:

    def __init__(self, chunk_ms: int = 64):
        self.chunk_ms = chunk_ms
        self.silence_counter = 0
        self.speech_frames_count = 0
        self.max_phrase_chunks = int(10000 / chunk_ms)

    def reset(self):
        self.silence_counter = 0
        self.speech_frames_count = 0

    def calculate_silence_limit(
        self,
        is_engaged: bool,
        is_kiosk_busy: bool,
        current_phrase_duration_sec: float
    ) -> int:
        if is_kiosk_busy:
            return 12

        if is_engaged:
            if current_phrase_duration_sec < 1.0:
                return 6
            else:
                return 11
        else:
            return 10

    def evaluate_chunk(
        self,
        amplitude: int,
        threshold: int,
        is_engaged: bool,
        is_kiosk_busy: bool,
        is_speech_override: bool | None = None,
    ) -> tuple:
        is_speech = bool(is_speech_override) if is_speech_override is not None else (amplitude > threshold)
        if is_speech:
            self.speech_frames_count += 1
            self.silence_counter = 0
        else:
            self.silence_counter += 1

        total_chunks = self.speech_frames_count + self.silence_counter
        duration_sec = total_chunks * (self.chunk_ms / 1000.0)

        silence_limit = self.calculate_silence_limit(is_engaged, is_kiosk_busy, duration_sec)

        should_commit = False
        if self.speech_frames_count > 0:
            if self.silence_counter >= silence_limit or total_chunks >= self.max_phrase_chunks:
                should_commit = True

        return is_speech, should_commit, duration_sec
