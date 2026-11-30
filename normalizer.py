import re
from rapidfuzz import fuzz, process
from num2words import num2words

INSTITUTE_KEYWORDS = {
    "чки": "ЧКИ",
    "чекаи": "ЧКИ",
    "че ка и": "ЧКИ",
    "чики": "ЧКИ",
    "чк и": "ЧКИ",
    "рук": "РУК",
    "кооперативный институт": "кооперативный институт",
    "чебоксарский кооперативный": "Чебоксарский кооперативный институт",
    "приемная комиссия": "приёмная комиссия",
    "приемка": "приёмная комиссия",
    "деканат": "деканат",
    "ректор": "ректор",
    "проректор": "проректор",
    "буфет": "буфет",
    "столовая": "столовая",
    "расписание": "расписание",
    "стипендия": "стипендия",
    "общежитие": "общежитие",
    "егэ": "ЕГЭ",
    "огэ": "ОГЭ",
    "спо": "СПО",
    "айти": "айти",
    "ит": "айти",
}

SHORT_ACRONYMS = {"чки", "рук", "егэ", "огэ", "спо", "ит"}
EXCLUDED_COMMON_WORDS = {
    "рука", "руки", "руку", "рукой", "руках", "рукам",
    "лектор", "канат", "где", "как", "что", "кто", "куда", "когда", "почему", "зачем"
}

MULTI_WORD_KEYWORDS = {k: v for k, v in INSTITUTE_KEYWORDS.items() if ' ' in k}
SINGLE_WORD_KEYWORDS = {k: v for k, v in INSTITUTE_KEYWORDS.items() if ' ' not in k}
_FUZZY_CANDIDATE_KEYS = [k for k in SINGLE_WORD_KEYWORDS.keys() if len(k) >= 5 and k not in SHORT_ACRONYMS]

def normalize_stt_text(raw_text: str, score_cutoff: int = 90) -> str:
    if not raw_text:
        return ""

    text = raw_text.strip()
    text = re.sub(r'^(покажи|пакажи)\s+(слово\s+)([а-яё\-]+)$', r'скажи \2\3', text, flags=re.IGNORECASE)

    words = text.split()
    normalized_words = []

    i = 0
    while i < len(words):
        if i + 1 < len(words):
            bigram = f"{words[i]} {words[i+1]}".lower()
            if bigram in MULTI_WORD_KEYWORDS:
                normalized_words.append(MULTI_WORD_KEYWORDS[bigram])
                i += 2
                continue
            match = process.extractOne(
                bigram,
                MULTI_WORD_KEYWORDS.keys(),
                scorer=fuzz.ratio,
                score_cutoff=score_cutoff
            )
            if match:
                normalized_words.append(MULTI_WORD_KEYWORDS[match[0]])
                i += 2
                continue

        m_p = re.match(r'^([^\w]*)(.*?)([^\w]*)$', words[i])
        if m_p:
            lead_p, core_w, trail_p = m_p.group(1), m_p.group(2), m_p.group(3)
        else:
            lead_p, core_w, trail_p = "", words[i], ""
        clean_word = core_w.lower()

        if clean_word in SINGLE_WORD_KEYWORDS:
            normalized_words.append(f"{lead_p}{SINGLE_WORD_KEYWORDS[clean_word]}{trail_p}")
            i += 1
            continue

        if len(clean_word) >= 5 and clean_word not in SHORT_ACRONYMS and clean_word not in EXCLUDED_COMMON_WORDS:
            match = process.extractOne(
                clean_word,
                _FUZZY_CANDIDATE_KEYS,
                scorer=fuzz.ratio,
                score_cutoff=score_cutoff
            )
            if match:
                normalized_words.append(f"{lead_p}{SINGLE_WORD_KEYWORDS[match[0]]}{trail_p}")
                i += 1
                continue

        normalized_words.append(words[i])
        i += 1

    return " ".join(normalized_words)


YEAR_ORDINAL_MAP = {
    2020: ("две тысячи двадцат", "ый"),
    2021: ("две тысячи двадцать перв", "ый"),
    2022: ("две тысячи двадцать втор", "ой"),
    2023: ("две тысячи двадцать трет", "ий"),
    2024: ("две тысячи двадцать четвёрт", "ый"),
    2025: ("две тысячи двадцать пят", "ый"),
    2026: ("две тысячи двадцать шест", "ой"),
    2027: ("две тысячи двадцать седьм", "ой"),
    2028: ("две тысячи двадцать восьм", "ой"),
    2029: ("две тысячи двадцать девят", "ый"),
    2030: ("две тысячи тридцат", "ый"),
}
YEAR_PATTERN = re.compile(r'\b(в\s+)?(\d{4})\s+год([уае]?)\b', re.IGNORECASE)

def _year_replacer(match):
    prep = match.group(1) or ""
    year = int(match.group(2))
    ending = (match.group(3) or "").lower()

    if year in YEAR_ORDINAL_MAP:
        base, def_end = YEAR_ORDINAL_MAP[year]
        if ending == 'у':
            return f"{prep}{base}ом году"
        elif ending == 'а':
            return f"{prep}{base}ого года"
        elif ending == 'е':
            return f"{prep}{base}ом годе"
        else:
            return f"{prep}{base}{def_end} год"

    try:
        nom = num2words(year, lang='ru', to='ordinal')
        if nom.endswith('третий'):
            base = nom[:-6]
            if ending == 'а': return f"{prep}{base}третьего года"
            if ending == 'у': return f"{prep}{base}третьем году"
            if ending == 'е': return f"{prep}{base}третьем годе"
            return f"{prep}{base}третий год"

        stem = nom[:-2]
        if ending == 'а':
            return f"{prep}{stem}ого года"
        elif ending == 'у':
            return f"{prep}{stem}ом году"
        elif ending == 'е':
            return f"{prep}{stem}ом годе"
        else:
            return f"{prep}{nom} год"
    except Exception:
        return match.group(0)


ORD_BASES = {
    1: ("перв", "ый", "ом", "ого"),
    2: ("втор", "ой", "ом", "ого"),
    3: ("трет", "ий", "ьем", "ьего"),
    4: ("четвёрт", "ый", "ом", "ого"),
    5: ("пят", "ый", "ом", "ого"),
    6: ("шест", "ой", "ом", "ого"),
    7: ("седьм", "ой", "ом", "ого"),
    8: ("восьм", "ой", "ом", "ого"),
    9: ("девят", "ый", "ом", "ого"),
}
FLOOR_COURSE_PATTERN = re.compile(r'\b([1-9])\s+(этаж|курс)([аеу]?)\b', re.IGNORECASE)

def _floor_course_replacer(match):
    num = int(match.group(1))
    noun = match.group(2).lower()
    ending = (match.group(3) or "").lower()

    if num in ORD_BASES:
        base, nom, prep, gen = ORD_BASES[num]
        if ending == 'е':
            adj = f"{base}{prep}"
        elif ending == 'а':
            adj = f"{base}{gen}"
        else:
            adj = f"{base}{nom}"
        return f"{adj} {noun}{ending}"
    return match.group(0)


CLASS_PATTERNS = [
    (re.compile(r'\bпосле\s+(?:9|девять)\s*(?:или|и)\s*(?:11|одиннадцать)\s+класс(?:а|ов)?\b', re.IGNORECASE), "после девятого или одиннадцатого класса"),
    (re.compile(r'\bпосле\s+(?:9|девять)\s*(?:или|и)\s*(?:11|одиннадцать)\b', re.IGNORECASE), "после девятого или одиннадцатого класса"),
    (re.compile(r'\b(?:9|девять)\s*(?:или|и)\s*(?:11|одиннадцать)\s+класс(?:а|ов)?\b', re.IGNORECASE), "девятого или одиннадцатого класса"),
    (re.compile(r'\bпосле\s+9\s+класса\b', re.IGNORECASE), "после девятого класса"),
    (re.compile(r'\bпосле\s+11\s+класса\b', re.IGNORECASE), "после одиннадцатого класса"),
    (re.compile(r'\b9\s+класс\b', re.IGNORECASE), "девятый класс"),
    (re.compile(r'\b11\s+класс\b', re.IGNORECASE), "одиннадцатый класс"),
]

_MONTHS_STR = 'января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря'

HALLUCINATED_DATES = [
    (re.compile(r'\b(тридцать\s+первое|тридцатьовое)\s+ноября\b', re.IGNORECASE), "тридцатое ноября"),
    (re.compile(r'\b(31|тридцать\s+(?:один|первого|первый|первом)|тридцатьового)\s+ноября\b', re.IGNORECASE), "тридцатого ноября"),
    (re.compile(r'\bтридцатьов(ого|ое|ый|ом)\b', re.IGNORECASE), r'тридцат\1'),
]

DIGIT_DATE_PATTERN = re.compile(
    r'\b([1-9]|[12]\d|3[01])(?:-(го|ого|е|ое|й|ый|ой|ем|ом)|(го|ого|е|ое|й|ый|ой))?\s+(' + _MONTHS_STR + r')\b',
    re.IGNORECASE
)
_GENITIVE_DATE_PREP_RE = re.compile(r'\b(?:с|со|от|до|после|около|накануне)\s+$', re.IGNORECASE)

def _to_genitive_ordinal(n: int) -> str:
    nom = num2words(n, lang='ru', to='ordinal')
    if nom.endswith('третий'):
        return nom[:-6] + 'третьего'
    elif nom.endswith('ий'):
        return nom[:-2] + 'его'
    elif nom.endswith('ый') or nom.endswith('ой'):
        return nom[:-2] + 'ого'
    return nom

def _to_nominative_neuter_ordinal(n: int) -> str:
    nom = num2words(n, lang='ru', to='ordinal')
    if nom.endswith('третий'):
        return nom[:-6] + 'третье'
    elif nom.endswith('ий'):
        return nom[:-2] + 'ее'
    elif nom.endswith('ый') or nom.endswith('ой'):
        return nom[:-2] + 'ое'
    return nom

def _digit_date_replacer(match):
    day = int(match.group(1))
    suffix = (match.group(2) or match.group(3) or "").lower()
    month = match.group(4)
    left_ctx = match.string[:match.start()]
    has_gen_prep = bool(_GENITIVE_DATE_PREP_RE.search(left_ctx))
    if day == 31 and month.lower() == 'ноября':
        if suffix in ('е', 'ое') and not has_gen_prep:
            return f"тридцатое {month}"
        return f"тридцатого {month}"
    if suffix in ('е', 'ое') and not has_gen_prep:
        return f"{_to_nominative_neuter_ordinal(day)} {month}"
    return f"{_to_genitive_ordinal(day)} {month}"

_BASE_DAY_MAP = {
    'один': 'первого', 'первый': 'первого', 'первое': 'первого', 'первом': 'первого', 'первого': 'первого',
    'два': 'второго', 'второй': 'второго', 'второе': 'второго', 'втором': 'второго', 'второго': 'второго',
    'три': 'третьего', 'третий': 'третьего', 'третье': 'третьего', 'третьем': 'третьего', 'третьего': 'третьего',
    'четыре': 'четвёртого', 'четвертый': 'четвёртого', 'четвёртый': 'четвёртого', 'четвертое': 'четвёртого', 'четвёртое': 'четвёртого', 'четвертого': 'четвёртого', 'четвёртого': 'четвёртого',
    'пять': 'пятого', 'пятый': 'пятого', 'пятое': 'пятого', 'пятого': 'пятого',
    'шесть': 'шестого', 'шестой': 'шестого', 'шестое': 'шестого', 'шестого': 'шестого',
    'семь': 'седьмого', 'седьмой': 'седьмого', 'седьмое': 'седьмого', 'седьмого': 'седьмого',
    'восемь': 'восьмого', 'восьмой': 'восьмого', 'восьмое': 'восьмого', 'восьмого': 'восьмого',
    'девять': 'девятого', 'девятый': 'девятого', 'девятое': 'девятого', 'девятого': 'девятого',
    'десять': 'десятого', 'десятый': 'десятого', 'десятое': 'десятого', 'десятого': 'десятого',
    'одиннадцать': 'одиннадцатого', 'одиннадцатый': 'одиннадцатого', 'одиннадцатое': 'одиннадцатого', 'одиннадцатого': 'одиннадцатого',
    'двенадцать': 'двенадцатого', 'двенадцатый': 'двенадцатого', 'двенадцатое': 'двенадцатого', 'двенадцатого': 'двенадцатого',
    'тринадцать': 'тринадцатого', 'тринадцатый': 'тринадцатого', 'тринадцатое': 'тринадцатого', 'тринадцатого': 'тринадцатого',
    'четырнадцать': 'четырнадцатого', 'четырнадцатый': 'четырнадцатого', 'четырнадцатое': 'четырнадцатого', 'четырнадцатого': 'четырнадцатого',
    'пятнадцать': 'пятнадцатого', 'пятнадцатый': 'пятнадцатого', 'пятнадцатое': 'пятнадцатого', 'пятнадцатого': 'пятнадцатого',
    'шестнадцать': 'шестнадцатого', 'шестнадцатый': 'шестнадцатого', 'шестнадцатое': 'шестнадцатого', 'шестнадцатого': 'шестнадцатого',
    'семнадцать': 'семнадцатого', 'семнадцатый': 'семнадцатого', 'семнадцатое': 'семнадцатого', 'семнадцатого': 'семнадцатого',
    'восемнадцать': 'восемнадцатого', 'восемнадцатый': 'восемнадцатого', 'восемнадцатое': 'восемнадцатого', 'восемнадцатого': 'восемнадцатого',
    'девятнадцать': 'девятнадцатого', 'девятнадцатый': 'девятнадцатого', 'девятнадцатое': 'девятнадцатого', 'девятнадцатого': 'девятнадцатого',
    'двадцать': 'двадцатого', 'двадцатый': 'двадцатого', 'двадцатое': 'двадцатого', 'двадцатого': 'двадцатого',
    'тридцать': 'тридцатого', 'тридцатый': 'тридцатого', 'тридцатое': 'тридцатого', 'тридцатого': 'тридцатого'
}

_DAY_WORDS = dict(_BASE_DAY_MAP)
for _tens in ['двадцать', 'тридцать']:
    for _units, _repl in [
        ('один', 'первого'), ('первый', 'первого'), ('первое', 'первого'), ('первого', 'первого'),
        ('два', 'второго'), ('второй', 'второго'), ('второе', 'второго'), ('второго', 'второго'),
        ('три', 'третьего'), ('третий', 'третьего'), ('третье', 'третьего'), ('третьего', 'третьего'),
        ('четыре', 'четвёртого'), ('четвертый', 'четвёртого'), ('четвёртый', 'четвёртого'), ('четвертое', 'четвёртого'), ('четвёртое', 'четвёртого'), ('четвертого', 'четвёртого'), ('четвёртого', 'четвёртого'),
        ('пять', 'пятого'), ('пятый', 'пятого'), ('пятое', 'пятого'), ('пятого', 'пятого'),
        ('шесть', 'шестого'), ('шестой', 'шестого'), ('шестое', 'шестого'), ('шестого', 'шестого'),
        ('семь', 'седьмого'), ('седьмой', 'седьмого'), ('седьмое', 'седьмого'), ('седьмого', 'седьмого'),
        ('восемь', 'восьмого'), ('восьмой', 'восьмого'), ('восьмое', 'восьмого'), ('восьмого', 'восьмого'),
        ('девять', 'девятого'), ('девятый', 'девятого'), ('девятое', 'девятого'), ('девятого', 'девятого'),
    ]:
        if _tens == 'тридцать' and _units not in ['один', 'первый', 'первое', 'первого']:
            continue
        _DAY_WORDS[f'{_tens} {_units}'] = f'{_tens} {_repl}'

_sorted_day_words = sorted(_DAY_WORDS.keys(), key=len, reverse=True)
TEXT_DATE_PATTERN = re.compile(r'\b(' + '|'.join(_sorted_day_words) + r')\s+(' + _MONTHS_STR + r')\b', re.IGNORECASE)

def _text_date_replacer(match):
    day_word = match.group(1).lower()
    month = match.group(2)
    left_ctx = match.string[:match.start()]
    has_gen_prep = bool(_GENITIVE_DATE_PREP_RE.search(left_ctx))
    if 'тридцать' in day_word and ('один' in day_word or 'перв' in day_word) and month.lower() == 'ноября':
        if day_word.endswith(('ое', 'ье')) and not has_gen_prep:
            return f"тридцатое {month}"
        return f"тридцатого {month}"
    if day_word.endswith(('ое', 'ье')) and not has_gen_prep:
        norm_nom = day_word.replace('четвертое', 'четвёртое')
        return f"{norm_nom} {month}"
    return f"{_DAY_WORDS[day_word]} {month}"

_NUMERIC_MONTHS_GEN = (
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
)
NUMERIC_FULL_DATE_PATTERN = re.compile(r'\b(0?[1-9]|[12]\d|3[01])\.(0?[1-9]|1[0-2])\.(19\d{2}|20\d{2})\b')
CLOCK_TIME_RANGE_PATTERN = re.compile(
    r'\b(?:(с|со|от)\s+)?([01]?\d|2[0-3]):([0-5]\d)\s*[-–—]\s*([01]?\d|2[0-3]):([0-5]\d)\b',
    re.IGNORECASE,
)
CLOCK_TIME_GEN_PATTERN = re.compile(
    r'\b(с|со|от|до|после|около)\s+([01]?\d|2[0-3]):([0-5]\d)\b',
    re.IGNORECASE,
)
CLOCK_TIME_PATTERN = re.compile(r'\b([01]?\d|2[0-3]):([0-5]\d)\b')

def _numeric_full_date_replacer(match):
    day = int(match.group(1))
    month = int(match.group(2))
    year = match.group(3)
    return f"{day} {_NUMERIC_MONTHS_GEN[month - 1]} {year} года"

_RU_GEN_BASE = {
    0: "нуля",
    1: "одного", 2: "двух", 3: "трёх", 4: "четырёх", 5: "пяти",
    6: "шести", 7: "семи", 8: "восьми", 9: "девяти", 10: "десяти",
    11: "одиннадцати", 12: "двенадцати", 13: "тринадцати", 14: "четырнадцати", 15: "пятнадцати",
    16: "шестнадцати", 17: "семнадцати", 18: "восемнадцати", 19: "девятнадцати",
}
_RU_GEN_TENS = {
    20: "двадцати", 30: "тридцати", 40: "сорока", 50: "пятидесяти",
    60: "шестидесяти", 70: "семидесяти", 80: "восьмидесяти", 90: "девяноста",
}
_RU_GEN_HUNDREDS = {
    100: "ста", 200: "двухсот", 300: "трёхсот", 400: "четырёхсот", 500: "пятисот",
    600: "шестисот", 700: "семисот", 800: "восьмисот", 900: "девятисот",
}


def _int_to_genitive_ru(n: int, feminine: bool = False) -> str:
    if n == 1:
        return "одной" if feminine else "одного"
    if n in _RU_GEN_BASE:
        return _RU_GEN_BASE[n]
    tens = (n // 10) * 10
    unit = n % 10
    t_word = _RU_GEN_TENS.get(tens, "")
    if unit == 0:
        return t_word or num2words(n, lang='ru')
    u_word = "одной" if (unit == 1 and feminine) else _RU_GEN_BASE.get(unit, "")
    return f"{t_word} {u_word}".strip()


def _format_clock_time_ru(hour: int, minute: int, genitive: bool = False) -> str:
    if genitive:
        h_words = _int_to_genitive_ru(hour, feminine=False)
        h_unit = "часа" if (hour % 10 == 1 and hour % 100 != 11) else "часов"
        if minute == 0:
            return f"{h_words} {h_unit}"
        m_words = _int_to_genitive_ru(minute, feminine=True)
        m_unit = "минуты" if (minute % 10 == 1 and minute % 100 != 11) else "минут"
        return f"{h_words} {h_unit} {m_words} {m_unit}"

    h_words = "ноль" if hour == 0 else num2words(hour, lang='ru')
    if hour % 10 == 1 and hour % 100 != 11:
        h_unit = "час"
    elif 2 <= hour % 10 <= 4 and not (12 <= hour % 100 <= 14):
        h_unit = "часа"
    else:
        h_unit = "часов"
    if minute == 0:
        return f"{h_words} {h_unit}"
    m_words = num2words(minute, lang='ru')
    if minute % 10 == 1 and minute % 100 != 11:
        m_words = re.sub(r'\bодин$', 'одна', m_words)
        m_unit = "минута"
    elif minute % 10 == 2 and minute % 100 != 12:
        m_words = re.sub(r'\bдва$', 'две', m_words)
        m_unit = "минуты"
    elif 3 <= minute % 10 <= 4 and not (12 <= minute % 100 <= 14):
        m_unit = "минуты"
    else:
        m_unit = "минут"
    return f"{h_words} {h_unit} {m_words} {m_unit}"


def _time_range_replacer(match):
    prep = match.group(1) or "с"
    h1, m1 = int(match.group(2)), int(match.group(3))
    h2, m2 = int(match.group(4)), int(match.group(5))
    return f"{prep} {_format_clock_time_ru(h1, m1, genitive=True)} до {_format_clock_time_ru(h2, m2, genitive=True)}"


def _time_gen_replacer(match):
    prep = match.group(1)
    h, m = int(match.group(2)), int(match.group(3))
    return f"{prep} {_format_clock_time_ru(h, m, genitive=True)}"


def _time_replacer(match):
    return _format_clock_time_ru(int(match.group(1)), int(match.group(2)))

ANNIVERSARY_PATTERNS = [
    (re.compile(r'\b10-лети([еяюем])\b', re.IGNORECASE), r'десятилети\1'),
    (re.compile(r'\b20-лети([еяюем])\b', re.IGNORECASE), r'двадцатилети\1'),
    (re.compile(r'\b25-лети([еяюем])\b', re.IGNORECASE), r'двадцатипятилети\1'),
    (re.compile(r'\b30-лети([еяюем])\b', re.IGNORECASE), r'тридцатилети\1'),
    (re.compile(r'\b40-лети([еяюем])\b', re.IGNORECASE), r'сорокалети\1'),
    (re.compile(r'\b50-лети([еяюем])\b', re.IGNORECASE), r'пятидесятилети\1'),
    (re.compile(r'\b60-лети([еяюем])\b', re.IGNORECASE), r'шестидесятилети\1'),
    (re.compile(r'\b65-лети([еяюем])\b', re.IGNORECASE), r'шестидесятипятилети\1'),
    (re.compile(r'\b70-лети([еяюем])\b', re.IGNORECASE), r'семидесятилети\1'),
    (re.compile(r'\b75-лети([еяюем])\b', re.IGNORECASE), r'семидесятипятилети\1'),
    (re.compile(r'\b80-лети([еяюем])\b', re.IGNORECASE), r'восьмидесятилети\1'),
    (re.compile(r'\b90-лети([еяюем])\b', re.IGNORECASE), r'девяностолети\1'),
    (re.compile(r'\b100-лети([еяюем])\b', re.IGNORECASE), r'столети\1'),
    (re.compile(r'\b500-лети([еяюем])\b', re.IGNORECASE), r'пятисотлети\1'),
]

_RU_COMPOUND_UNIT = {
    1: "одно", 2: "двух", 3: "трёх", 4: "четырёх",
}
_RU_COMPOUND_HUNDREDS = {
    100: "сто", 200: "двухсот", 300: "трёхсот", 400: "четырёхсот", 500: "пятисот",
    600: "шестисот", 700: "семисот", 800: "восьмисот", 900: "девятисот",
}


def _num_compound_stem_ru(n: int) -> str:
    if n <= 0:
        return ""
    if n in _RU_COMPOUND_HUNDREDS:
        return _RU_COMPOUND_HUNDREDS[n]
    parts = []
    rem = n
    if rem >= 100:
        h = (rem // 100) * 100
        parts.append("ста" if h == 100 else _RU_GEN_HUNDREDS.get(h, ""))
        rem %= 100
    if rem >= 20:
        t = (rem // 10) * 10
        parts.append(_RU_GEN_TENS.get(t, ""))
        rem %= 10
    if rem > 0:
        parts.append(_RU_COMPOUND_UNIT.get(rem, _RU_GEN_BASE.get(rem, "")))
    return "".join(parts)


COMPOUND_NUM_ADJ_PATTERN = re.compile(
    r'\b(\d{1,3})-(битн|разрядн|ядерн|этажн|летн|дневн|часов|минутн|месячн|комнатн|местн|балльн|процентн)([а-яё]*)\b',
    re.IGNORECASE,
)


def _compound_num_adj_replacer(match):
    val = int(match.group(1))
    if val <= 0:
        return match.group(0)
    return f"{_num_compound_stem_ru(val)}{match.group(2).lower()}{match.group(3).lower()}"


GENERIC_ORDINAL_PATTERN = re.compile(r'\b(\d+)-(го|ого|й|ый|ой|м|ом|ем|е|ое|я|ая)\b', re.IGNORECASE)

def _generic_ordinal_replacer(match):
    num = int(match.group(1))
    suffix = match.group(2).lower()
    try:
        nom = num2words(num, lang='ru', to='ordinal')
        if suffix in ['го', 'ого']:
            if nom.endswith('третий'): return nom[:-6] + 'третьего'
            if nom.endswith('ий'): return nom[:-2] + 'его'
            return nom[:-2] + 'ого'
        elif suffix in ['м', 'ом', 'ем']:
            if nom.endswith('третий'): return nom[:-6] + 'третьем'
            if nom.endswith('ий'): return nom[:-2] + 'ем'
            return nom[:-2] + 'ом'
        elif suffix in ['е', 'ое']:
            if nom.endswith('третий'): return nom[:-6] + 'третье'
            if nom.endswith('ий'): return nom[:-2] + 'ее'
            return nom[:-2] + 'ое'
        elif suffix in ['я', 'ая']:
            if nom.endswith('третий'): return nom[:-6] + 'третья'
            if nom.endswith('ий'): return nom[:-2] + 'яя'
            return nom[:-2] + 'ая'
        else:
            return nom
    except Exception:
        return match.group(0)

TECH_AND_LOANWORDS = [
    (re.compile(r'\b(it|ит|ай-ти)-', re.IGNORECASE), "айти-"),
    (re.compile(r'\b(it|ит|ай-ти)\b', re.IGNORECASE), "айти"),
    (re.compile(r'\b(wi-fi|wifi|вай-фай)\b', re.IGNORECASE), "вайфай"),
    (re.compile(r'\b(ai|эйай)\b', re.IGNORECASE), "искусственный интеллект"),
    (re.compile(r'\b(vr|виар)\b', re.IGNORECASE), "виар"),
    (re.compile(r'\b(ar|эйар)\b', re.IGNORECASE), "эй-ар"),
    (re.compile(r'\b(hr|эйчар)\b', re.IGNORECASE), "эйчар"),
    (re.compile(r'\b(pr|пиар)\b', re.IGNORECASE), "пиар"),
    (re.compile(r'\b(soft skills|софт скилы|софт скиллс)\b', re.IGNORECASE), "софт-скилы"),
    (re.compile(r'\b(hard skills|хард скилы|хард скиллс)\b', re.IGNORECASE), "хард-скилы"),
    (re.compile(r'\b(online|он-лайн)\b', re.IGNORECASE), "онлайн"),
    (re.compile(r'\b(offline|оф-лайн)\b', re.IGNORECASE), "офлайн"),
    (re.compile(r'\b(ok|okay|ок)\b', re.IGNORECASE), "окей"),
    (re.compile(r'\bmicrosoft\b', re.IGNORECASE), "майкрософт"),
    (re.compile(r'\boffice\b', re.IGNORECASE), "офис"),
    (re.compile(r'\b(excel|exel)\b', re.IGNORECASE), "эксель"),
    (re.compile(r'\bword\b', re.IGNORECASE), "ворд"),
    (re.compile(r'\bpowerpoint\b', re.IGNORECASE), "пауэрпойнт"),
    (re.compile(r'\boutlook\b', re.IGNORECASE), "аутлук"),
    (re.compile(r'\bgoogle\b', re.IGNORECASE), "гугл"),
    (re.compile(r'\bchrome\b', re.IGNORECASE), "хром"),
    (re.compile(r'\byandex\b', re.IGNORECASE), "яндекс"),
    (re.compile(r'\btelegram\b', re.IGNORECASE), "телеграм"),
    (re.compile(r'\bwhatsapp\b', re.IGNORECASE), "ватсап"),
    (re.compile(r'\byoutube\b', re.IGNORECASE), "ютуб"),
    (re.compile(r'\bzoom\b', re.IGNORECASE), "зум"),
    (re.compile(r'\bdiscord\b', re.IGNORECASE), "дискорд"),
    (re.compile(r'\bgithub\b', re.IGNORECASE), "гитхаб"),
    (re.compile(r'\bgitlab\b', re.IGNORECASE), "гитлаб"),
    (re.compile(r'\bgit\b', re.IGNORECASE), "гит"),
    (re.compile(r'\blinux\b', re.IGNORECASE), "линукс"),
    (re.compile(r'\bmacos\b', re.IGNORECASE), "мак-о-эс"),
    (re.compile(r'\bios\b', re.IGNORECASE), "ай-о-эс"),
    (re.compile(r'\bandroid\b', re.IGNORECASE), "андроид"),
    (re.compile(r'\biphone\b', re.IGNORECASE), "айфон"),
    (re.compile(r'\bipad\b', re.IGNORECASE), "айпад"),
    (re.compile(r'\bapple\b', re.IGNORECASE), "эпл"),
    (re.compile(r'\bsamsung\b', re.IGNORECASE), "самсунг"),
    (re.compile(r'\bnvidia\b', re.IGNORECASE), "энвидиа"),
    (re.compile(r'\bamd\b', re.IGNORECASE), "а-эм-дэ"),
    (re.compile(r'\bjava\b', re.IGNORECASE), "джава"),
    (re.compile(r'\bjavascript\b', re.IGNORECASE), "джаваскрипт"),
    (re.compile(r'\btypescript\b', re.IGNORECASE), "тайпскрипт"),
    (re.compile(r'\bhtml\b', re.IGNORECASE), "аш-ти-эм-эль"),
    (re.compile(r'\bcss\b', re.IGNORECASE), "си-эс-эс"),
    (re.compile(r'\bsql\b', re.IGNORECASE), "эс-кью-эль"),
    (re.compile(r'\bjson\b', re.IGNORECASE), "джейсон"),
    (re.compile(r'\bdocker\b', re.IGNORECASE), "докер"),
    (re.compile(r'\bbluetooth\b', re.IGNORECASE), "блютуз"),
    (re.compile(r'\bpdf\b', re.IGNORECASE), "пэ-дэ-эф"),
    (re.compile(r'\bvpn\b', re.IGNORECASE), "ви-пи-эн"),
    (re.compile(r'\bapi\b', re.IGNORECASE), "апи"),
    (re.compile(r'\bcpu\b', re.IGNORECASE), "си-пи-ю"),
    (re.compile(r'\bgpu\b', re.IGNORECASE), "джи-пи-ю"),
    (re.compile(r'\bssd\b', re.IGNORECASE), "эс-эс-ди"),
    (re.compile(r'\bhdd\b', re.IGNORECASE), "эйч-ди-ди"),
    (re.compile(r'\bram\b', re.IGNORECASE), "рам"),
    (re.compile(r'\brom\b', re.IGNORECASE), "ром"),
    (re.compile(r'\bbios\b', re.IGNORECASE), "биос"),
    (re.compile(r'\bhttps\b', re.IGNORECASE), "эйч-ти-ти-пи-эс"),
    (re.compile(r'\bhttp\b', re.IGNORECASE), "эйч-ти-ти-пи"),
    (re.compile(r'\bchatgpt\b', re.IGNORECASE), "чат-джи-пи-ти"),
    (re.compile(r'\bgigachat\b', re.IGNORECASE), "гигачат"),
    (re.compile(r'\bgemini\b', re.IGNORECASE), "джемини"),
    (re.compile(r'\b(e-mail|email)\b', re.IGNORECASE), "имейл"),
    (re.compile(r'\bweb\b', re.IGNORECASE), "веб"),
    (re.compile(r'\bchat\b', re.IGNORECASE), "чат"),
    (re.compile(r'\bpython\b', re.IGNORECASE), "пайтон"),
    (re.compile(r'\bphp\b', re.IGNORECASE), "пи-эйч-пи"),
    (re.compile(r'\bwindows\b', re.IGNORECASE), "виндовс"),
    (re.compile(r'\bmasha\b', re.IGNORECASE), "маша"),
    (re.compile(r'\brobot\b', re.IGNORECASE), "робот"),
    (re.compile(r'\bintel\b', re.IGNORECASE), "интел"),
    (re.compile(r'\bcore\b', re.IGNORECASE), "кор"),
    (re.compile(r'\bcampus\b', re.IGNORECASE), "кампус"),
    (re.compile(r'\bgame\b', re.IGNORECASE), "гейм"),
    (re.compile(r'\bquest\b', re.IGNORECASE), "квест"),
    (re.compile(r'\blevel\b', re.IGNORECASE), "левел"),
    (re.compile(r'\bpro\b', re.IGNORECASE), "про"),
    (re.compile(r'\bsuper\b', re.IGNORECASE), "супер"),
    (re.compile(r'\btop\b', re.IGNORECASE), "топ"),
    (re.compile(r'\bfresh\b', re.IGNORECASE), "фреш"),
    (re.compile(r'\blink\b', re.IGNORECASE), "ссылка"),
    (re.compile(r'\bbot\b', re.IGNORECASE), "бот"),
    (re.compile(r'\bbaza\b', re.IGNORECASE), "база"),
    (re.compile(r'\bstart\b', re.IGNORECASE), "старт"),
    (re.compile(r'\bstop\b', re.IGNORECASE), "стоп"),
    (re.compile(r'\b[qQ]\b'), "кью"),
    (re.compile(r'\b[xX]\b'), "икс"),
    (re.compile(r'\b[wW]\b'), "дубль-вэ"),
]

_SLASH_ACRONYMS = [
    (re.compile(r'\bTCP/IP\b', re.IGNORECASE), "ти-си-пи ай-пи"),
    (re.compile(r'\bCI/CD\b', re.IGNORECASE), "си-ай си-ди"),
    (re.compile(r'\bI/O\b', re.IGNORECASE), "ай-оу"),
    (re.compile(r'\bA/B\b'), "а-бэ"),
]
ACRONYM_REPLACEMENTS = [
    (re.compile(r'\bЧКИ РУК\b', re.IGNORECASE), "че-ка-и рук"),
    (re.compile(r'\bЧКИ\b', re.IGNORECASE), "че-ка-и"),
    (re.compile(r'\bРУК\b'), "рук"),
    (re.compile(r'\bФЭиИТ\b'), "эф-э-и-и-т"),
    (re.compile(r'\bФУиИТ\b'), "эф-у-и-и-т"),
    (re.compile(r'\bРАНХиГС\b', re.IGNORECASE), "ранхигс"),
    (re.compile(r'\bQR[-\s]?код([а-я]*)\b', re.IGNORECASE), r'куар-код\1'),
    (re.compile(r'\bQR\b', re.IGNORECASE), "куар"),
    (re.compile(r'\bUSB\b', re.IGNORECASE), "ю-эс-би"),
    (re.compile(r'\b(SMS|смс)\b', re.IGNORECASE), "эс-эм-эс"),
    (re.compile(r'\b(SIM|сим)[-\s]?карт([а-я]*)\b', re.IGNORECASE), r'сим-карт\2'),
    (re.compile(r'\bGPS\b', re.IGNORECASE), "джи-пи-эс"),
    (re.compile(r'\b3D\b', re.IGNORECASE), "три дэ"),
    (re.compile(r'\b2D\b', re.IGNORECASE), "два дэ"),
    (re.compile(r'\bFAQ\b', re.IGNORECASE), "вопросы и ответы"),
    (re.compile(r'\bCEO\b', re.IGNORECASE), "сео"),
    (re.compile(r'\bID\b', re.IGNORECASE), "ай-ди"),
    (re.compile(r'\bVIP\b', re.IGNORECASE), "вип"),
    (re.compile(r'\bГИБДД\b'), "ги-бэ-дэ-дэ"),
    (re.compile(r'\bИНН\b'), "и-эн-эн"),
    (re.compile(r'\bСПО\b'), "эс-пэ-о"),
    (re.compile(r'\bДПО\b'), "дэ-пэ-о"),
    (re.compile(r'\bМГУ\b'), "эм-гэ-у"),
    (re.compile(r'\bЧГУ\b'), "че-гэ-у"),
    (re.compile(r'\bРФ\b'), "эр-эф"),
    (re.compile(r'\bСША\b'), "сша"),
    (re.compile(r'\bВУЗ\b'), "вуз"),
    (re.compile(r'\bЕГЭ\b'), "егэ"),
    (re.compile(r'\bОГЭ\b'), "огэ"),
    (re.compile(r'\bСНИЛС\b'), "снилс"),
]

_CYR_LETTER_NAMES = {
    'А': 'а', 'Б': 'бэ', 'В': 'вэ', 'Г': 'гэ', 'Д': 'дэ', 'Е': 'е', 'Ё': 'ё',
    'Ж': 'жэ', 'З': 'зэ', 'И': 'и', 'Й': 'и-краткое', 'К': 'ка', 'Л': 'эль',
    'М': 'эм', 'Н': 'эн', 'О': 'о', 'П': 'пэ', 'Р': 'эр', 'С': 'эс', 'Т': 'тэ',
    'У': 'у', 'Ф': 'эф', 'Х': 'ха', 'Ц': 'цэ', 'Ч': 'че', 'Ш': 'ша', 'Щ': 'ща',
    'Ъ': '', 'Ы': 'ы', 'Ь': '', 'Э': 'э', 'Ю': 'ю', 'Я': 'я',
}
_CYR_VOWELS_UP = set("АЕЁИОУЫЭЮЯ")
_WORD_LIKE_ACRONYMS = frozenset({
    "ВУЗ", "ВУЗА", "ВУЗЕ", "ВУЗУ", "ВУЗЫ", "ВУЗОВ", "ВУЗАХ",
    "РУК", "РУКА", "РУКЕ", "ЕГЭ", "ОГЭ", "ГИА", "СНИЛС",
    "ЗАГС", "ЗАГСА", "ЗАГСЕ", "МИД", "МИДА", "ГОСТ", "ГОСТА", "ГОСТУ", "МРОТ",
    "США", "НАТО", "ОПЕК", "ЮНЕСКО", "ТАСС", "ГУМ", "ЦУМ", "ТЮЗ", "ЖЭК",
    "МКАД", "КАД", "БАМ", "НЭП", "СПИД", "ВИЧ", "ДОСААФ", "СПА", "БАД", "БАДЫ",
    "КЭШ", "ЛАЗЕР", "РАДАР", "СОНАР", "ОСАГО", "КАСКО", "МГИМО", "ВГИК", "ГИТИС", "МИФИ",
    "РОБОТ", "МАША", "ХОЛЛ", "ВХОД", "ЭТАЖ", "КУРС", "БАЛЛ", "САЙТ", "ФОТО", "КАФЕ", "МЕНЮ",
    "ДА", "НЕТ", "ИЛИ", "ДЛЯ", "ПРО", "ПРИ", "БЕЗ", "ПОД", "НАД", "КАК", "ЧТО", "КТО",
    "ГДЕ", "ТАК", "ВСЕ", "ВСЁ", "ВАС", "ВАМ", "НАС", "НАМ", "ОНИ", "ОНА", "ОНО", "ЭТО",
    "ВОТ", "ТУТ", "ТАМ", "УЖЕ", "ЕЩЁ", "ЕЩЕ", "ТРИ", "ДВА", "СТО", "АГА", "ОГО", "УРА",
    "ГОД", "ДОМ", "ЗАЛ", "КОД", "МИР", "ЧАС", "ДЕНЬ", "НА", "ДО", "ЗА", "ОТ", "ИЗ",
    "ОБ", "СО", "КО", "ВО", "НЕ", "НИ", "НО", "ЛИ", "БЫ", "ЖЕ", "ТО", "НУ",
    "МЫ", "ВЫ", "ОН", "ТЫ", "ЕЙ", "ИМ", "ИХ", "ЕГО", "ЕЁ", "САМ",
})
_ACRONYM_SUFFIXES = ("ГУ", "ГТУ", "ГПУ", "ГМУ", "ПГУ", "ФНС", "МВД", "ФСБ", "ЭМК")
_CVC_LETTER_ACRONYMS = frozenset({
    "ФОЦ", "БИЦ", "ТЭЦ", "ЦАП", "ПЭТ", "СИЗ", "ВАК", "ЦИК", "КАС", "ФАС", "ФСС", "ПФР", "КНР",
})
_INFLECTED_WORD_ACRONYMS_RE = re.compile(r'\b(ВУЗ|ГОСТ|СНИЛС|ЗАГС|МИД|МРОТ|ТАСС)([а-яё]+)\b')
_THREE_CONS_RE = re.compile(r'[БВГДЖЗЙКЛМНПРСТФХЦЧШЩ]{3,}')


def _expand_russian_acronyms(text: str) -> str:
    text = _INFLECTED_WORD_ACRONYMS_RE.sub(lambda m: m.group(1).lower() + m.group(2), text)
    long_words = re.findall(r'[А-ЯЁа-яё]{5,}', text)
    all_caps_mode = (
        len(long_words) >= 2
        and sum(1 for w in long_words if w.isupper()) / len(long_words) >= 0.7
    )

    def _repl(m: re.Match) -> str:
        word = m.group(1)
        if word in _WORD_LIKE_ACRONYMS:
            return word.lower()
        if (
            len(word) == 3
            and word[0] not in _CYR_VOWELS_UP
            and word[1] in _CYR_VOWELS_UP
            and word[2] not in _CYR_VOWELS_UP
            and word not in _CVC_LETTER_ACRONYMS
        ):
            return word.lower()
        vowels = sum(1 for ch in word if ch in _CYR_VOWELS_UP)
        if all_caps_mode:
            is_acr = (vowels == 0)
        else:
            is_acr = (
                vowels == 0
                or len(word) <= 3
                or (len(word) >= 4 and vowels <= 1)
                or bool(_THREE_CONS_RE.search(word))
                or word.endswith(_ACRONYM_SUFFIXES)
            )
        if not is_acr:
            return word
        parts = [_CYR_LETTER_NAMES.get(ch, ch.lower()) for ch in word]
        parts = [p for p in parts if p]
        return "-".join(parts)

    return re.sub(r'(?<![а-яёА-ЯЁ])([А-ЯЁ]{2,6})(?![а-яёА-ЯЁ])', _repl, text)


_LATIN_EN_LETTERS = {
    'a': 'эй', 'b': 'би', 'c': 'си', 'd': 'ди', 'e': 'и', 'f': 'эф',
    'g': 'джи', 'h': 'эйч', 'i': 'ай', 'j': 'джей', 'k': 'кей', 'l': 'эль',
    'm': 'эм', 'n': 'эн', 'o': 'оу', 'p': 'пи', 'q': 'кью', 'r': 'ар',
    's': 'эс', 't': 'ти', 'u': 'ю', 'v': 'ви', 'w': 'дабл-ю', 'x': 'икс',
    'y': 'вай', 'z': 'зет',
}
_LATIN_PHONETIC_RULES = [
    (re.compile(r'tion$'), 'шн'),
    (re.compile(r'sion$'), 'жн'),
    (re.compile(r'dge'), 'дж'),
    (re.compile(r'igh'), 'ай'),
    (re.compile(r'ght'), 'т'),
    (re.compile(r'tch'), 'ч'),
    (re.compile(r'shch'), 'щ'),
    (re.compile(r'sch'), 'ш'),
    (re.compile(r'sh'), 'ш'),
    (re.compile(r'ch'), 'ч'),
    (re.compile(r'ph'), 'ф'),
    (re.compile(r'th'), 'т'),
    (re.compile(r'zh'), 'ж'),
    (re.compile(r'kh'), 'х'),
    (re.compile(r'ts'), 'ц'),
    (re.compile(r'qu'), 'кв'),
    (re.compile(r'ck'), 'к'),
    (re.compile(r'^wh'), 'в'),
    (re.compile(r'^wr'), 'р'),
    (re.compile(r'^kn'), 'н'),
]
_LATIN_VOWEL_DIGRAPHS = [
    (re.compile(r'oo'), 'у'),
    (re.compile(r'ee'), 'и'),
    (re.compile(r'ea'), 'и'),
    (re.compile(r'ou'), 'ау'),
    (re.compile(r'ow$'), 'оу'),
    (re.compile(r'ai'), 'эй'),
    (re.compile(r'ay'), 'эй'),
    (re.compile(r'ey$'), 'ей'),
    (re.compile(r'oi'), 'ой'),
    (re.compile(r'oy'), 'ой'),
    (re.compile(r'ya'), 'я'),
    (re.compile(r'yu'), 'ю'),
    (re.compile(r'yo'), 'ё'),
    (re.compile(r'ye'), 'е'),
]

LATIN_CHARS = {
    'a': 'а', 'b': 'б', 'c': 'к', 'd': 'д', 'e': 'е', 'f': 'ф',
    'g': 'г', 'h': 'х', 'i': 'и', 'j': 'дж', 'k': 'к', 'l': 'л',
    'm': 'м', 'n': 'н', 'o': 'о', 'p': 'п', 'q': 'кью', 'r': 'р',
    's': 'с', 't': 'т', 'u': 'у', 'v': 'в', 'w': 'в', 'x': 'кс',
    'y': 'и', 'z': 'з'
}

def transliterate_residual_latin(text: str) -> str:
    def _repl(m):
        raw = m.group(0)
        w = raw.lower()
        if len(w) == 1:
            single_map = {
                'a': 'а', 'b': 'бэ', 'c': 'цэ', 'd': 'дэ', 'e': 'е', 'f': 'эф',
                'g': 'гэ', 'h': 'аш', 'i': 'и', 'j': 'джей', 'k': 'ка', 'l': 'эль',
                'm': 'эм', 'n': 'эн', 'o': 'о', 'p': 'пэ', 'q': 'кью', 'r': 'эр',
                's': 'эс', 't': 'тэ', 'u': 'у', 'v': 'вэ', 'w': 'дубль-вэ', 'x': 'икс',
                'y': 'игрек', 'z': 'зет'
            }
            return single_map.get(w, w)
        if raw.isupper() and 2 <= len(raw) <= 5 and not any(v in raw for v in 'AEIOUY'):
            return "-".join(_LATIN_EN_LETTERS.get(c, c) for c in w)
        for pat, ru in _LATIN_PHONETIC_RULES:
            w = pat.sub(ru, w)
        for pat, ru in _LATIN_VOWEL_DIGRAPHS:
            w = pat.sub(ru, w)
        w = re.sub(r'c(?=[eiy])', 'с', w)
        w = re.sub(r'ge$', 'дж', w)
        w = w.replace('x', 'кс')
        w = re.sub(r'^e', 'э', w)
        if len(w) >= 4 and w.endswith('e') and re.search(r'[aeiouyаеёиоуыэюя].*[^aeiouyаеёиоуыэюя]e$', w):
            w = w[:-1]
        out = ''.join(LATIN_CHARS.get(c, c) for c in w)
        return out + (' ' if (m.end() < len(text) and text[m.end()].isdigit()) else '')

    def _repl_with_digit_sep(m):
        res = _repl(m)
        if m.end() < len(text) and text[m.end()].isdigit() and not res.endswith(' '):
            return res + ' '
        return res

    return re.sub(r'[a-zA-Z]+', _repl_with_digit_sep, text)


_SUBSCRIPT_TRANS = str.maketrans('₀₁₂₃₄₅₆₇₈₉', '0123456789')
_SUPERSCRIPT_TRANS = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻', '0123456789+-')

_CHEMICAL_ELEMENTS = {
    "H": "аш", "He": "гелий", "Li": "литий", "Be": "бериллий", "B": "бор",
    "C": "цэ", "N": "эн", "O": "о", "F": "фтор", "Ne": "неон",
    "Na": "натрий", "Mg": "магний", "Al": "алюминий", "Si": "кремний", "P": "пэ",
    "S": "эс", "Cl": "хлор", "Ar": "аргон", "K": "калий", "Ca": "кальций",
    "Sc": "скандий", "Ti": "титан", "V": "ванадий", "Cr": "хром", "Mn": "марганец",
    "Fe": "феррум", "Co": "кобальт", "Ni": "никель", "Cu": "купрум", "Zn": "цинк",
    "Ga": "галлий", "Ge": "германий", "As": "мышьяк", "Se": "селен", "Br": "бром",
    "Kr": "криптон", "Rb": "рубидий", "Sr": "стронций", "Y": "иттрий", "Zr": "цирконий",
    "Nb": "ниобий", "Mo": "молибден", "Tc": "технеций", "Ru": "рутений", "Rh": "родий",
    "Pd": "палладий", "Ag": "аргентум", "Cd": "кадмий", "In": "индий", "Sn": "олово",
    "Sb": "сурьма", "Te": "теллур", "I": "йод", "Xe": "ксенон", "Cs": "цезий",
    "Ba": "барий", "La": "лантан", "Ce": "церий", "Pr": "празеодим", "Nd": "неодим",
    "Pm": "прометий", "Sm": "самарий", "Eu": "европий", "Gd": "гадолиний", "Tb": "тербий",
    "Dy": "диспрозий", "Ho": "гольмий", "Er": "эрбий", "Tm": "тулий", "Yb": "иттербий",
    "Lu": "лютеций", "Hf": "гафний", "Ta": "тантал", "W": "вольфрам", "Re": "рений",
    "Os": "осмий", "Ir": "иридий", "Pt": "платина", "Au": "аурум", "Hg": "ртуть",
    "Tl": "таллий", "Pb": "плюмбум", "Bi": "висмут", "Po": "полоний", "At": "астат",
    "Rn": "радон", "Fr": "франций", "Ra": "радий", "Ac": "актиний", "Th": "торий",
    "Pa": "протактиний", "U": "уран", "Np": "нептуний", "Pu": "плутоний", "Am": "америций",
    "Cm": "кюрий", "Bk": "берклий", "Cf": "калифорний", "Es": "эйнштейний", "Fm": "фермий",
    "Md": "менделевий", "No": "нобелий", "Lr": "лоуренсий", "Rf": "резерфордий", "Db": "дубний",
    "Sg": "сиборгий", "Bh": "борий", "Hs": "хассий", "Mt": "мейтнерий", "Ds": "дармштадтий",
    "Rg": "рентгений", "Cn": "коперниций", "Nh": "нихоний", "Fl": "флеровий", "Mc": "московий",
    "Lv": "ливерморий", "Ts": "теннессин", "Og": "оганесон",
}
_CHEMICAL_EXCLUDE = frozenset({
    "IT", "AI", "VR", "AR", "HR", "PR", "OK", "OS", "IP", "PC", "CS", "US", "UK", "EU", "UN",
    "NO", "CO", "IN", "IS", "ON", "OF", "OR", "AT", "AS", "AM", "PM", "UP", "BY", "TO", "GO",
    "DO", "SO", "IF", "HE", "WE", "ME", "BE", "HI", "USB", "SMS", "GPS", "CPU", "GPU", "PDF",
    "PHP", "SQL", "HTML", "CSS", "VPN", "API", "RAM", "ROM", "SSD", "HDD", "BIOS", "HTTP",
    "HTTPS", "JSON", "XML", "CSV", "ZIP", "B2B", "B2C", "C2C", "P2P", "H264", "WIFI", "IOS",
    "MACOS", "LATEX", "HORECA", "CAFE", "LIFE", "COOP", "SITE", "INFO", "NOSQL", "BASE",
    "CORE", "CASE", "TIME", "MORE", "FIRE", "WIRE",
})
_HOMONUCLEAR_MOLECULES = frozenset({"H2", "O2", "O3", "N2", "F2", "Cl2", "Br2", "I2", "S8", "P4"})
_CHEM_BINARY_ANIONS = frozenset({"O", "S", "F", "Cl", "Br", "I", "H", "N", "P", "C"})
_CHEM_GROUP_MULT = {2: "дважды", 3: "трижды", 4: "четырежды"}
_CHEM_TOKEN_RE = re.compile(r'(?<![A-Za-zА-ЯЁа-яё])([A-Z\(][A-Za-z0-9₀-₉\(\)]*)(?![A-Za-zА-ЯЁа-яё0-9])')
_CHEM_PAREN_TOKEN_RE = re.compile(
    r'(?<![A-Za-zА-ЯЁа-яё])([A-Za-z0-9₀-₉\(\)]*\([A-Za-z0-9₀-₉]+\)[2-9₂-₉][A-Za-z0-9₀-₉\(\)]*)(?![A-Za-zА-ЯЁа-яё0-9])'
)


def _parse_chem_segment(seg: str) -> tuple[list[str], list[str], bool, bool] | None:
    words: list[str] = []
    syms: list[str] = []
    has_digit = False
    has_mixed_case = False
    pos = 0
    n = len(seg)
    while pos < n:
        ch = seg[pos]
        if not ('A' <= ch <= 'Z'):
            return None
        sym = ch
        pos += 1
        if pos < n and ('a' <= seg[pos] <= 'z'):
            sym += seg[pos]
            pos += 1
            has_mixed_case = True
        if sym not in _CHEMICAL_ELEMENTS:
            return None
        syms.append(sym)
        words.append(_CHEMICAL_ELEMENTS[sym])
        d_start = pos
        while pos < n and seg[pos].isdigit():
            pos += 1
        if pos > d_start:
            idx_val = int(seg[d_start:pos])
            if idx_val == 0 or idx_val > 99:
                return None
            has_digit = True
            words.append(num2words(idx_val, lang='ru'))
    if not syms:
        return None
    return words, syms, has_digit, has_mixed_case


def _chem_token_to_ru(raw_tok: str) -> str | None:
    had_subscript = any('\u2080' <= c <= '\u2089' for c in raw_tok)
    norm_tok = raw_tok.translate(_SUBSCRIPT_TRANS)
    if norm_tok.upper() in _CHEMICAL_EXCLUDE:
        return None

    words: list[str] = []
    all_syms: list[str] = []
    any_digit = False
    any_mixed_case = False
    pos = 0
    n = len(norm_tok)
    while pos < n:
        if norm_tok[pos] == '(':
            end_p = norm_tok.find(')', pos + 1)
            if end_p == -1:
                return None
            inner = norm_tok[pos + 1:end_p]
            inner_parsed = _parse_chem_segment(inner)
            if not inner_parsed:
                return None
            in_words, in_syms, in_dig, in_mix = inner_parsed
            words.extend(in_words)
            all_syms.extend(in_syms)
            any_digit = any_digit or in_dig
            any_mixed_case = any_mixed_case or in_mix
            pos = end_p + 1
            d_start = pos
            while pos < n and norm_tok[pos].isdigit():
                pos += 1
            if pos == d_start:
                return None
            mult_val = int(norm_tok[d_start:pos])
            if mult_val < 2 or mult_val > 99:
                return None
            any_digit = True
            words.append(_CHEM_GROUP_MULT.get(mult_val, num2words(mult_val, lang='ru')))
        else:
            nxt_p = norm_tok.find('(', pos)
            seg = norm_tok[pos:] if nxt_p == -1 else norm_tok[pos:nxt_p]
            seg_parsed = _parse_chem_segment(seg)
            if not seg_parsed:
                return None
            s_words, s_syms, s_dig, s_mix = seg_parsed
            words.extend(s_words)
            all_syms.extend(s_syms)
            any_digit = any_digit or s_dig
            any_mixed_case = any_mixed_case or s_mix
            pos = n if nxt_p == -1 else nxt_p

    total_elems = len(all_syms)
    if total_elems >= 2:
        if not (any_digit or any_mixed_case):
            return None
        if not any_digit:
            is_binary_salt = (total_elems == 2 and all_syms[-1] in _CHEM_BINARY_ANIONS)
            is_hydroxide_or_cyanide = (total_elems == 3 and tuple(all_syms[-2:]) in {("O", "H"), ("C", "N")})
            if not (is_binary_salt or is_hydroxide_or_cyanide):
                return None
        return " ".join(words)
    if total_elems == 1 and any_digit and (norm_tok in _HOMONUCLEAR_MOLECULES or had_subscript):
        return " ".join(words)
    return None


def _normalize_chemical_formulas(text: str, parens_only: bool = False) -> str:
    pat = _CHEM_PAREN_TOKEN_RE if parens_only else _CHEM_TOKEN_RE

    def _repl(m: re.Match) -> str:
        tok = m.group(1)
        res = _chem_token_to_ru(tok)
        if not res:
            return tok
        prefix = " " if (m.start() > 0 and text[m.start() - 1].isdigit()) else ""
        return prefix + res

    return pat.sub(_repl, text)


_MATH_VAR_NAMES = {
    'a': 'а', 'b': 'бэ', 'c': 'цэ', 'd': 'дэ', 'e': 'е', 'f': 'эф',
    'g': 'жэ', 'h': 'аш', 'i': 'и', 'j': 'йот', 'k': 'ка', 'l': 'эль',
    'm': 'эм', 'n': 'эн', 'o': 'о', 'p': 'пэ', 'q': 'ку', 'r': 'эр',
    's': 'эс', 't': 'тэ', 'u': 'у', 'v': 'вэ', 'w': 'дубль-вэ',
    'x': 'икс', 'y': 'игрек', 'z': 'зет',
}
_MATH_FUNC_NAMES = {
    'sin': 'синус', 'cos': 'косинус', 'tan': 'тангенс', 'tg': 'тангенс',
    'ctg': 'котангенс', 'log': 'логарифм', 'ln': 'натуральный логарифм',
    'exp': 'экспонента', 'max': 'максимум', 'min': 'минимум', 'pi': 'пи',
}
_NON_MATH_LATIN_WORDS = frozenset({
    "the", "and", "for", "not", "are", "but", "you", "all", "can", "had",
    "her", "was", "one", "our", "out", "day", "get", "has", "him", "his",
    "how", "its", "let", "may", "new", "now", "old", "see", "two", "way",
    "who", "boy", "did", "man", "men", "she", "use", "pro", "top", "bot",
    "web", "app", "url", "api", "sql", "php", "css", "pdf", "zip", "git",
    "cpu", "gpu", "ram", "rom", "ssd", "hdd", "led", "pin", "sim", "vip",
    "lab", "doc", "win", "mac", "ios", "usb", "sms", "gps", "dvd", "faq",
    "ceo", "bit", "bar", "box", "key", "map", "run", "set", "end", "raw",
    "xml", "csv",
})
_GREEK_MATH_WORDS = (
    "пи|дельта|альфа|бета|гамма|лямбда|мю|омега|ро|сигма|фи|эта|тау|бесконечность"
)
_GREEK_MAP = [
    ('π', ' пи '), ('Δ', ' дельта '), ('δ', ' дельта '), ('α', ' альфа '),
    ('β', ' бета '), ('γ', ' гамма '), ('λ', ' лямбда '), ('μ', ' мю '),
    ('ω', ' омега '), ('Ω', ' омега '), ('ρ', ' ро '), ('σ', ' сигма '),
    ('φ', ' фи '), ('η', ' эта '), ('τ', ' тау '), ('∞', ' бесконечность '),
]
_MATH_OPERAND_CORE = (
    r'(?:\d+(?:[.,]\d+)?|[A-Za-z]{1,3}\d*|\d+[A-Za-z]{1,2}|'
    + _GREEK_MATH_WORDS
    + r')'
)
_MATH_DEGREE_SFX = r'(?:\s+в\s+(?:квадрате|кубе|степени\s+\d+))'
_MATH_OPERAND_RE = _MATH_OPERAND_CORE + r'(?:' + _MATH_DEGREE_SFX + r')?'
_MATH_OP_RE = r'(?:<=|>=|[=≈≠≤≥+\*×·÷/]|(?<!\S)[-−](?!\S)|(?<=[A-Za-z0-9])[-−](?=[A-Za-z0-9]))'
_MATH_SPAN_RE = re.compile(
    r'(?<![A-Za-zА-ЯЁа-яё0-9])('
    + _MATH_OPERAND_RE
    + r'(?:\s*' + _MATH_OP_RE + r'\s*' + _MATH_OPERAND_RE + r')+)'
    + r'(?![A-Za-zА-ЯЁа-яё0-9])'
)
_MATH_TOKENIZE_RE = re.compile(
    r'<=|>=|[=≈≠≤≥+\*×·÷/\-−]|' + _MATH_OPERAND_CORE
)
_MATH_OP_TEXT = {
    '=': 'равно', '≈': 'примерно равно', '≠': 'не равно',
    '≤': 'меньше или равно', '<=': 'меньше или равно',
    '≥': 'больше или равно', '>=': 'больше или равно',
    '+': 'плюс', '*': 'умножить на', '×': 'умножить на',
    '·': 'умножить на', '/': 'делить на', '÷': 'делить на',
    '-': 'минус', '−': 'минус',
}


def _convert_math_operand_token(tok: str) -> str:
    low = tok.lower()
    if low in _MATH_FUNC_NAMES:
        return _MATH_FUNC_NAMES[low]
    m_dl = re.match(r'^(\d+)([A-Za-z]{1,2})$', tok)
    if m_dl:
        vars_ru = " ".join(_MATH_VAR_NAMES[c.lower()] for c in m_dl.group(2))
        return f"{m_dl.group(1)} {vars_ru}"
    m_ld = re.match(r'^([A-Za-z]{1,2})(\d+)$', tok)
    if m_ld:
        vars_ru = " ".join(_MATH_VAR_NAMES[c.lower()] for c in m_ld.group(1))
        return f"{vars_ru} {m_ld.group(2)}"
    if re.match(r'^[A-Za-z]{1,3}$', tok):
        if low in _NON_MATH_LATIN_WORDS:
            return tok
        return " ".join(_MATH_VAR_NAMES[c] for c in low)
    return tok


_ROMAN_TO_INT = {
    "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10,
    "XI": 11, "XII": 12, "XIII": 13, "XIV": 14, "XV": 15, "XVI": 16, "XVII": 17, "XVIII": 18,
    "XIX": 19, "XX": 20, "XXI": 21, "XXII": 22, "XXIII": 23, "XXIV": 24, "XXV": 25,
    "XXVI": 26, "XXVII": 27, "XXVIII": 28, "XXIX": 29, "XXX": 30,
}
_ROMAN_NUM_PATTERN = re.compile(
    r'\b(XXX|XXIX|XXVIII|XXVII|XXVI|XXV|XXIV|XXIII|XXII|XXI|XX|XIX|XVIII|XVII|XVI|XV|XIV|XIII|XII|XI|IX|VIII|VII|VI|IV|V|III|II|I)'
    r'\s+(?i:(век[аеу]?|курс[аеу]?|семестр[аеу]?|этап[аеу]?|том[аеу]?|квартал[аеу]?))\b'
)


def _roman_num_replacer(m: re.Match) -> str:
    val = _ROMAN_TO_INT.get(m.group(1))
    noun = m.group(2)
    if val is None:
        return m.group(0)
    nom = num2words(val, lang='ru', to='ordinal')
    n_low = noun.lower()
    if n_low.endswith('е'):
        ord_word = (nom[:-6] + 'третьем') if nom.endswith('третий') else (nom[:-2] + 'ом')
    elif n_low.endswith('а'):
        ord_word = (nom[:-6] + 'третьего') if nom.endswith('третий') else (nom[:-2] + 'ого')
    elif n_low.endswith('у'):
        ord_word = (nom[:-6] + 'третьему') if nom.endswith('третий') else (nom[:-2] + 'ому')
    else:
        ord_word = nom
    return f"{ord_word} {noun}"


def _unit_plural_ru(n: int, one: str, few: str, many: str) -> str:
    rem100 = abs(n) % 100
    rem10 = abs(n) % 10
    if 11 <= rem100 <= 19:
        return many
    if rem10 == 1:
        return one
    if 2 <= rem10 <= 4:
        return few
    return many


def _expand_scale_word(raw_unit: str, val: int | None = None, fractional: bool = False) -> str:
    u = (raw_unit or "").lower().rstrip(".")
    if fractional:
        return {"млн": "миллиона", "тыс": "тысячи", "млрд": "миллиарда"}.get(u, raw_unit)
    if val is not None:
        if u == "тыс":
            return _unit_plural_ru(val, "тысяча", "тысячи", "тысяч")
        if u == "млн":
            return _unit_plural_ru(val, "миллион", "миллиона", "миллионов")
        if u == "млрд":
            return _unit_plural_ru(val, "миллиард", "миллиарда", "миллиардов")
    return raw_unit


_CURRENCY_FORMS = {
    "$": ("доллар", "доллара", "долларов"),
    "€": ("евро", "евро", "евро"),
    "₽": ("рубль", "рубля", "рублей"),
    "£": ("фунт", "фунта", "фунтов"),
}
_CURRENCY_GEN_SG = {
    "$": "доллара",
    "€": "евро",
    "₽": "рубля",
    "£": "фунта",
    "@": "собака",
    "&": "амперсанд",
}
_CURRENCY_SINGLE = {
    "$": "доллар",
    "€": "евро",
    "₽": "рубль",
    "£": "фунт",
}
_EXCEL_RANGE_COLON_RE = re.compile(
    r'(\$?[A-Za-z]{1,3}\$\d+|\$[A-Za-z]{1,3}\d+):(\$?[A-Za-z]{1,3}\$?\d+)'
)
_EXCEL_CELL_REF_RE = re.compile(
    r'(?<![A-Za-zА-ЯЁа-яё0-9])(\$)?([A-Za-z]{1,3})(\$)?(\d+)(?![A-Za-zА-ЯЁа-яё0-9])'
)


def _normalize_symbols_and_currency(text: str) -> str:
    if not text or not any(ch in text for ch in "$€₽£№§@&"):
        return text

    text = _EXCEL_RANGE_COLON_RE.sub(r'\1 — \2', text)

    def _cell_repl(m: re.Match) -> str:
        dol1, col, dol2, row = m.group(1), m.group(2), m.group(3), m.group(4)
        if not (dol1 or dol2):
            return m.group(0)
        col_ru = " ".join(_MATH_VAR_NAMES[c.lower()] for c in col)
        parts = []
        if dol1:
            parts.append("доллар")
        parts.append(col_ru)
        if dol2:
            parts.append("доллар")
        parts.append(row)
        return " ".join(parts)

    text = _EXCEL_CELL_REF_RE.sub(_cell_repl, text)

    _scale_word_pat = r'(?:тысяч\w*|миллион\w*|миллиард\w*|тыс|млн|млрд)'
    _half_scale_phrase = r'(?:полтор[аы]|(?:[а-яё]+\s+){1,4}с\s+половиной)\s+' + _scale_word_pat
    _dec_phrase = r'(?:[а-яё]+\s+){1,6}(?:целая|целых)\s+(?:[а-яё]+\s+){1,6}(?:десятая|десятых|сотая|сотых|тысячная|тысячных)'
    _dec_scale_phrase = _dec_phrase + r'\s+' + _scale_word_pat

    def _scale_phrase_repl(sym: str, phrase: str, has_dot_before_sym: bool = False) -> str:
        parts = phrase.split()
        parts[-1] = _expand_scale_word(parts[-1], fractional=True)
        return f"{' '.join(parts)} {_CURRENCY_FORMS[sym][2]}"

    text = re.sub(
        r'(?<![\wа-яёА-ЯЁ0-9])([\$€₽£])\s*(' + _half_scale_phrase + r'|' + _dec_scale_phrase + r')\b',
        lambda m: _scale_phrase_repl(m.group(1), m.group(2)),
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r'\b(' + _half_scale_phrase + r'|' + _dec_scale_phrase + r')\s*\.?\s*([\$€₽£])(?![\wа-яёА-ЯЁ0-9])',
        lambda m: _scale_phrase_repl(m.group(2), m.group(1)),
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r'(?<![\wа-яёА-ЯЁ0-9])([\$€₽£])\s*(\d+)\s*(' + _scale_word_pat + r')(?![а-яёА-ЯЁ\w])',
        lambda m: f"{int(m.group(2))} {_expand_scale_word(m.group(3), val=int(m.group(2)))} {_CURRENCY_FORMS[m.group(1)][2]}",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r'\b(\d+)\s*(' + _scale_word_pat + r')\s*\.?\s*([\$€₽£])(?![\wа-яёА-ЯЁ0-9])',
        lambda m: f"{int(m.group(1))} {_expand_scale_word(m.group(2), val=int(m.group(1)))} {_CURRENCY_FORMS[m.group(3)][2]}",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r'(?<![\wа-яёА-ЯЁ0-9])([\$€₽£])\s*(' + _dec_phrase + r')\b',
        lambda m: f"{m.group(2)} {_CURRENCY_GEN_SG[m.group(1)]}",
        text,
    )
    text = re.sub(
        r'\b(' + _dec_phrase + r')\s*([\$€₽£])(?![\wа-яёА-ЯЁ0-9])',
        lambda m: f"{m.group(1)} {_CURRENCY_GEN_SG[m.group(2)]}",
        text,
    )
    text = re.sub(
        r'(?<![\wа-яёА-ЯЁ0-9])([\$€₽£])\s*(\d+)\b',
        lambda m: f"{int(m.group(2))} {_unit_plural_ru(int(m.group(2)), *_CURRENCY_FORMS[m.group(1)])}",
        text,
    )
    text = re.sub(
        r'\b(\d+)\s*([\$€₽£])(?![\wа-яёА-ЯЁ0-9])',
        lambda m: f"{int(m.group(1))} {_unit_plural_ru(int(m.group(1)), *_CURRENCY_FORMS[m.group(2)])}",
        text,
    )

    text = re.sub(r'№\s*(?=\d)', 'номер ', text)
    text = text.replace('№', ' номер ')
    text = re.sub(r'§\s*(?=\d)', 'параграф ', text)
    text = text.replace('§', ' параграф ')

    text = re.sub(
        r'\b(знак[аеу]?|символ[аеу]?|знач(?:ок|к[аеу]))\s+([\$€₽£@&])',
        lambda m: f"{m.group(1)} {_CURRENCY_GEN_SG[m.group(2)]}",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r'([\$€₽£])', lambda m: f" {_CURRENCY_SINGLE[m.group(1)]} ", text)
    text = re.sub(r'[ \t]{2,}', ' ', text)
    return text


def _normalize_math_formulas(text: str) -> str:
    if not text:
        return text

    text = re.sub(r'https?://\S+', '', text)

    text = re.sub(
        r'(\b(?:дом(?:е|а|у)?|корпус(?:е|а|у)?|д\.|к\.)\s*)(\d+)/(\d+)\b',
        r'\1\2 дробь \3',
        text,
        flags=re.IGNORECASE,
    )

    def _temp_c_repl(m: re.Match) -> str:
        raw_num = m.group(1)
        has_c = bool(m.group(2))
        is_neg = raw_num.startswith('-')
        val = int(raw_num[1:] if is_neg else raw_num)
        num_str = f"минус {val}" if is_neg else str(val)
        deg = _unit_plural_ru(val, "градус", "градуса", "градусов")
        return f"{num_str} {deg} Цельсия" if has_c else f"{num_str} {deg}"

    text = re.sub(r'(?<![\wа-яёА-ЯЁ0-9])(-?\d+)\s*°\s*([CСcс])?(?![A-Za-zА-ЯЁа-яё])', _temp_c_repl, text)

    _AREA_VOL_FORMS = {
        ("м", 2): ("квадратный метр", "квадратных метра", "квадратных метров"),
        ("км", 2): ("квадратный километр", "квадратных километра", "квадратных километров"),
        ("см", 2): ("квадратный сантиметр", "квадратных сантиметра", "квадратных сантиметров"),
        ("мм", 2): ("квадратный миллиметр", "квадратных миллиметра", "квадратных миллиметров"),
        ("м", 3): ("кубический метр", "кубических метра", "кубических метров"),
        ("см", 3): ("кубический сантиметр", "кубических сантиметра", "кубических сантиметров"),
        ("мм", 3): ("кубический миллиметр", "кубических миллиметра", "кубических миллиметров"),
    }

    def _unit_dim_repl(m: re.Match) -> str:
        val = int(m.group(1))
        unit = m.group(2).lower()
        power = 2 if ('2' in m.group(3) or '²' in m.group(3)) else 3
        forms = _AREA_VOL_FORMS.get((unit, power))
        if not forms:
            return m.group(0)
        return f"{val} {_unit_plural_ru(val, *forms)}"

    text = re.sub(r'\b(\d+)\s*(км|см|мм|м)\s*(²|\^2(?![0-9])|³|\^3(?![0-9]))', _unit_dim_repl, text, flags=re.IGNORECASE)

    text = _normalize_chemical_formulas(text, parens_only=False)

    for gr, ru in _GREEK_MAP:
        text = text.replace(gr, ru)

    def _sqrt_repl(m: re.Match) -> str:
        inner = m.group(1)
        if inner.isalpha():
            inner_ru = _convert_math_operand_token(inner)
        else:
            inner_ru = inner
        return f" корень из {inner_ru} "

    text = re.sub(r'√\s*\(?(\d+|[A-Za-z]{1,3})\)?', _sqrt_repl, text)

    text = re.sub(r'(?:²|\^2(?![0-9]))', ' в квадрате ', text)
    text = re.sub(r'(?:³|\^3(?![0-9]))', ' в кубе ', text)
    text = re.sub(r'\^(\d+)', r' в степени \1 ', text)

    def _sup_repl(m: re.Match) -> str:
        digits = m.group(0).translate(_SUPERSCRIPT_TRANS)
        return f' в степени {digits} ' if digits.isdigit() else ' '

    text = re.sub(r'[⁰¹⁴⁵⁶⁷⁸⁹]+', _sup_repl, text)
    text = re.sub(r'\s+', ' ', text)

    def _math_span_repl(m: re.Match) -> str:
        expr = m.group(1)
        has_eq = bool(re.search(r'[=≈≠≤≥]|<=|>=', expr))
        has_strong_op = bool(re.search(r'[+\*×·÷]', expr))
        has_div = ('/' in expr)
        has_latin = bool(re.search(r'[A-Za-z]', expr)) or bool(re.search(r'\b(?:' + _GREEK_MATH_WORDS + r')\b', expr))
        if has_eq or has_strong_op:
            pass
        elif has_div and has_latin and re.search(r'\s/\s', expr) and all(
            re.match(r'^(?:\d+(?:[.,]\d+)?|[A-Za-z](?:\d+)?)$', t)
            for t in re.split(r'\s*/\s*', expr.strip())
        ):
            pass
        elif re.search(r'\s[-−]\s', expr) and all(
            re.match(r'^(?:\d+(?:[.,]\d+)?|[A-Za-z])$', t)
            for t in re.split(r'\s*[-−]\s*', expr.strip())
        ) and has_latin:
            pass
        else:
            return expr

        pieces: list[str] = []
        last = 0
        for tm in _MATH_TOKENIZE_RE.finditer(expr):
            if tm.start() > last:
                between = expr[last:tm.start()].strip()
                if between:
                    pieces.append(between)
            tok = tm.group(0)
            if tok in _MATH_OP_TEXT:
                pieces.append(_MATH_OP_TEXT[tok])
            else:
                pieces.append(_convert_math_operand_token(tok))
            last = tm.end()
        tail = expr[last:].strip()
        if tail:
            pieces.append(tail)
        return " ".join(pieces)

    text = _MATH_SPAN_RE.sub(_math_span_repl, text)

    text = re.sub(
        r'(?<![A-Za-zА-ЯЁа-яё0-9])([A-Za-z]{1,2})(\s+в\s+(?:квадрате|кубе|степени\s+\d+))(?![A-Za-zА-ЯЁа-яё0-9])',
        lambda m: f"{' '.join(_MATH_VAR_NAMES[c.lower()] for c in m.group(1))}{m.group(2)}",
        text,
    )

    text = re.sub(r'(?<![\wа-яёА-ЯЁ0-9])[-−](\d+)', r'минус \1', text)
    return text

STAGE_DIRECTION_BRACKETS = re.compile(r'(\*[^*]*\*|\([^)]*\)|\[[^\]]*\]|\{[^}]*\})')

ACTION_STEMS = (
    'поправля', 'подмигива', 'подмигну', 'улыба', 'улыбну',
    'усмеха', 'смеет', 'смеёт', 'смея', 'рассмея', 'хихика', 'вздыха', 'вздохну',
    'печата', 'машет', 'помаха', 'разводит', 'развела',
    'пожима', 'пожала', 'пожал', 'пожав', 'кива', 'кивну', 'кача', 'смотрит',
    'выпрямля', 'взглянул', 'глядит', 'чешет', 'почесыва',
    'поворачива', 'поверну', 'наклоня', 'наклони', 'перемина'
)

ACTION_ADVERBS = {
    'весело', 'хитро', 'лукаво', 'грустно', 'быстро', 'задумчиво',
    'широко', 'тихо', 'громко', 'гордо', 'игриво', 'таинственно',
    'смеясь', 'улыбаясь', 'тяжело', 'легко', 'слегка', 'чуть'
}

COMMON_SPEECH_EXCLUSIONS = {
    'пожалуйста', 'пожалуй', 'смело', 'смени', 'смешно', 'поправка', 'качай', 'смотри', 'смотрите'
}

def _strip_leading_action(text: str) -> str:
    s = text.strip()
    words = s.split()
    if not words:
        return s

    w0_clean = re.sub(r'^[^\w]+|[^\w]+$', '', words[0]).lower()
    if w0_clean in COMMON_SPEECH_EXCLUSIONS:
        return s

    has_action = False
    start_offset = 0

    for stem in ACTION_STEMS:
        if w0_clean.startswith(stem):
            has_action = True
            start_offset = 1
            break

    if not has_action and len(words) > 1 and w0_clean in ACTION_ADVERBS:
        w1_clean = re.sub(r'^[^\w]+|[^\w]+$', '', words[1]).lower()
        for stem in ACTION_STEMS:
            if w1_clean.startswith(stem):
                has_action = True
                start_offset = 2
                break

    if not has_action and len(words) > 2 and words[0].lower() == 'с' and words[1].lower() in ('улыбкой', 'усмешкой', 'вздохом'):
        w2_clean = re.sub(r'^[^\w]+|[^\w]+$', '', words[2]).lower()
        for stem in ACTION_STEMS:
            if w2_clean.startswith(stem):
                has_action = True
                start_offset = 3
                break

    if not has_action:
        return s

    for idx in range(start_offset, min(len(words), 10)):
        word = words[idx]
        if words[idx-1].endswith(':') or words[idx-1] in ('—', '-'):
            return " ".join(words[idx:]).strip(" «\"")
        clean_word = word.strip("«\"'„“")
        if clean_word and clean_word[0].isupper():
            return " ".join(words[idx:]).strip()

    return ""

def strip_stage_directions(text: str) -> str:
    if not text:
        return ""

    cleaned = STAGE_DIRECTION_BRACKETS.sub('', text)

    parts = re.split(r'([.!?]+\s*)', cleaned)
    new_parts = []
    pending_delim = ""
    for p in parts:
        if not p:
            continue
        if re.match(r'^[.!?]+\s*$', p):
            if new_parts:
                pending_delim = p
        else:
            action_stripped = _strip_leading_action(p)
            if action_stripped:
                if pending_delim:
                    new_parts.append(pending_delim)
                    pending_delim = ""
                new_parts.append(action_stripped)
            else:
                pending_delim = ""

    if pending_delim and new_parts:
        new_parts.append(pending_delim)

    cleaned = "".join(new_parts)
    cleaned = re.sub(r'\.{2,}', '.', cleaned)
    cleaned = re.sub(r'!{2,}', '!', cleaned)
    cleaned = re.sub(r'\?{2,}', '?', cleaned)
    cleaned = re.sub(r'(?<!\d)\s*([,\.!\?:;])\s*(?!\d)', r'\1 ', cleaned)
    return cleaned.strip()


def clean_text_for_tts(text: str) -> str:
    if not text:
        return ""

    phones = []
    def _save_phone(m):
        phones.append(m.group(0))
        return f" __PHONETOKEN_{len(phones)-1}__ "

    phone_regex = re.compile(r'(?:\+7|8)\s*(?:\(?\d{3,5}\)?)\s*\d{2,3}[\-\s]?\d{2}[\-\s]?\d{2}')
    text = phone_regex.sub(_save_phone, text)

    text = re.sub(r'[:;=]-?[\)\(\]\[DPpdD]+', ' ', text)
    text = re.sub(r'[\)\(]{2,}', ' ', text)

    def _sched_replacer(m):
        prefix = (m.group(1) or "").lower().strip()
        if prefix.startswith("на"):
            return "на портале расписания РУК"
        if "портале" in prefix or "сайте" in prefix:
            return "портале расписания РУК"
        return "портал расписания РУК"

    text = re.sub(
        r'((?:на\s+)?(?:(?:сайт[аеу]?|портал[аеу]?)\s+(?:расписания\s+)?)?)?(?:https?://)?schedule\.ruc\.su(?:/[^\s.,!?;:)\]]*)?',
        _sched_replacer,
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r'(?:https?://)?(?:www\.)?cheb\.ruc\.su(?:/[^\s.,!?;:)\]]*)?',
        'чеб точка рук точка су',
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r'\bcheb@ruc\.su\b',
        'чеб собака рук точка су',
        text,
        flags=re.IGNORECASE,
    )

    def _domain_to_ru(dom: str) -> str:
        d = dom.lower()
        d = re.sub(r'\bruc\b', 'рук', d)
        d = re.sub(r'\.su\b', ' точка су', d)
        d = re.sub(r'\.ru\b', ' точка ру', d)
        d = re.sub(r'\.com\b', ' точка ком', d)
        d = re.sub(r'\.org\b', ' точка орг', d)
        d = re.sub(r'\.net\b', ' точка нет', d)
        d = d.replace('.', ' точка ').replace('-', ' ')
        return transliterate_residual_latin(re.sub(r'\s+', ' ', d).strip())

    def _email_replacer(m):
        user_part = m.group(1).lower().replace('.', ' точка ').replace('_', ' ').replace('-', ' ')
        user_ru = transliterate_residual_latin(re.sub(r'\s+', ' ', user_part).strip())
        return f"{user_ru} собака {_domain_to_ru(m.group(2))}"

    text = re.sub(
        r'\b([a-zA-Z0-9._-]+)@([a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+)\b',
        _email_replacer,
        text,
    )
    text = re.sub(
        r'(?:https?://)?(?:www\.)?([a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*\.(?:ruc\.su|ru|su|com|org|net))\b(?:[/?#][^\s.,!?;:)\]]*)?',
        lambda m: _domain_to_ru(m.group(1)),
        text,
        flags=re.IGNORECASE,
    )

    text = _normalize_chemical_formulas(text, parens_only=True)

    cleaned = strip_stage_directions(text)
    if not cleaned:
        return ""

    def _restore_phone(m):
        idx = int(m.group(1))
        if idx >= len(phones):
            return ""
        raw = phones[idx]
        digits = re.findall(r'\d+', raw)
        full_d = "".join(digits)
        parts = []
        if raw.startswith('+7'):
            parts.append("плюс семь")
            d_tail = full_d[1:]
        elif raw.startswith('8'):
            parts.append("восемь")
            d_tail = full_d[1:]
        else:
            d_tail = full_d

        if len(d_tail) == 10:
            code = d_tail[:4]
            code_words = " ".join([num2words(int(c), lang='ru') for c in code])
            n1 = num2words(int(d_tail[4:6]), lang='ru')
            n2 = num2words(int(d_tail[6:8]), lang='ru')
            n3 = num2words(int(d_tail[8:10]), lang='ru')
            parts.append(f"код {code_words}, {n1}, {n2}, {n3}")
        else:
            parts.append(", ".join([num2words(int(p), lang='ru') for p in re.findall(r'\d{1,3}', d_tail)]))
        return " " + " ".join(parts) + " "

    cleaned = re.sub(r'__PHONETOKEN_(\d+)__', _restore_phone, cleaned)

    def _percent_replacer(m):
        val = int(m.group(1))
        w = num2words(val, lang='ru')
        rem100 = val % 100
        rem10 = val % 10
        if 11 <= rem100 <= 19:
            p_word = "процентов"
        elif rem10 == 1:
            p_word = "процент"
        elif 2 <= rem10 <= 4:
            p_word = "процента"
        else:
            p_word = "процентов"
        return f"{w} {p_word}"

    cleaned = re.sub(r'\b(\d+)\s*%', _percent_replacer, cleaned)

    def _year_range_replacer(m):
        y1, y2, rest = m.group(1), m.group(2), m.group(3)
        w1 = num2words(int(y1), lang='ru', to='ordinal')
        w2 = num2words(int(y2), lang='ru', to='ordinal')
        return f"{w1} — {w2} {rest}"

    cleaned = re.sub(r'\b(20\d\d)\s*[-–—]\s*(20\d\d)\s*(год|годах|году|года|учебн\w*)', _year_range_replacer, cleaned)

    cleaned = re.sub(r'(?<=\d)\s+(?=\d{3}\b)', '', cleaned)

    cleaned = NUMERIC_FULL_DATE_PATTERN.sub(_numeric_full_date_replacer, cleaned)
    cleaned = CLOCK_TIME_RANGE_PATTERN.sub(_time_range_replacer, cleaned)
    cleaned = CLOCK_TIME_GEN_PATTERN.sub(_time_gen_replacer, cleaned)
    cleaned = CLOCK_TIME_PATTERN.sub(_time_replacer, cleaned)

    def _half_replacer(m):
        whole_val = int(m.group(1))
        unit_raw = m.group(2)
        unit = _expand_scale_word(unit_raw, fractional=True)
        unit_low = unit.lower()
        is_fem = unit_low.startswith("тыс")
        if whole_val == 1:
            return f"{'полторы' if is_fem else 'полтора'} {unit}"
        w_str = num2words(whole_val, lang='ru')
        if is_fem:
            if whole_val % 10 == 1 and whole_val % 100 != 11:
                w_str = re.sub(r'\bодин$', 'одна', w_str)
            elif whole_val % 10 == 2 and whole_val % 100 != 12:
                w_str = re.sub(r'\bдва$', 'две', w_str)
        return f"{w_str} с половиной {unit}"

    cleaned = re.sub(r'\b(\d+)[,\.]5\s+(тысяч\w*|миллион\w*|миллиард\w*|млн|тыс|млрд)(?![а-яёА-ЯЁ\w])', _half_replacer, cleaned, flags=re.IGNORECASE)

    def _decimal_replacer(m):
        try:
            whole_val = int(m.group(1))
            whole = num2words(whole_val, lang='ru')
            if whole_val % 10 == 1 and whole_val % 100 != 11:
                whole_str = re.sub(r'\bодин$', 'одна', whole)
                whole_part = f"{whole_str} целая"
            elif whole_val % 10 == 2 and whole_val % 100 != 12:
                whole_str = re.sub(r'\bдва$', 'две', whole)
                whole_part = f"{whole_str} целых"
            else:
                whole_part = f"{whole} целых"

            frac_str = m.group(2)
            frac_val = int(frac_str)
            frac = num2words(frac_val, lang='ru')
            if frac_val % 10 == 1 and frac_val % 100 != 11:
                frac = re.sub(r'\bодин$', 'одна', frac)
            elif frac_val % 10 == 2 and frac_val % 100 != 12:
                frac = re.sub(r'\bдва$', 'две', frac)

            if len(frac_str) == 1:
                unit = "десятая" if frac_val % 10 == 1 and frac_val % 100 != 11 else "десятых"
            elif len(frac_str) == 2:
                unit = "сотая" if frac_val % 10 == 1 and frac_val % 100 != 11 else "сотых"
            else:
                unit = "тысячная" if frac_val % 10 == 1 and frac_val % 100 != 11 else "тысячных"
            return f"{whole_part} {frac} {unit}"
        except Exception:
            return m.group(0)
    cleaned = re.sub(r'\b(\d+)[,\.](\d+)\b', _decimal_replacer, cleaned)

    cleaned = _ROMAN_NUM_PATTERN.sub(_roman_num_replacer, cleaned)

    cleaned = _normalize_symbols_and_currency(cleaned)

    cleaned = _normalize_math_formulas(cleaned)

    for pattern, repl in _SLASH_ACRONYMS:
        cleaned = pattern.sub(repl, cleaned)

    cleaned = re.sub(r'https?://\S+', '', cleaned)
    cleaned = re.sub(r'<[^>]+>', '', cleaned)
    cleaned = re.sub(r'[\*\#\_\[\]\(\)\{\}\<\>\"«»“”„~`]', ' ', cleaned)

    cleaned = re.sub(r'[^\w\s\.,!\?\-–—:;]', ' ', cleaned)

    cleaned = re.sub(r'\s+[—–-]\s+', ' — ', cleaned)

    for pattern, repl in HALLUCINATED_DATES:
        cleaned = pattern.sub(repl, cleaned)
    cleaned = DIGIT_DATE_PATTERN.sub(_digit_date_replacer, cleaned)
    cleaned = TEXT_DATE_PATTERN.sub(_text_date_replacer, cleaned)

    cleaned = YEAR_PATTERN.sub(_year_replacer, cleaned)

    cleaned = FLOOR_COURSE_PATTERN.sub(_floor_course_replacer, cleaned)

    for pattern, repl in CLASS_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)

    for pattern, repl in ANNIVERSARY_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    cleaned = COMPOUND_NUM_ADJ_PATTERN.sub(_compound_num_adj_replacer, cleaned)

    cleaned = GENERIC_ORDINAL_PATTERN.sub(_generic_ordinal_replacer, cleaned)

    for pattern, repl in TECH_AND_LOANWORDS:
        cleaned = pattern.sub(repl, cleaned)

    for pattern, repl in ACRONYM_REPLACEMENTS:
        cleaned = pattern.sub(repl, cleaned)
    cleaned = _expand_russian_acronyms(cleaned)

    cleaned = transliterate_residual_latin(cleaned)

    cleaned = re.sub(r'\bприем([а-я]*)\b', r'приём\1', cleaned, flags=re.IGNORECASE)

    cleaned = re.sub(r'\b(С|с)мотри\s+те\b', r'\1мотрите', cleaned)
    cleaned = re.sub(r'\b(И|и)гр\s+ы\b', r'\1гры', cleaned)

    def _num_word(m):
        try:
            num = int(m.group(0))
            return num2words(num, lang='ru')
        except Exception:
            return m.group(0)

    cleaned = re.sub(r'\b\d+\b', _num_word, cleaned)

    cleaned = re.sub(
        r'\b((?:[а-яё]+(?:\s+[а-яё]+){1,6}))\s*[,;—–-]?\s+\1\b',
        r'\1',
        cleaned,
        flags=re.IGNORECASE,
    )

    cleaned = re.sub(r'([^.!?]*?\?)', lambda m: m.group(1).replace(' — ', ', '), cleaned)
    cleaned = re.sub(r'\.{2,}', '.', cleaned)
    cleaned = re.sub(r'!{2,}', '!', cleaned)
    cleaned = re.sub(r'\?{2,}', '?', cleaned)
    cleaned = re.sub(r'\s*([,\.!\?:;])\s*', r'\1 ', cleaned)
    cleaned = re.sub(r'[\s:;—–\-,]+(?=[\.!\?]|$)', '', cleaned)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()

    return cleaned
