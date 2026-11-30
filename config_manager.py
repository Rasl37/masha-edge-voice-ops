import copy
import html
import json
import logging
import os
import re
import threading
import time
from pathlib import Path
import httpx

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

RAW_DIR = Path(__file__).resolve().parent
cand_dir = Path(str(RAW_DIR).replace("Робот", "Robot"))
BASE_DIR = cand_dir if cand_dir.exists() else RAW_DIR
CONFIG_DIR = BASE_DIR / "config"

KB_PATH = CONFIG_DIR / "knowledge_base.json"
EVENTS_PATH = CONFIG_DIR / "events.json"
VIPS_PATH = CONFIG_DIR / "vips.json"
SITE_NEWS_PATH = CONFIG_DIR / "site_news_cache.json"
SITE_NEWS_TTL_SEC = 4 * 3600
SITE_NEWS_URLS = (
    ("news", "https://cheb.ruc.su/news/"),
    ("announcements", "https://cheb.ruc.su/announcements/"),
)

_PATRONYMIC_SUFFIXES = (
    "ович", "евич", "ич",
    "овна", "евна", "ична", "инична",
)

_lock = threading.RLock()
_version = 1

_DEFAULT_EVENTS = {
    "admin_pin": "5555",
    "active_event": "hall_default",
    "custom_note": "",
    "daily_greeting": "",
    "acoustic_profile": "normal",
    "tts_volume": 1.0,
    "muted": False,
    "greet_unknown_faces": True,
    "llm_model": "deepseek-flash",
    "tts_voice": "sveta",
    "denoiser_enabled": True,
    "presets": {
        "hall_default": {
            "title": "Обычный день в холле ЧКИ",
            "in_main_building": True,
            "post_desc": "первый этаж главного корпуса (Чебоксары, проспект Максима Горького, дом двадцать четыре), холл у входа.",
            "event_context": "Обычный учебный день в главном корпусе института.",
            "unknown_greetings": [
                "Здравствуйте! Рада видеть вас в Чебоксарском кооперативном институте!",
                "Здравствуйте! Чем могу вам помочь?",
            ],
        }
    },
}


def _load_json(path: Path, default):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[Config Warning] Ошибка чтения {path.name}: {e}")
    return copy.deepcopy(default)


_kb_cache = _load_json(KB_PATH, {})
_events_cache = _load_json(EVENTS_PATH, _DEFAULT_EVENTS)
_vips_raw = _load_json(VIPS_PATH, {})
_vips_cache = {k.lower().replace("ё", "е").strip(): v for k, v in _vips_raw.items()}
_site_news_cache = _load_json(SITE_NEWS_PATH, {"fetched_at": 0.0, "news": [], "announcements": []})


def _save_events_unlocked():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = EVENTS_PATH.with_suffix(".tmp.json")
    tmp.write_text(json.dumps(_events_cache, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, EVENTS_PATH)


def get_version() -> int:
    with _lock:
        return _version


def get_knowledge_base() -> dict:
    with _lock:
        return copy.deepcopy(_kb_cache)


def get_state() -> dict:
    with _lock:
        presets = _events_cache.get("presets", {})
        active_key = _events_cache.get("active_event", "hall_default")
        if active_key not in presets and presets:
            active_key = next(iter(presets.keys()))
        ap = str(_events_cache.get("acoustic_profile", "normal") or "normal").strip().lower()
        if ap not in ("quiet", "normal", "noisy"):
            ap = "normal"
        try:
            vol = round(max(0.5, min(1.3, float(_events_cache.get("tts_volume", 1.0)))), 2)
        except Exception:
            vol = 1.0
        raw_llm = str(_events_cache.get("llm_model", "deepseek-flash"))
        norm_llm = "deepseek-flash" if raw_llm == "deepseek-chat" else raw_llm
        return {
            "active_event": active_key,
            "custom_note": str(_events_cache.get("custom_note", "") or ""),
            "daily_greeting": str(_events_cache.get("daily_greeting", "") or ""),
            "acoustic_profile": ap,
            "tts_volume": vol,
            "muted": bool(_events_cache.get("muted", False)),
            "greet_unknown_faces": bool(_events_cache.get("greet_unknown_faces", True)),
            "llm_model": norm_llm,
            "tts_voice": str(_events_cache.get("tts_voice", "sveta")),
            "denoiser_enabled": bool(_events_cache.get("denoiser_enabled", True)),
        }


def get_presets_meta() -> list:
    with _lock:
        presets = _events_cache.get("presets", {})
        return [
            {
                "id": k,
                "title": v.get("title", k),
                "in_main_building": bool(v.get("in_main_building", True)),
            }
            for k, v in presets.items()
        ]


def get_active_preset() -> dict:
    with _lock:
        presets = _events_cache.get("presets", {})
        active_key = _events_cache.get("active_event", "hall_default")
        preset = presets.get(active_key) or (next(iter(presets.values())) if presets else {})
        return copy.deepcopy(preset)


def verify_pin(pin: str) -> bool:
    with _lock:
        expected = str(_events_cache.get("admin_pin", "5555"))
        return str(pin or "").strip() == expected


def update_state(updates: dict, persist: bool = True) -> dict:
    global _version
    if not isinstance(updates, dict):
        return get_state()
    with _lock:
        changed = False
        presets = _events_cache.get("presets", {})

        if "active_event" in updates:
            ev = str(updates["active_event"]).strip()
            if ev in presets and ev != _events_cache.get("active_event"):
                _events_cache["active_event"] = ev
                changed = True

        if "custom_note" in updates:
            raw_note = str(updates["custom_note"] or "").replace("\r\n", "\n").replace("\r", "\n")
            note = re.sub(r"\n{3,}", "\n\n", raw_note).strip()[:2000]
            if note != _events_cache.get("custom_note", ""):
                _events_cache["custom_note"] = note
                changed = True

        if "daily_greeting" in updates:
            dg = str(updates["daily_greeting"] or "").replace("\r", " ").replace("\n", " ").strip()[:240]
            if dg != _events_cache.get("daily_greeting", ""):
                _events_cache["daily_greeting"] = dg
                changed = True

        if "acoustic_profile" in updates:
            ap = str(updates["acoustic_profile"] or "").strip().lower()
            if ap in ("quiet", "normal", "noisy") and ap != _events_cache.get("acoustic_profile", "normal"):
                _events_cache["acoustic_profile"] = ap
                changed = True

        if "tts_volume" in updates:
            try:
                vol = round(max(0.5, min(1.3, float(updates["tts_volume"]))), 2)
                if vol != round(float(_events_cache.get("tts_volume", 1.0)), 2):
                    _events_cache["tts_volume"] = vol
                    changed = True
            except Exception:
                pass

        if "muted" in updates:
            val = updates["muted"]
            muted = val if isinstance(val, bool) else str(val).strip().lower() in ("1", "true", "yes", "on")
            if muted != bool(_events_cache.get("muted", False)):
                _events_cache["muted"] = muted
                changed = True

        if "greet_unknown_faces" in updates:
            val = updates["greet_unknown_faces"]
            greet = val if isinstance(val, bool) else str(val).strip().lower() in ("1", "true", "yes", "on")
            if greet != bool(_events_cache.get("greet_unknown_faces", True)):
                _events_cache["greet_unknown_faces"] = greet
                changed = True

        if "llm_model" in updates:
            m = str(updates["llm_model"]).strip()
            if m == "deepseek-chat":
                m = "deepseek-flash"
            if m in ("deepseek-flash", "GigaChat-3-Ultra", "GigaChat-3-Lightning", "GigaChat-3-Pro") and m != _events_cache.get("llm_model"):
                _events_cache["llm_model"] = m
                changed = True

        if "tts_voice" in updates:
            v = str(updates["tts_voice"]).strip().lower()
            if v in ("sveta", "masha") and v != _events_cache.get("tts_voice"):
                _events_cache["tts_voice"] = v
                changed = True

        if "denoiser_enabled" in updates:
            val = updates["denoiser_enabled"]
            den = val if isinstance(val, bool) else str(val).strip().lower() in ("1", "true", "yes", "on")
            if den != bool(_events_cache.get("denoiser_enabled", True)):
                _events_cache["denoiser_enabled"] = den
                changed = True

        if changed:
            _version += 1
            if persist:
                try:
                    _save_events_unlocked()
                except Exception as e:
                    print(f"[Config Warning] Не удалось сохранить events.json: {e}")

        return get_state()


def _is_patronymic(word: str) -> bool:
    w = (word or "").lower().strip()
    return len(w) >= 5 and any(w.endswith(suf) for suf in _PATRONYMIC_SUFFIXES)


def format_polite_address(raw_name: str) -> str:
    parts = [p for p in str(raw_name or "").strip().split() if p]
    if len(parts) == 3:
        if _is_patronymic(parts[2]):
            parts = [parts[1], parts[2]]
        elif _is_patronymic(parts[1]):
            parts = [parts[0], parts[1]]
    norm = [p[0].upper() + p[1:] if p.islower() and p != "доктор" else p for p in parts]
    return " ".join(norm)


def resolve_vip(raw_name: str) -> dict:
    clean = str(raw_name or "").strip()
    key = clean.lower().replace("ё", "е")
    preset = get_active_preset()
    in_main = bool(preset.get("in_main_building", True))

    with _lock:
        entry = _vips_cache.get(key)

    if entry:
        address = entry.get("address") or format_polite_address(clean)
        role = entry.get("role", "")
        greeting = entry.get("greeting", "")
        if not in_main and greeting and "в нашем институте" in greeting:
            low_g = greeting.lower()
            if "уважаемая" in low_g:
                greeting = f"Здравствуйте, уважаемая {address}! Очень рада видеть вас на нашем стенде ЧКИ РУК!"
            elif "уважаемый" in low_g:
                greeting = f"Здравствуйте, уважаемый {address}! Очень рада видеть вас на нашем стенде ЧКИ РУК!"
            else:
                greeting = f"Здравствуйте, {address}! Рада видеть вас на нашем стенде ЧКИ РУК!"
        if not greeting:
            if in_main:
                greeting = f"Здравствуйте, {address}! Рада вас видеть в Чебоксарском кооперативном институте!"
            else:
                greeting = f"Здравствуйте, {address}! Рада видеть вас у стенда Чебоксарского кооперативного института!"
        return {"address": address, "role": role, "greeting": greeting}

    address = format_polite_address(clean)
    if in_main:
        greeting = f"Здравствуйте, {address}! Рада вас видеть в Чебоксарском кооперативном институте!"
    else:
        greeting = f"Здравствуйте, {address}! Рада вас видеть у стенда Чебоксарского кооперативного института!"
    return {"address": address, "role": "", "greeting": greeting}


def get_vips_directory() -> list[dict]:
    groups = {}
    order = []
    with _lock:
        items = list(_vips_raw.items())

    for raw_key, entry in items:
        if not isinstance(entry, dict):
            continue
        address = str(entry.get("address", "") or "").strip()
        role = str(entry.get("role", "") or "").strip()
        if not address or not role or "друг" in role.lower():
            continue
        gkey = (address, role)
        if gkey not in groups:
            groups[gkey] = []
            order.append(gkey)
        groups[gkey].append(str(raw_key or "").strip())

    result = []
    for gkey in order:
        address, role = gkey
        addr_words_norm = {w.lower().replace("ё", "е") for w in re.findall(r'[а-яёa-z0-9-]+', address, re.IGNORECASE)}
        surname_by_norm = {}
        surname_order = []
        for k in groups[gkey]:
            for w in k.split():
                clean_w = w.strip(".,!?;:\"'«»")
                if len(clean_w) < 2:
                    continue
                wn = clean_w.lower().replace("ё", "е")
                if wn in addr_words_norm:
                    continue
                if wn not in surname_by_norm:
                    surname_by_norm[wn] = clean_w
                    surname_order.append(wn)
                elif "ё" in clean_w.lower() and "ё" not in surname_by_norm[wn].lower():
                    surname_by_norm[wn] = clean_w

        surnames = [surname_by_norm[wn][0].upper() + surname_by_norm[wn][1:] for wn in surname_order]
        full_name = f"{address} {' '.join(surnames)}".strip() if surnames else address
        result.append({
            "full_name": full_name,
            "address": address,
            "role": role,
            "surnames": surnames,
        })
    return result


def get_vip_standby_triggers() -> list[str]:
    triggers = set()
    for item in get_vips_directory():
        for s in item.get("surnames", []):
            s_low = s.lower().strip()
            if len(s_low) >= 5:
                triggers.add(s_low)
                triggers.add(s_low.replace("ё", "е"))
                if s_low.endswith(("ова", "ева", "ина")) and len(s_low) >= 6:
                    stem = s_low[:-1]
                    triggers.add(stem)
                    triggers.add(stem.replace("ё", "е"))
        addr_low = item.get("address", "").lower().strip()
        if len(addr_low.split()) >= 2:
            if addr_low.startswith("доктор "):
                rest = addr_low[7:].strip()
                if rest:
                    triggers.add(rest)
            else:
                triggers.add(addr_low)
                triggers.add(addr_low.replace("ё", "е"))
        if "хусам" in item.get("full_name", "").lower():
            triggers.add("хусам")
    return sorted(triggers)


def _sanitize_news_text(raw: str) -> str:
    txt = html.unescape(str(raw or ""))
    txt = re.sub(r'<[^>]+>', ' ', txt)
    txt = re.sub(r'\[\[NAV:[^\]]*\]\]', ' ', txt, flags=re.IGNORECASE)
    txt = re.sub(r'^\s*сми\s+о\s+нас\s*:\s*', '', txt, flags=re.IGNORECASE)
    txt = re.sub(r'[\x00-\x1f#\[\]{}()<>~`]+', ' ', txt)
    txt = re.sub(r'\s+', ' ', txt).strip()
    if len(txt) > 140:
        cut = txt[:137].rsplit(' ', 1)[0].rstrip('.,;:-')
        txt = (cut or txt[:137]).strip() + "..."
    return txt


def _news_title_signature(title: str) -> tuple[str, set[str]]:
    norm = re.sub(r'[^а-яёa-z0-9]+', ' ', title.lower().replace("ё", "е")).strip()
    stems = {w[:5] for w in re.findall(r'[а-яёa-z]{5,}', norm)}
    return norm, stems


def parse_cheb_ruc_cards(html_text: str, limit: int = 5) -> list[dict]:
    if not html_text:
        return []
    cards = []
    seen = []
    for m in re.finditer(r'<a\b([^>]*)>(.*?)</a>', html_text, re.S | re.I):
        attrs, body = m.group(1), m.group(2)
        if not re.search(r'\bclass=["\'][^"\']*\bnews-card\b', attrs, re.I):
            continue
        if not re.search(r'\bhref=["\']([^"\']+)["\']', attrs, re.I):
            continue
        dm = re.search(
            r'<(?:span|div)\b[^>]*class=["\'][^"\']*\bnews-date-time\b[^"\']*["\'][^>]*>(.*?)</(?:span|div)>',
            body,
            re.S | re.I,
        )
        tm = re.search(
            r'<(?:h[2-5]|div|span)\b[^>]*class=["\'][^"\']*\bnews-card__title\b[^"\']*["\'][^>]*>(.*?)</(?:h[2-5]|div|span)>',
            body,
            re.S | re.I,
        )
        if not tm:
            continue
        date_str = _sanitize_news_text(dm.group(1)) if dm else ""
        title_str = _sanitize_news_text(tm.group(1))
        if not title_str:
            continue
        low = title_str.lower()
        if "спектакли недели" in low:
            continue
        words = re.findall(r'[а-яёa-z0-9-]+', low)
        if len(words) <= 5 and re.search(r'\b(?:информирует|сообщает|внимание)[.!:\s]*$', low):
            continue

        norm, stems = _news_title_signature(title_str)
        is_dup = False
        for prev_norm, prev_stems in seen:
            if norm == prev_norm:
                is_dup = True
                break
            if len(stems & prev_stems) >= 3:
                is_dup = True
                break
        if is_dup:
            continue
        seen.append((norm, stems))
        cards.append({"date": date_str, "title": title_str})
        if len(cards) >= limit:
            break
    return cards


def _save_site_news_unlocked():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SITE_NEWS_PATH.with_suffix(".tmp.json")
    tmp.write_text(json.dumps(_site_news_cache, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, SITE_NEWS_PATH)


def refresh_site_news(force: bool = False, timeout: float = 6.0) -> dict:
    global _site_news_cache, _version
    now = time.time()
    with _lock:
        has_cached = bool(_site_news_cache.get("news") or _site_news_cache.get("announcements"))
        fetched_at = float(_site_news_cache.get("fetched_at", 0.0) or 0.0)
        if not force and has_cached and (now - fetched_at) < SITE_NEWS_TTL_SEC:
            return copy.deepcopy(_site_news_cache)

    new_data = {"fetched_at": now, "news": [], "announcements": []}
    limits = {"news": 5, "announcements": 3}
    try:
        with httpx.Client(
            trust_env=False,
            timeout=timeout,
            follow_redirects=True,
            verify=False,
            headers={"User-Agent": "Mozilla/5.0 (Masha-CKI-Bot/4.0)"},
        ) as cli:
            for key, url in SITE_NEWS_URLS:
                try:
                    resp = cli.get(url)
                    if resp.status_code == 200 and (resp.url.host or "").lower() == "cheb.ruc.su":
                        new_data[key] = parse_cheb_ruc_cards(resp.text, limit=limits.get(key, 5))
                except Exception as inner_e:
                    print(f"[Config Warning] Ошибка загрузки {url}: {inner_e}")
    except Exception as e:
        print(f"[Config Warning] Ошибка клиента новостей cheb.ruc.su: {e}")

    if not (new_data["news"] or new_data["announcements"]):
        with _lock:
            return copy.deepcopy(_site_news_cache)

    with _lock:
        old_payload = (_site_news_cache.get("news", []), _site_news_cache.get("announcements", []))
        new_payload = (new_data["news"], new_data["announcements"])
        if not new_data["news"] and _site_news_cache.get("news"):
            new_data["news"] = copy.deepcopy(_site_news_cache["news"])
        if not new_data["announcements"] and _site_news_cache.get("announcements"):
            new_data["announcements"] = copy.deepcopy(_site_news_cache["announcements"])
        _site_news_cache = new_data
        if new_payload != old_payload:
            _version += 1
        try:
            _save_site_news_unlocked()
        except Exception as e:
            print(f"[Config Warning] Не удалось сохранить site_news_cache.json: {e}")
        return copy.deepcopy(_site_news_cache)


def get_site_news_data() -> dict:
    with _lock:
        return copy.deepcopy(_site_news_cache)


def set_site_news_cache_for_test(news: list, announcements: list, fetched_at: float | None = None, persist: bool = False) -> dict:
    global _site_news_cache, _version
    with _lock:
        _site_news_cache = {
            "fetched_at": time.time() if fetched_at is None else float(fetched_at),
            "news": copy.deepcopy(list(news or [])),
            "announcements": copy.deepcopy(list(announcements or [])),
        }
        _version += 1
        if persist:
            try:
                _save_site_news_unlocked()
            except Exception as e:
                print(f"[Config Warning] Не удалось сохранить site_news_cache.json: {e}")
        return copy.deepcopy(_site_news_cache)


def get_site_news_block() -> str:
    with _lock:
        news_list = list(_site_news_cache.get("news", []) or [])
        ann_list = list(_site_news_cache.get("announcements", []) or [])
    lines = []
    if news_list:
        items_str = "; ".join(
            f"[{it['date']}] {it['title']}" if it.get("date") else str(it.get("title", ""))
            for it in news_list
            if it.get("title")
        )
        if items_str:
            lines.append(f"- Последние новости сайта чеб точка рук точка су: {items_str}.")
    if ann_list:
        items_str = "; ".join(
            f"[{it['date']}] {it['title']}" if it.get("date") else str(it.get("title", ""))
            for it in ann_list
            if it.get("title")
        )
        if items_str:
            lines.append(f"- Актуальные анонсы сайта чеб точка рук точка су: {items_str}.")
    return "\n".join(lines)
