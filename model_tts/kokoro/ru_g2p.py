import json
import re
from pathlib import Path

_PROJECT = Path(__file__).resolve().parent

ACUTE = '́'

NORMALIZE = {
    'u"': 'u',
    'ɭ': 'l',
    'ɵ': 'o',
    'ʑ': 'zʲ',
    'ʐ': 'ʒ',
    'ʧʲ': 'ʧ',
}

_OGO_BLACKLIST = {
    'много', 'немного', 'намного', 'ненамного', 'строго', 'нестрого',
    'настрого', 'дорого', 'недорого', 'полого', 'убого', 'лего', 'диего',
    'ого', 'огого',
}

_RESPELL_SUBSTR = [
    ('солнц', 'сонц'),
    ('чувств', 'чуств'),
    ('здравств', 'здраств'),
    ('счастлив', 'счаслив'),
    ('завистлив', 'завислив'),
    ('участлив', 'учаслив'),
    ('совестлив', 'совеслив'),

    ('кафетери', 'кафэтэри'),
    ('кафе', 'кафэ'),
    ('пюре', 'пюрэ'),
    ('тире', 'тирэ'),
    ('купе', 'купэ'),
    ('шоссе', 'шоссэ'),
    ('каре', 'карэ'),
    ('кашне', 'кашнэ'),
    ('турне', 'турнэ'),
    ('суфле', 'суфлэ'),
    ('декольте', 'декольтэ'),
    ('резюме', 'резюмэ'),
    ('кабаре', 'кабарэ'),
    ('варьете', 'варьетэ'),
    ('шимпанзе', 'шимпанзэ'),
    ('карате', 'каратэ'),
    ('де-факто', 'дэ-факто'),
    ('де-юре', 'дэ-юре'),

    ('менеджмент', 'мэнэджмэнт'),
    ('менеджер', 'мэнэджэр'),
    ('компьютер', 'компьютэр'),
    ('интерфейс', 'интэрфэйс'),
    ('интервью', 'интэрвью'),
    ('бутерброд', 'бутэрброд'),
    ('детектив', 'дэтэктив'),
    ('бизнес', 'бизнэс'),
    ('тренд', 'трэнд'),
    ('бренд', 'брэнд'),
    ('тест', 'тэст'),
    ('темп', 'тэмп'),
    ('термос', 'тэрмос'),
    ('стенд', 'стэнд'),
    ('лазер', 'лазэр'),
    ('паштет', 'паштэт'),
    ('коттедж', 'коттэдж'),
    ('теннис', 'тэннис'),
    ('генетик', 'гэнэтик'),
    ('фонетик', 'фонэтик'),
    ('антенн', 'антэнн'),
    ('индекс', 'индэкс'),
    ('кодекс', 'кодэкс'),
    ('сейф', 'сэйф'),
    ('синтез', 'синтэз'),
    ('стресс', 'стрэсс'),
    ('свитер', 'свитэр'),
    ('тостер', 'тостэр'),
    ('флешк', 'флэшк'),
    ('хэштег', 'хэштэг'),
    ('фитнес', 'фитнэс'),
    ('контент', 'контэнт'),
    ('эксел', 'эксэл'),
    ('модел', 'модэл'),
    ('тоннел', 'тонэл'),
    ('пастел', 'пастэл'),
    ('коктейл', 'коктэйл'),
    ('дедлайн', 'дэдлайн'),
    ('девайс', 'дэвайс'),
    ('дисплей', 'дисплэй'),
    ('мессенджер', 'мэсэнджэр'),
    ('колледж', 'коледж'),

    ('интернет', 'интирнет'),
]

_RESPELL_WORD = {
    'дорого': 'дорога',
    'недорого': 'недорога',
    'настрого': 'настрога',
    'конечно': 'конешно',
    'скучно': 'скушно',
    'скучный': 'скушный',
    'нарочно': 'нарошно',
    'яичница': 'яишница',
    'скворечник': 'скворешник',
    'девичник': 'девишник',
    'двоечник': 'двоешник',
    'троечник': 'троешник',
    'прачечная': 'прашечная',
    'горчичник': 'горчишник',
    'пустячный': 'пустяшный',
    'отель': 'отэль',
    'отеля': 'отэля',
    'отелю': 'отэлю',
    'отеле': 'отэле',
    'отели': 'отэли',
    'отелей': 'отэлей',
    'отельер': 'отэльер',
    'демо': 'дэмо',
}

_PROCLITIC_PREPS = frozenset({'обо', 'подо', 'передо', 'изо', 'ото', 'ко'})
_PROCLITIC_NADO_NEXT = frozenset({'мной', 'мною'})

_WORD_RE = re.compile(r'[а-яё́]+', re.IGNORECASE)
_OGO_RE = re.compile(r'([а-яё́]*?[ое]́?)го(́?)$')

_VOWELS = set('aɑoeiuyʌəɪɐɛɨ')
_REDUCIBLE = set('aɑoʌə')
_STRESS_MARKS = 'ˈˌ'
_SCH_RE = re.compile('ɕ(?!ː)')


def _reduce_token(tok: str) -> str:
    chars = list(tok)
    vowels = [i for i, c in enumerate(chars) if c in _VOWELS]
    if not vowels:
        return tok

    primary = tok.find('ˈ')
    stressed = set()
    for i, c in enumerate(chars):
        if c not in _STRESS_MARKS:
            continue
        if c == 'ˌ' and primary != -1 and i > primary:
            continue
        nxt = next((j for j in vowels if j > i), None)
        if nxt is not None:
            stressed.add(nxt)
    stressed_ordinals = sorted(vowels.index(i) for i in stressed)

    for ordinal, i in enumerate(vowels):
        if i in stressed or chars[i] not in _REDUCIBLE:
            continue
        if i > 0 and chars[i - 1] in 'ʲj':
            chars[i] = 'ɪ'
            continue
        next_stress = next((s for s in stressed_ordinals if s > ordinal), None)
        absolute_initial = i == 0
        chars[i] = 'ɐ' if next_stress == ordinal + 1 or absolute_initial else 'ə'

    if primary != -1:
        chars = [c for k, c in enumerate(chars) if not (c == 'ˌ' and k > primary)]
    return ''.join(chars)


def reduce_vowels(ps: str) -> str:
    return ' '.join(_reduce_token(t) for t in ps.split(' '))


def lengthen_sch(ps: str) -> str:
    return _SCH_RE.sub('ɕː', ps)


def _plus_to_acute(text: str) -> str:
    return re.sub(r'\+([аеёиоуыэюяАЕЁИОУЫЭЮЯ])', '\\1' + ACUTE, text)


def _strip_acute(word: str) -> str:
    return word.replace(ACUTE, '')


def _respell_word(word: str) -> str:
    bare = _strip_acute(word)
    if bare in _RESPELL_WORD:
        target = _RESPELL_WORD[bare]
        idx = word.find(ACUTE)
        if idx > 0:
            vowel_n = sum(1 for c in word[:idx] if c in 'аеёиоуыэюя')
            n = 0
            out = []
            for c in target:
                out.append(c)
                if c in 'аеёиоуыэюя':
                    n += 1
                    if n == vowel_n:
                        out.append(ACUTE)
            return ''.join(out)
        return target
    if bare not in _OGO_BLACKLIST:
        m = _OGO_RE.search(word)
        if m:
            word = word[:m.start()] + m.group(1) + 'во' + m.group(2)
            bare = _strip_acute(word)
    if any(old in bare for old, _ in _RESPELL_SUBSTR):
        idx = word.find(ACUTE)
        vowel_n = sum(1 for c in word[:idx] if c in 'аеёиоуыэюя') if idx > 0 else 0
        for old, new in _RESPELL_SUBSTR:
            bare = bare.replace(old, new)
        if vowel_n:
            n, out = 0, []
            for c in bare:
                out.append(c)
                if c in 'аеёиоуыэюя':
                    n += 1
                    if n == vowel_n:
                        out.append(ACUTE)
            return ''.join(out)
        return bare
    return word


def respell(text: str) -> str:
    return _WORD_RE.sub(lambda m: _respell_word(m.group(0)), text)


class _TokenTypeIdsShim:

    def __init__(self, tokenizer):
        self._tokenizer = tokenizer

    def __call__(self, *args, **kwargs):
        import numpy as np
        enc = self._tokenizer(*args, **kwargs)
        if 'token_type_ids' not in enc:
            enc['token_type_ids'] = np.zeros_like(enc['input_ids'])
        return enc

    def __getattr__(self, name):
        return getattr(self._tokenizer, name)


def _patch_token_type_ids(accent):
    for attr in ('accent_model', 'omograph_model', 'stress_usage_predictor'):
        model = getattr(accent, attr, None)
        session = getattr(model, 'session', None)
        tokenizer = getattr(model, 'tokenizer', None)
        if session is None or tokenizer is None:
            continue
        if 'token_type_ids' in {i.name for i in session.get_inputs()}:
            model.tokenizer = _TokenTypeIdsShim(tokenizer)


def _preserve_yo_case(orig: str, repl: str) -> str:
    if not orig or not repl:
        return repl
    if orig.isupper():
        return repl.upper()
    if orig[0].isupper():
        return repl[0].upper() + repl[1:]
    return repl


class RuG2P:

    def __init__(self, espeak_data: Path | str | None = None,
                 vocab_path: Path | str | None = None,
                 omograph_model_size: str = 'turbo3.1',
                 reduction: bool = True):
        from ruaccent import RUAccent
        from phonemizer.backend.espeak.wrapper import EspeakWrapper
        from misaki import espeak as misaki_espeak

        if espeak_data is not None:
            _data = Path(espeak_data)
        else:
            _candidates = [
                Path(r"C:\espeak-ng-data"),
                _PROJECT.parent.parent / "espeak-ng-data",
                _PROJECT / "espeak-data",
            ]
            _data = next((p for p in _candidates if (p / 'ru_dict').exists()), _PROJECT / 'espeak-data')
        if not (_data / 'ru_dict').exists():
            raise FileNotFoundError(
                f"acute-aware espeak data not found at {_data}. It ships with this "
                "repo as espeak-data/. Without it espeak silently ignores stress "
                "marks and Russian stress will be WORSE than baseline."
            )
        EspeakWrapper.set_data_path(str(_data))
        self._espeak = misaki_espeak.EspeakG2P(language='ru')
        self._accent = RUAccent()
        self._accent.load(omograph_model_size=omograph_model_size,
                          use_dictionary=False, tiny_mode=True)
        _patch_token_type_ids(self._accent)
        for _bad_yo in [k for k in list(self._accent.yo_words.keys()) if k.startswith("афер")]:
            self._accent.yo_words.pop(_bad_yo, None)
        self._accent.yo_homographs = {}
        _yo_words = self._accent.yo_words
        self._accent._process_yo = lambda words, sentence, _yw=_yo_words: [
            _preserve_yo_case(w, _yw.get(w.lower(), w)) for w in words
        ]
        if vocab_path is not None:
            _vocab_file = Path(vocab_path)
        else:
            _vocab_file = _PROJECT / 'config.json'
            if not _vocab_file.exists():
                _vocab_file = _PROJECT / 'kokoro-config.json'
        cfg = json.loads(_vocab_file.read_text(encoding='utf-8'))
        self.vocab = set(cfg['vocab'])
        self.reduction = reduction

    def accentuate(self, text: str) -> str:
        return _plus_to_acute(self._accent.process_all(text))

    def _from_marked(self, marked: str) -> tuple[str, set]:
        _end_w = r'(?![а-яёА-ЯЁ' + ACUTE + r'])'

        marked = re.sub(r'кибербез' + ACUTE + r'?о' + ACUTE + r'?пасн', 'кибербезопа' + ACUTE + 'сн', marked, flags=re.IGNORECASE)
        marked = re.sub(r'киберпрест' + ACUTE + r'?у' + ACUTE + r'?пн', 'киберпресту' + ACUTE + 'пн', marked, flags=re.IGNORECASE)
        marked = re.sub(r'кибератак', 'киберата' + ACUTE + 'к', marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bфото(?=мод)', 'фо' + ACUTE + 'то', marked, flags=re.IGNORECASE)

        marked = re.sub(r'\bаф[её]' + ACUTE + r'?р([а-я]*)\b', 'афе' + ACUTE + r'р\1', marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bшл[её]' + ACUTE + r'?м([а-я]*)\b', 'шле' + ACUTE + r'м\1', marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bоп[её]' + ACUTE + r'?к([а-я]*)\b', 'опе' + ACUTE + r'к\1', marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bбыти[её]' + ACUTE + r'?' + _end_w, 'бытие' + ACUTE, marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bгренад[её]' + ACUTE + r'?р([а-я]*)\b', 'гренаде' + ACUTE + r'р\1', marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bголол[её]' + ACUTE + r'?диц([а-я]*)\b', 'гололе' + ACUTE + r'диц\1', marked, flags=re.IGNORECASE)
        marked = re.sub(r'\b(не)?дал[её]' + ACUTE + r'?к[оo]' + ACUTE + r'?' + _end_w, r'\1далеко' + ACUTE, marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bл[её]' + ACUTE + r'?т' + _end_w, 'ле' + ACUTE + 'т', marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bн[её]' + ACUTE + r'?б([оауе])' + ACUTE + r'?' + _end_w, 'не' + ACUTE + r'б\1', marked, flags=re.IGNORECASE)

        for _pp in _PROCLITIC_PREPS:
            _pp_re = ''.join(ch + ACUTE + r'?' for ch in _pp)
            marked = re.sub(r'\b' + _pp_re + _end_w, _pp, marked, flags=re.IGNORECASE)
        marked = re.sub(
            r'\bна' + ACUTE + r'?до' + ACUTE + r'?(?=\s+мн[оа]' + ACUTE + r'?(?:й|ю)' + _end_w + r')',
            'надо',
            marked,
            flags=re.IGNORECASE,
        )

        _vse_targets = (
            r'вы|они|мы|вме' + ACUTE + r'?сте|ту' + ACUTE + r'?т|зде' + ACUTE + r'?сь|'
            r'гото' + ACUTE + r'?вы|пришли' + ACUTE + r'?|собрали' + ACUTE + r'?сь|'
            r'зна' + ACUTE + r'?ют|понима' + ACUTE + r'?ют|бы' + ACUTE + r'?ли|бу' + ACUTE + r'?дут|'
            r'хотя' + ACUTE + r'?т|мо' + ACUTE + r'?гут|на' + ACUTE + r'?ши|э' + ACUTE + r'?ти|те' + ACUTE + r'?|'
            r'студе' + ACUTE + r'?нты|ребя' + ACUTE + r'?та|го' + ACUTE + r'?сти|преподава' + ACUTE + r'?тели'
        )
        marked = re.sub(r'\bвс[её]' + ACUTE + r'?\s+(?=(?:' + _vse_targets + r')\b)', 'все' + ACUTE + ' ', marked, flags=re.IGNORECASE)

        marked = re.sub(
            r'\bприе' + ACUTE + r'?м([а-я' + ACUTE + r']*)' + _end_w,
            lambda m: 'приём' + m.group(1).replace(ACUTE, ''),
            marked,
            flags=re.IGNORECASE,
        )

        marked = re.sub(r'\bп[оo]' + ACUTE + r'?ня' + ACUTE + r'?л([аa])' + ACUTE + r'?' + _end_w, r'понял\1' + ACUTE, marked, flags=re.IGNORECASE)

        _chem_prep = r'(?:\b|(?<=^))(?:о|об|обо|в|во|на|при|ни\s+о|ни\s+в)' + ACUTE + r'?\s+'
        marked = re.sub(r'(' + _chem_prep + r')(ч[её]' + ACUTE + r'?м\b)', r'\1__PREP_CHOM__', marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bч[её]' + ACUTE + r'?м\b', 'че' + ACUTE + 'м', marked, flags=re.IGNORECASE)
        marked = marked.replace('__PREP_CHOM__', 'чём')

        marked = re.sub(r'\b(ни)?к[оo]' + ACUTE + r'?м([уu])' + ACUTE + r'?' + _end_w, r'\1ком\2' + ACUTE, marked, flags=re.IGNORECASE)

        _zahod_ind = r'(?:вы|ча' + ACUTE + r'?сто|обы' + ACUTE + r'?чно|ре' + ACUTE + r'?дко|всегда' + ACUTE + r'?|иногда' + ACUTE + r'?|когда' + ACUTE + r'?)\s+(?:\S+\s+)?'
        marked = re.sub(r'(' + _zahod_ind + r')(захо' + ACUTE + r'?ди' + ACUTE + r'?те\b)', r'\1__IND_ZAHOD__', marked, flags=re.IGNORECASE)
        marked = re.sub(r'\bзахо' + ACUTE + r'?ди' + ACUTE + r'?те\b', 'заходи' + ACUTE + 'те', marked, flags=re.IGNORECASE)
        marked = marked.replace('__IND_ZAHOD__', 'захо' + ACUTE + 'дите')

        _cost_stoyu_left = (
            r'(?:\b|(?<=^))(?:ско' + ACUTE + r'?лько|до' + ACUTE + r'?ро' + ACUTE + r'?го|недо' + ACUTE + r'?ро' + ACUTE + r'?го|д[её]' + ACUTE + r'?шево|'
            r'гро' + ACUTE + r'?ша' + ACUTE + r'?|копе' + ACUTE + r'?йки|ниче' + ACUTE + r'?го' + ACUTE + r'?)'
            r'(?:\s+(?:я|он|она|мы|вы|они|не|так))*\s+'
        )
        _cost_stoyu_right = (
            r'(?=\s+(?:до' + ACUTE + r'?ро' + ACUTE + r'?го|недо' + ACUTE + r'?ро' + ACUTE + r'?го|д[её]' + ACUTE + r'?шево|'
            r'рубл[ея]' + ACUTE + r'?й|ты' + ACUTE + r'?сяч|миллио' + ACUTE + r'?н[ао]в)\b)'
        )
        marked = re.sub(
            r'(' + _cost_stoyu_left + r')(ст[оo]' + ACUTE + r'?ю' + ACUTE + r'?' + _end_w + r')',
            r'\1__COST_STOYU__',
            marked,
            flags=re.IGNORECASE,
        )
        marked = re.sub(
            r'\bст[оo]' + ACUTE + r'?ю' + ACUTE + r'?' + _end_w + _cost_stoyu_right,
            '__COST_STOYU__',
            marked,
            flags=re.IGNORECASE,
        )
        marked = re.sub(
            r'\bст[оo]' + ACUTE + r'?ю' + ACUTE + r'?' + _end_w,
            'стою' + ACUTE,
            marked,
            flags=re.IGNORECASE,
        )
        marked = marked.replace('__COST_STOYU__', 'сто' + ACUTE + 'ю')

        marked = re.sub(
            r'\b([Пп])а' + ACUTE + r'?ш(а|и|е|е' + ACUTE + r'?й)' + ACUTE + r'?' + _end_w,
            lambda m: m.group(1) + 'а' + ACUTE + 'ш' + m.group(2).replace(ACUTE, ''),
            marked,
        )
        marked = re.sub(r'\bПа' + ACUTE + r'?шу' + ACUTE + r'?' + _end_w, 'Па' + ACUTE + 'шу', marked)
        for _stem, _vow, _cons in (('Ж', 'е', 'н'), ('К', 'о', 'л'), ('К', 'а', 'т'), ('', 'Ю', 'л')):
            marked = re.sub(
                r'\b' + _stem + _vow + ACUTE + r'?' + _cons + r'(я|и|е|ю|е' + ACUTE + r'?й)' + ACUTE + r'?' + _end_w,
                lambda m, _s=_stem, _v=_vow, _c=_cons: _s + _v + ACUTE + _c + m.group(1).replace(ACUTE, ''),
                marked,
            )

        def _fix_indef_to(m: re.Match) -> str:
            stem = m.group(1)
            if ACUTE not in stem and 'ё' not in stem.lower():
                v_pos = [i for i, ch in enumerate(stem) if ch.lower() in 'аеиоуыэюя']
                if len(v_pos) == 1:
                    pos = v_pos[0] + 1
                    stem = stem[:pos] + ACUTE + stem[pos:]
            return stem + 'то'

        marked = re.sub(
            r'\b([а-яёА-ЯЁ' + ACUTE + r']{2,})-то' + ACUTE + r'?' + _end_w,
            _fix_indef_to,
            marked,
            flags=re.IGNORECASE,
        )

        marked = re.sub(r'\bра' + ACUTE + r'?вно' + ACUTE + r'?' + _end_w, 'равно' + ACUTE, marked, flags=re.IGNORECASE)

        _seti_prep = r'\b(?:от|из|к|ко|по|для|без|до|при|у|в|во|о|об)\s+(?:[а-яё' + ACUTE + r']+(?:о|е)' + ACUTE + r'?й\s+)?'
        marked = re.sub(
            r'(' + _seti_prep + r')се' + ACUTE + r'?ти' + ACUTE + r'?' + _end_w,
            r'\1сети' + ACUTE,
            marked,
            flags=re.IGNORECASE,
        )

        marked = re.sub(
            r'\bэ' + ACUTE + r'?ксе' + ACUTE + r'?л([ьяею]|ем)' + ACUTE + r'?' + _end_w,
            'эксе' + ACUTE + r'л\1',
            marked,
            flags=re.IGNORECASE,
        )

        marked = re.sub(ACUTE + r'{2,}', ACUTE, marked)
        marked = respell(marked.lower())
        marked = re.sub(r'\bотел', 'отэл', marked)
        marked = re.sub(r'\bдемо(?=\b|-|верси|ролик|стенд)', 'дэмо', marked)
        ps, _ = self._espeak(marked)
        for old, new in NORMALIZE.items():
            ps = ps.replace(old, new)
        if self.reduction:
            ps = lengthen_sch(reduce_vowels(ps))
        ps = re.sub(r'([lnmrstvz])\1ʲ', r'\1ʲ', ps)
        src_words = re.findall(r'[а-яёa-z0-9]+(?:-[а-яёa-z0-9]+)*', marked.replace(ACUTE, '').lower())
        ipa_matches = list(re.finditer(r'[^\s.,!?;:—–\-()"«»]+', ps))
        if len(src_words) == len(ipa_matches):
            out_chunks = []
            prev_end = 0
            for idx, im in enumerate(ipa_matches):
                tok = im.group(0)
                sw = src_words[idx]
                if sw in _PROCLITIC_PREPS or (sw == 'надо' and idx + 1 < len(src_words) and src_words[idx + 1] in _PROCLITIC_NADO_NEXT):
                    tok = _reduce_token(re.sub(r'[ˈˌ]', '', tok))
                if sw.endswith('ль') and tok.endswith('l'):
                    tok = tok + 'ʲ'
                out_chunks.append(ps[prev_end:im.start()])
                out_chunks.append(tok)
                prev_end = im.end()
            out_chunks.append(ps[prev_end:])
            ps = ''.join(out_chunks)
        else:
            if re.search(r'\bно' + ACUTE + r'?ль\b', marked, flags=re.IGNORECASE):
                ps = re.sub(r'(?<![\w])nˈol(?![\wʲ])', 'nˈolʲ', ps)
            if re.search(r'\bмод[еэ]' + ACUTE + r'?ль\b', marked, flags=re.IGNORECASE):
                ps = re.sub(r'(?<![\w])mɐdˈɛl(?![\wʲ])', 'mɐdˈɛlʲ', ps)
        oov = {c for c in ps if c not in self.vocab and c != ' '}
        return ps, oov

    @staticmethod
    def _brackets(text: str) -> str:
        for ch in '[{':
            text = text.replace(ch, '(')
        for ch in ']}':
            text = text.replace(ch, ')')
        return text

    def phonemize(self, text: str) -> tuple[str, set]:
        return self._from_marked(self.accentuate(self._brackets(text)))

    def phonemize_accented(self, accent_text: str) -> tuple[str, set]:
        return self._from_marked(_plus_to_acute(self._brackets(accent_text)))

    __call__ = phonemize
