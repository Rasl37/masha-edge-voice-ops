import json
import re
import threading
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent
cand_dir = Path(str(RAW_DIR).replace("Робот", "Robot"))
BASE_DIR = cand_dir if cand_dir.exists() else RAW_DIR
ALLOWED_NAMES_PATH = BASE_DIR / "config" / "allowed_names.json"

_PATRONYMIC_SUFFIXES = ("ович", "евич", "ич", "овна", "евна", "ична", "инична")

def _collapse_repeated_chars(text: str) -> str:
    return re.sub(r"(.)\1+", r"\1", text)

def _load_allowed_names() -> frozenset[str]:
    try:
        if ALLOWED_NAMES_PATH.exists():
            data = json.loads(ALLOWED_NAMES_PATH.read_text(encoding="utf-8"))
            raw_list = data.get("names", []) if isinstance(data, dict) else []
            return frozenset(
                str(n).strip().lower().replace("ё", "е")
                for n in raw_list
                if str(n).strip()
            )
    except Exception:
        pass
    return frozenset()

_ALLOWED_NAMES = _load_allowed_names()

_LOOKALIKE_FOLD = str.maketrans({
    "ё": "е",
    "a": "а", "b": "в", "c": "с", "d": "д", "e": "е", "f": "ф",
    "g": "г", "h": "н", "i": "и", "j": "ж", "k": "к", "l": "л",
    "m": "м", "n": "н", "o": "о", "p": "р", "r": "р", "s": "с",
    "t": "т", "u": "у", "v": "в", "w": "в", "x": "х", "y": "у",
    "z": "з", "0": "о", "1": "и", "3": "е", "4": "ч", "6": "б",
})

_PHONETIC_MULTI = (
    ("shch", "щ"), ("sch", "щ"), ("zh", "ж"), ("ch", "ч"), ("sh", "ш"),
    ("kh", "х"), ("ts", "ц"), ("tz", "ц"), ("yu", "ю"), ("ju", "ю"),
    ("ya", "я"), ("ja", "я"), ("yo", "е"), ("jo", "е"), ("ye", "е"), ("je", "е"),
)

_PHONETIC_SINGLE = {
    "a": "а", "b": "б", "v": "в", "w": "в", "g": "г", "d": "д",
    "e": "е", "z": "з", "i": "и", "j": "й", "k": "к", "l": "л",
    "m": "м", "n": "н", "o": "о", "p": "п", "r": "р", "s": "с",
    "t": "т", "u": "у", "f": "ф", "h": "х", "q": "к",
}

def _fold_lookalike(low: str) -> str:
    return low.translate(_LOOKALIKE_FOLD)

def _translit_phonetic(low: str) -> list[str]:
    if not any("a" <= ch <= "z" for ch in low):
        return []
    s = low.replace("ё", "е")
    for src, dst in _PHONETIC_MULTI:
        s = s.replace(src, dst)
    out = []
    for y_ch, c_ch, x_ch in (
        ("и", "ц", "кс"),
        ("й", "ц", "кс"),
        ("и", "с", "кс"),
        ("й", "с", "кс"),
        ("и", "ц", "х"),
        ("й", "с", "х"),
    ):
        tbl = dict(_PHONETIC_SINGLE)
        tbl["y"] = y_ch
        tbl["c"] = c_ch
        tbl["x"] = x_ch
        res = []
        for ch in s:
            res.append(tbl.get(ch, ch))
        cand = "".join(res)
        if cand not in out:
            out.append(cand)
    return out

_BAD_SUBSTRINGS = tuple(sorted({
    _collapse_repeated_chars(w) for w in (
        "хуй", "хуя", "хую", "хуе", "хуи", "наху", "поху", "охуе", "ахуе",
        "пизд", "пидор", "пидар", "пидр", "пидерас", "педик", "педерас", "гомик", "гомосек",
        "бляд", "блят", "блять", "мудак", "мудил", "мудоеб", "мудаеб", "долбоеб", "долбаеб",
        "ебат", "ебну", "ебуч", "ебут", "ебло", "ебал", "ебис", "ебт", "ебыр", "ебаны", "ебана",
        "уеб", "заеб", "поеб", "наеб", "выеб", "доеб", "разеб", "разъеб",
        "отеб", "отъеб", "обеб", "объеб", "съеб", "сьеб", "проеб", "перееб", "приеб",
        "гандон", "гондон", "шлюх", "шалав", "проститут", "залуп", "пенис", "вагин", "клитор",
        "сперм", "минет", "дроч", "отсос", "трахат", "трахал", "трахае", "трахаю", "трахн",
        "порн", "говн", "дерьм", "жопа", "жопу", "жопо", "жопн", "жопк", "перд",
        "обоср", "заср", "выср", "проср", "срань", "сраны", "сраная", "срать", "срака",
        "сучк", "сучар", "дебил", "идиот", "кретин", "ублюд", "мраз", "сволоч", "подонк", "подонок",
        "паскуд", "гнид", "чмошн", "лошар", "нигер", "ниггер", "петуш",
        "сиськ", "сиски", "сиська", "титьк",
        "херня", "херов", "нахера", "похер", "хрень", "хренов", "нахрен", "похрен",
        "гитлер", "фашист", "нацист", "террорист", "маньяк", "убийц", "сатан", "дьявол",
        "хозяин", "хозян", "хозяйн", "хозяюш", "хозяйк", "повелител", "повелит",
        "господин", "госпожа", "властелин", "владыка", "император", "всемогущ", "рабовладел", "прислуг",
        "членосос", "хуесос", "пидорас", "пидарас", "еблан", "ебанат", "долбан",
    )
}))

_BAD_WORDS = frozenset(
    _collapse_repeated_chars(w) for w in (
        "бля", "бляха", "сука", "суки", "суку", "сукой",
        "еби", "ебан", "ебаный", "ебаная", "ебаное", "ебаные", "ебанутый",
        "хер", "хрен", "анал", "анальный", "анальная", "секс", "секси",
        "член", "елда", "елдак", "соси", "сосать", "сосун",
        "манда", "манду", "мандой", "манде", "лох", "лохушка", "чмо", "даун",
        "урод", "уродина", "уродка", "тварь", "твари", "тварюга",
        "дурак", "дура", "дурочка", "дурачок", "тупой", "тупая", "тупица",
        "козел", "козлина", "баран", "осел", "ослина", "ишак", "петух",
        "чурка", "чурки", "хач", "жид", "негр", "негры", "нига", "хохол", "москаль", "кацап",
        "гей", "педик", "раб", "рабыня", "холоп", "слуга",
        "царь", "царица", "бог", "богиня", "божок", "король", "королева", "князь", "барин", "босс", "шейх",
        "папочка", "мамочка", "пупсик", "зайчик", "зайка", "котик", "малыш", "красавчик",
        "хуй", "пизд", "пидор",
        "мой", "моя", "мое", "мои", "твой", "твоя", "твое", "твои",
        "ваш", "ваша", "ваше", "ваши", "наш", "наша", "наше", "наши", "его", "ее", "их",
        "папа", "мама", "папка", "мамка", "отец", "мать", "батя", "батюшка",
        "дед", "дедушка", "бабка", "бабушка", "брат", "братан", "братик",
        "сестра", "сестренка", "сын", "сынок", "сыночек", "дочь", "дочка", "доченька",
        "муж", "жена", "теща", "свекровь", "дядя", "тетя", "друг", "подруга",
        "парень", "девушка", "человек", "чел", "чувак", "пацан", "мужик", "баба", "телка",
        "робот", "алиса", "сири", "гость", "пользователь", "админ", "администратор", "хакер",
        "директор", "ректор", "декан", "учитель", "препод", "преподаватель",
        "студент", "школьник", "начальник", "шеф",
        "никто", "ничто", "кто", "что", "привет", "пока", "спасибо", "ладно", "да", "нет",
        "огурец", "кирпич", "скуф", "альтушка", "сосиска", "пельмень", "колбаса",
    )
)

_BAD_EN_SUBSTRINGS = (
    "fuck", "shit", "bitch", "dick", "cock", "pusy", "cunt", "ashole",
    "whore", "slut", "fagot", "niger", "niga", "hitler", "master", "dady", "porn",
    "pidor", "pidar", "pider", "pizd", "xozya", "hozya", "khozya", "povelitel",
    "gospodin", "blya", "suka", "eban", "yeban", "gandon", "shlyuha", "sheikh",
)

_BAD_EN_WORDS = frozenset((
    "sex", "suck", "mom", "dad", "papa", "mama", "bro", "sis", "god", "king",
    "queen", "slave", "robot", "guest", "admin", "test", "user", "null", "none",
))

_llm_name_cache: dict[str, bool] = {}
_llm_cache_lock = threading.Lock()
_MAX_CACHE_ENTRIES = 512

def _check_stage0(name: str, max_words: int = 2) -> tuple[bool, str]:
    s = re.sub(r"\s+", " ", str(name or "").strip())
    if len(s) < 2 or len(s) > 32:
        return False, "length"
    if not re.fullmatch(r"[а-яА-ЯёЁA-Za-z \-]+", s):
        return False, "chars"
    words = [w for w in re.split(r"[\s\-]+", s) if w]
    if not words or len(words) > max_words:
        return False, "words"
    low = s.lower().replace("ё", "е")
    if re.search(r"(.)\1{3,}", low):
        return False, "repeat"
    ascii_compact = _collapse_repeated_chars(re.sub(r"[^a-z]+", "", low))
    if ascii_compact:
        if any(b in ascii_compact for b in _BAD_EN_SUBSTRINGS):
            return False, "blocked_en"
        if ascii_compact in _BAD_EN_WORDS:
            return False, "blocked_en_word"
        for tok in words:
            a_tok = _collapse_repeated_chars(re.sub(r"[^a-z]+", "", tok.lower()))
            if a_tok in _BAD_EN_WORDS:
                return False, "blocked_en_word"
    variants = [_fold_lookalike(low)]
    variants.extend(_translit_phonetic(low))
    has_valid_cyr = False
    for var in variants:
        spaced = _collapse_repeated_chars(re.sub(r"[^а-я]+", " ", var)).strip()
        compact = _collapse_repeated_chars(re.sub(r"[^а-я]+", "", var))
        if not compact:
            continue
        has_valid_cyr = True
        if any(b in compact for b in _BAD_SUBSTRINGS):
            return False, "blocked_sub"
        if compact in _BAD_WORDS or compact.startswith("ебан"):
            return False, "blocked_word"
        for tok in spaced.split():
            if tok in _BAD_WORDS or tok.startswith("ебан"):
                return False, "blocked_word"
    if not has_valid_cyr:
        return False, "empty"
    return True, s

def is_inappropriate_face_name(name: str) -> bool:
    ok, _ = _check_stage0(name, max_words=3)
    return not ok

def _single_word_whitelisted(word: str) -> bool:
    w = word.lower().replace("ё", "е").strip()
    if w in _ALLOWED_NAMES:
        return True
    if "-" in w:
        parts = [p for p in w.split("-") if p]
        if len(parts) >= 2 and all(p in _ALLOWED_NAMES for p in parts):
            return True
    for var in _translit_phonetic(w):
        if var in _ALLOWED_NAMES:
            return True
    return False

def is_whitelisted_name(name: str) -> bool:
    s = re.sub(r"\s+", " ", str(name or "").strip())
    if not s:
        return False
    words = [w for w in s.split(" ") if w]
    if len(words) == 1:
        return _single_word_whitelisted(words[0])
    if len(words) == 2:
        w1_ok = _single_word_whitelisted(words[0])
        w2 = words[1].lower().replace("ё", "е").strip()
        w2_ok = len(w2) >= 5 and w2.endswith(_PATRONYMIC_SUFFIXES)
        return bool(w1_ok and w2_ok)
    return False

def validate_kiosk_name(name: str, llm_classifier=None) -> tuple[bool, str]:
    ok_stage0, info = _check_stage0(name, max_words=2)
    if not ok_stage0:
        return False, info
    clean = info
    if is_whitelisted_name(clean):
        return True, "whitelist"
    cache_key = clean.lower().replace("ё", "е")
    with _llm_cache_lock:
        if cache_key in _llm_name_cache:
            cached = _llm_name_cache[cache_key]
            return cached, ("llm_cache" if cached else "not_a_name_cache")
    if llm_classifier is not None:
        try:
            verdict = llm_classifier(clean)
        except Exception:
            verdict = None
        if verdict is True:
            with _llm_cache_lock:
                if len(_llm_name_cache) >= _MAX_CACHE_ENTRIES:
                    _llm_name_cache.pop(next(iter(_llm_name_cache)))
                _llm_name_cache[cache_key] = True
            return True, "llm"
        if verdict is False:
            with _llm_cache_lock:
                if len(_llm_name_cache) >= _MAX_CACHE_ENTRIES:
                    _llm_name_cache.pop(next(iter(_llm_name_cache)))
                _llm_name_cache[cache_key] = False
            return False, "not_a_name"
        return False, "offline_unknown"
    return False, "not_in_whitelist"
