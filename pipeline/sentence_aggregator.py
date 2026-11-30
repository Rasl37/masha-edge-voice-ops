import re
from typing import List

class SentenceAggregator:

    TITLE_PREFIXES = {
        "проф", "доц", "канд", "акад", "зав", "зам", "г", "ул", "д", "кв", "корп",
        "пр", "пер", "им", "ст", "п"
    }

    TERMINAL_ABBREVIATIONS = {
        "т.д", "т.п", "т.е", "т.к", "руб", "коп", "тыс", "млн", "млрд", "экз", "стр",
        "вв", "в", "н.э", "см", "ср", "напр", "др"
    }

    SENTENCE_END_RE = re.compile(r'([.!?\n]+)')

    def __init__(self, min_first_sentence_words: int = 2, max_sentence_chars: int = 140):
        self.buffer = ""
        self.emitted_sentences_count = 0
        self.min_first_sentence_words = min_first_sentence_words
        self.max_sentence_chars = max_sentence_chars

    def reset(self):
        self.buffer = ""
        self.emitted_sentences_count = 0

    def feed(self, text_chunk: str) -> List[str]:
        if not text_chunk:
            return []

        self.buffer += text_chunk
        ready_sentences = []

        while True:
            sentence, remaining = self._try_extract_sentence(self.buffer)
            if sentence is not None:
                cleaned = sentence.strip()
                if cleaned:
                    ready_sentences.append(cleaned)
                    self.emitted_sentences_count += 1
                self.buffer = remaining
            else:
                break

        if len(self.buffer) >= self.max_sentence_chars:
            cut_idx = self._find_soft_split_point(self.buffer)
            if cut_idx > 0:
                chunk = self.buffer[:cut_idx].strip()
                if chunk:
                    ready_sentences.append(chunk)
                    self.emitted_sentences_count += 1
                self.buffer = self.buffer[cut_idx:].strip()

        return ready_sentences

    def flush(self) -> List[str]:
        remainder = self.buffer.strip()
        self.buffer = ""
        if remainder:
            self.emitted_sentences_count += 1
            return [remainder]
        return []

    def _try_extract_sentence(self, text: str) -> tuple:
        matches = list(self.SENTENCE_END_RE.finditer(text))
        if not matches:
            return None, text

        for m in matches:
            end_pos = m.end()
            cand_sentence = text[:end_pos]
            remaining = text[end_pos:]

            punct = m.group(1)

            if '!' in punct or '?' in punct or '\n' in punct:
                words = cand_sentence.split()
                if len(words) >= 1:
                    return cand_sentence, remaining

            if '.' in punct:
                if end_pos < len(text) and text[end_pos].isdigit() and end_pos >= 2 and text[end_pos - 2].isdigit():
                    continue

                if '...' in cand_sentence[-4:]:
                    if remaining and remaining[0].isspace() and any(c.isupper() for c in remaining[:3]):
                        return cand_sentence, remaining
                    continue

                last_word_match = re.search(r'([А-Яа-яA-Za-z0-9\-]+)\.$', cand_sentence.strip())
                if last_word_match:
                    last_word = last_word_match.group(1).lower()

                    if last_word in self.TITLE_PREFIXES:
                        continue

                    if len(last_word) == 1 and cand_sentence.strip()[-2].isupper():
                        continue

                    if last_word in self.TERMINAL_ABBREVIATIONS:
                        rem_stripped = remaining.strip()
                        if remaining and remaining[0].isspace() and rem_stripped and rem_stripped[0].isupper():
                            pass
                        else:
                            continue

                if remaining and not remaining[0].isspace():
                    continue

                words = cand_sentence.split()
                min_words = self.min_first_sentence_words if self.emitted_sentences_count == 0 else 3
                if len(words) >= min_words:
                    return cand_sentence, remaining

        return None, text

    def _find_soft_split_point(self, text: str) -> int:
        half = len(text) // 2
        comma_idx = -1
        for sep in [", ", "; ", ": ", " — ", " - "]:
            idx = text.rfind(sep, half)
            if idx > comma_idx:
                comma_idx = idx + len(sep)

        if comma_idx > 0:
            return comma_idx

        space_idx = text.rfind(" ", half)
        if space_idx > 0:
            return space_idx + 1

        return -1
