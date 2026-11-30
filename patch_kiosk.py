import os
import sys
import re
import subprocess
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

def run_cmd(cmd_list):
    try:
        subprocess.run(cmd_list, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def backup_file(file_path: Path):
    bak_path = file_path.with_suffix(file_path.suffix + ".bak")
    if file_path.exists() and not bak_path.exists():
        try:
            import shutil
            shutil.copy2(str(file_path), str(bak_path))
            print(f"  [*] Создан бэкап оригинала: {bak_path}")
        except Exception as e:
            print(f"  [!] Предупреждение при создании бэкапа {bak_path}: {e}")

def code_brace_depth(code: str) -> int:
    in_str = False
    in_line_comment = False
    in_block_comment = False
    d = 0
    for idx, ch in enumerate(code):
        if not in_str and not in_block_comment and code[idx:idx+2] == '//':
            in_line_comment = True
        elif in_line_comment and ch == '\n':
            in_line_comment = False
        elif not in_str and not in_line_comment and code[idx:idx+2] == '/*':
            in_block_comment = True
        elif in_block_comment and code[idx-2:idx] == '*/':
            in_block_comment = False
        elif not in_line_comment and not in_block_comment and ch == '"':
            in_str = not in_str
        elif not in_str and not in_line_comment and not in_block_comment:
            if ch == '{':
                d += 1
            elif ch == '}':
                d -= 1
    return d

def patch_dynrobot_js_content(text: str) -> str:
    corrupt_pattern = r'\)\s*;\s*catch\s*\(\s*e\s*\)\s*\{\s*\}[\s\S]*?setInterval\s*\(\s*pollNav\s*,\s*500\s*\)\s*;\s*\}\s*\)\s*\(\s*\)\s*;'
    if re.search(corrupt_pattern, text):
        text = re.sub(corrupt_pattern, '', text)

    masha_js_block = """// >>> [MASHA_V3_KIOSK_START]
function PlaySpeech(text) {
	if (!text) {
		StopMashaSpeech();
		return;
	}
	if (Array.isArray(text)) {
		if (text.length === 0) {
			StopMashaSpeech();
			return;
		}
		var n = Math.floor(Math.random() * text.length);
		text = text[n];
	}
	if (typeof text !== "string" || text.trim() === "") {
		StopMashaSpeech();
		return;
	}
	try {
		var xhr = new XMLHttpRequest();
		xhr.open("GET", "http://127.0.0.1:8765/speak?text=" + encodeURIComponent(text), true);
		xhr.timeout = 2500;
		xhr.send();
	} catch(e) {}
}
function NotifyKioskBusy(busy) {
	try {
		var xhr = new XMLHttpRequest();
		xhr.open("GET", "http://127.0.0.1:8765/kiosk?busy=" + (busy ? "1" : "0"), true);
		xhr.timeout = 1000;
		xhr.send();
	} catch(e) {}
}
function StopMashaSpeech() {
	try {
		var xhr = new XMLHttpRequest();
		xhr.open("GET", "http://127.0.0.1:8765/kiosk/stop", true);
		xhr.timeout = 800;
		xhr.send();
	} catch(e) {}
}
// [Masha V3 Multimodal Kiosk Sync & Navigation]
(function() {
	var allowedPages = [
		"index.php", "photoservice.php", "gadanie.php",
		"games.php", "video.php", "gallery.php", "feedback.php",
		"puzzle.php", "colorlines.php", "thrimbles.php",
		"vignetteservice.php", "handchunk.php",
		"present.php", "showphoto.php"
	];
	var curPage = window.location.pathname.split("/").pop() || "index.php";

	function isMediaPlayingNow() {
		try {
			if (curPage === "video.php") {
				var v = document.getElementById("video") || document.querySelector("video");
				if (!v) { return (window.location.search.indexOf("video=") !== -1); }
				return (!v.paused && !v.ended);
			}
			var vids = document.getElementsByTagName("video");
			for (var i = 0; i < vids.length; i++) {
				if (vids[i] && !vids[i].paused && !vids[i].ended) { return true; }
			}
		} catch(e) {}
		return false;
	}

	try {
		var xhrCtx = new XMLHttpRequest();
		xhrCtx.open("GET", "http://127.0.0.1:8765/kiosk/context?page=" + encodeURIComponent(curPage) + "&media=" + (isMediaPlayingNow() ? "1" : "0"), true);
		xhrCtx.timeout = 1000;
		xhrCtx.send();
	} catch(e) {}

	function updateKioskHud(hudState) {
		var badge = document.getElementById("masha-kiosk-hud");
		if (!badge) {
			if (!document.body) { return; }
			badge = document.createElement("div");
			badge.id = "masha-kiosk-hud";
			badge.style.position = "fixed";
			badge.style.bottom = "18px";
			badge.style.right = "24px";
			badge.style.left = "auto";
			badge.style.transform = "none";
			badge.style.zIndex = "999999";
			badge.style.pointerEvents = "auto";
			badge.style.cursor = "pointer";
			badge.style.userSelect = "none";
			badge.style.display = "flex";
			badge.style.alignItems = "center";
			badge.style.gap = "8px";
			badge.style.padding = "6px 16px";
			badge.style.borderRadius = "20px";
			badge.style.background = "rgba(15, 23, 42, 0.85)";
			badge.style.border = "1px solid rgba(255, 255, 255, 0.2)";
			badge.style.boxShadow = "0 4px 16px rgba(0, 0, 0, 0.4)";
			badge.style.fontFamily = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";
			badge.style.fontSize = "13px";
			badge.style.fontWeight = "600";
			badge.style.color = "#ffffff";
			badge.style.letterSpacing = "0.3px";
			badge.style.userSelect = "none";
			badge.style.transition = "all 0.25s ease";
			badge.innerHTML = '<span id="masha-hud-dot" style="width:9px;height:9px;border-radius:50%;display:inline-block;transition:all 0.25s ease;"></span><span id="masha-hud-text"></span>';
			var tapCount = 0;
			var lastTapAt = 0;
			var lastTouchTapAt = 0;
			function handleHudTap(ev) {
				try {
					if (ev && ev.stopPropagation) { ev.stopPropagation(); }
					var nowMs = Date.now();
					if (ev && ev.type === "touchstart") {
						lastTouchTapAt = nowMs;
					} else if (ev && ev.type === "mousedown" && (nowMs - lastTouchTapAt < 450)) {
						return;
					}
					if (nowMs - lastTapAt > 3000) { tapCount = 0; }
					tapCount++;
					lastTapAt = nowMs;
					if (tapCount >= 5) {
						tapCount = 0;
						if (window.__mashaOpenAdmin) { window.__mashaOpenAdmin(); }
					}
				} catch(err) {}
			}
			badge.addEventListener("mousedown", handleHudTap, true);
			badge.addEventListener("touchstart", handleHudTap, true);
			document.body.appendChild(badge);
		}
		var dot = document.getElementById("masha-hud-dot");
		var txt = document.getElementById("masha-hud-text");
		if (!dot || !txt) { return; }

		var configs = {
			"LISTENING": { text: "Слушаю вас...", color: "#00E676", shadow: "0 0 10px #00E676" },
			"THINKING":  { text: "Думаю...",      color: "#FFD600", shadow: "0 0 10px #FFD600" },
			"SPEAKING":  { text: "Говорю...",      color: "#FF1744", shadow: "0 0 10px #FF1744" },
			"KIOSK":     { text: "Киоск активен", color: "#2979FF", shadow: "0 0 10px #2979FF" },
			"MUTED":     { text: "Режим тишины", color: "#9E9E9E", shadow: "0 0 8px #9E9E9E" }
		};
		var cfg = configs[hudState] || configs["LISTENING"];
		dot.style.backgroundColor = cfg.color;
		dot.style.boxShadow = cfg.shadow;
		txt.textContent = cfg.text;
	}

	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", function() { updateKioskHud("LISTENING"); });
	} else {
		updateKioskHud("LISTENING");
	}

	function pollNav() {
		try {
			var xhr = new XMLHttpRequest();
			xhr.open("GET", "http://127.0.0.1:8765/kiosk/command?page=" + encodeURIComponent(curPage) + "&media=" + (isMediaPlayingNow() ? "1" : "0"), true);
			xhr.timeout = 800;
			xhr.onload = function() {
				if (xhr.status === 200 && xhr.responseText) {
					try {
						var res = JSON.parse(xhr.responseText);
						if (res) {
							if (res.hud) {
								updateKioskHud(res.hud);
							}
							if (res.navigate) {
								var target = String(res.navigate).trim();
								if (allowedPages.indexOf(target) !== -1 && target !== curPage) {
									window.location.href = target;
								}
							}
						}
					} catch(err) {}
				}
			};
			xhr.send();
		} catch(e) {}
	}
	setInterval(pollNav, 500);
})();
// <<< [MASHA_V3_KIOSK_END]"""

    marker_pattern = r'// >>> \[MASHA_V3_KIOSK_START\][\s\S]*?// <<< \[MASHA_V3_KIOSK_END\]'
    if re.search(marker_pattern, text):
        text = re.sub(marker_pattern, lambda _: masha_js_block, text)
    else:
        old_speech_pattern = r'function\s+PlaySpeech\(text\)[\s\S]*?(?:SendToRobot\("/playspeech"|/\*\s*Старый голос|//\s*\[Masha V3)[\s\S]*?\n\}\n(?:\(function\(\)[\s\S]*?setInterval\(pollNav,\s*500\);\s*\}\)\(\);)?'
        if re.search(old_speech_pattern, text):
            text = re.sub(old_speech_pattern, lambda _: masha_js_block, text, count=1)
        else:
            text = text + "\n\n" + masha_js_block

    masha_touch_block = """// >>> [MASHA_V3_TOUCH_START]
(function() {
	var lastTouchMs = 0;
	function isInsideAdminOrHud(el) {
		while (el) {
			if (el.id === "masha-kiosk-hud" || el.id === "masha-admin-modal") { return true; }
			el = el.parentNode;
		}
		return false;
	}
	function handleKioskTouch(e) {
		try {
			if (e && isInsideAdminOrHud(e.target)) { return; }
			var now = Date.now();
			if (now - lastTouchMs < 300) { return; }
			lastTouchMs = now;
			NotifyKioskBusy(1);
			StopMashaSpeech();
		} catch(err) {}
	}
	document.addEventListener("mousedown", handleKioskTouch, true);
	document.addEventListener("touchstart", handleKioskTouch, true);
})();
// <<< [MASHA_V3_TOUCH_END]"""

    touch_marker_pattern = r'// >>> \[MASHA_V3_TOUCH_START\][\s\S]*?// <<< \[MASHA_V3_TOUCH_END\]'
    if re.search(touch_marker_pattern, text):
        text = re.sub(touch_marker_pattern, lambda _: masha_touch_block, text)
    else:
        text = text + "\n\n" + masha_touch_block

    masha_admin_block = """// >>> [MASHA_V4_ADMIN_START]
(function() {
	var activePin = "";
	var enteredPin = "";
	var cachedData = null;
	var activeTab = "main";
	var autoCloseTimer = null;

	function escHtml(s) {
		return (s === null || s === undefined ? "" : String(s)).split("&").join("&amp;").split("<").join("&lt;").split(">").join("&gt;").split(String.fromCharCode(34)).join("&quot;");
	}

	function touchAutoClose() {
		if (autoCloseTimer) { clearTimeout(autoCloseTimer); autoCloseTimer = null; }
		if (!document.getElementById("masha-admin-modal")) { return; }
		autoCloseTimer = setTimeout(function() {
			activePin = "";
			closeModal();
		}, 120000);
	}

	function apiGet(path, cb) {
		try {
			var xhr = new XMLHttpRequest();
			xhr.open("GET", "http://127.0.0.1:8765" + path, true);
			xhr.timeout = 2000;
			xhr.onload = function() {
				var parsed = null;
				try { parsed = JSON.parse(xhr.responseText); } catch(e) {}
				cb(xhr.status, parsed);
			};
			xhr.onerror = function() { cb(0, null); };
			xhr.ontimeout = function() { cb(0, null); };
			xhr.send();
		} catch(e) { cb(0, null); }
	}

	function apiPost(path, obj, cb) {
		try {
			var xhr = new XMLHttpRequest();
			xhr.open("POST", "http://127.0.0.1:8765" + path, true);
			xhr.setRequestHeader("Content-Type", "application/json; charset=utf-8");
			xhr.timeout = 3000;
			xhr.onload = function() {
				var parsed = null;
				try { parsed = JSON.parse(xhr.responseText); } catch(e) {}
				cb(xhr.status, parsed);
			};
			xhr.onerror = function() { cb(0, null); };
			xhr.ontimeout = function() { cb(0, null); };
			xhr.send(JSON.stringify(obj));
		} catch(e) { cb(0, null); }
	}

	function closeModal() {
		if (autoCloseTimer) { clearTimeout(autoCloseTimer); autoCloseTimer = null; }
		var m = document.getElementById("masha-admin-modal");
		if (m && m.parentNode) { m.parentNode.removeChild(m); }
		enteredPin = "";
	}

	function stopAll(e) {
		if (e && e.stopPropagation) { e.stopPropagation(); }
	}

	function btnStyle(bg, border) {
		return "padding:10px 14px;border-radius:10px;border:1px solid " + (border || "rgba(255,255,255,0.2)") + ";background:" + bg + ";color:#fff;font-size:15px;font-weight:600;cursor:pointer;margin:4px;";
	}

	function fetchAndRenderDashboard(modal, statusMsg, forceRefresh) {
		var qs = "/admin/state?pin=" + encodeURIComponent(activePin) + (forceRefresh ? "&refresh=1" : "");
		apiGet(qs, function(code, res) {
			if (code !== 200 || !res || !res.ok) {
				activePin = "";
				renderPinScreen(modal, "Требуется PIN-код");
				return;
			}
			cachedData = res;
			renderDashboard(modal, res, statusMsg);
			if (forceRefresh) {
				setTimeout(function() {
					if (document.getElementById("masha-admin-modal") && activePin) {
						apiGet("/admin/state?pin=" + encodeURIComponent(activePin), function(c2, r2) {
							if (c2 === 200 && r2 && r2.ok) {
								cachedData = r2;
								renderDashboard(modal, r2, statusMsg);
							}
						});
					}
				}, 900);
			}
		});
	}

	function applyUpdate(modal, updates, action, msg) {
		var body = { pin: activePin };
		for (var k in updates) {
			if (Object.prototype.hasOwnProperty.call(updates, k)) { body[k] = updates[k]; }
		}
		if (action) { body.action = action; }
		apiPost("/admin/update", body, function(code, res) {
			if (code === 200 && res && res.ok) {
				fetchAndRenderDashboard(modal, msg || "Сохранено");
			} else {
				fetchAndRenderDashboard(modal, "Ошибка сохранения");
			}
		});
	}

	function renderPinScreen(modal, errText) {
		touchAutoClose();
		var dots = "";
		for (var i = 0; i < 4; i++) {
			dots += (i < enteredPin.length) ? " * " : " _ ";
		}
		var html = '<div id="masha-admin-card" style="width:360px;max-width:94vw;background:#0f172a;border:1px solid rgba(255,255,255,0.2);border-radius:18px;padding:20px;color:#fff;font-family:Segoe UI,Arial,sans-serif;text-align:center;box-shadow:0 16px 48px rgba(0,0,0,0.6);">';
		html += '<div style="font-size:19px;font-weight:700;margin-bottom:8px;">Админ-панель Маши</div>';
		html += '<div style="font-size:13px;color:#94a3b8;margin-bottom:12px;">Введите PIN-код доступа</div>';
		html += '<div style="font-size:28px;letter-spacing:6px;background:#1e293b;border-radius:10px;padding:10px;margin-bottom:10px;">' + dots + '</div>';
		html += '<div style="min-height:20px;color:#f87171;font-size:13px;margin-bottom:8px;">' + escHtml(errText || "") + '</div>';
		html += '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;">';
		var keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "Del", "0", "OK"];
		for (var k = 0; k < keys.length; k++) {
			var kv = keys[k];
			var kbg = kv === "OK" ? "#16a34a" : (kv === "Del" ? "#475569" : "#1e293b");
			html += '<button type="button" data-pin-key="' + kv + '" style="padding:14px 0;font-size:18px;font-weight:700;border-radius:10px;border:1px solid rgba(255,255,255,0.15);background:' + kbg + ';color:#fff;cursor:pointer;">' + kv + '</button>';
		}
		html += '</div>';
		html += '<button type="button" id="masha-pin-cancel" style="' + btnStyle("#334155") + 'width:100%;margin-top:12px;">Закрыть</button>';
		html += '</div>';
		modal.innerHTML = html;

		var btns = modal.querySelectorAll("[data-pin-key]");
		for (var b = 0; b < btns.length; b++) {
			btns[b].onclick = function() {
				var key = this.getAttribute("data-pin-key");
				if (key === "Del") {
					enteredPin = enteredPin.slice(0, -1);
					renderPinScreen(modal, "");
				} else if (key === "OK") {
					if (!enteredPin) { return; }
					activePin = enteredPin;
					apiGet("/admin/state?pin=" + encodeURIComponent(activePin), function(code, res) {
						if (code === 200 && res && res.ok) {
							cachedData = res;
							enteredPin = "";
							renderDashboard(modal, res, "");
						} else {
							activePin = "";
							enteredPin = "";
							renderPinScreen(modal, "Неверный PIN-код");
						}
					});
				} else if (enteredPin.length < 8) {
					enteredPin += key;
					renderPinScreen(modal, "");
				}
			};
		}
		var cancelBtn = document.getElementById("masha-pin-cancel");
		if (cancelBtn) { cancelBtn.onclick = closeModal; }
	}

	function renderDashboard(modal, data, statusMsg) {
		touchAutoClose();
		var st = data.state || {};
		var presets = data.presets || [];
		var logs = data.recent_logs || [];
		var dlg = data.recent_dialogue || [];
		var h = data.health || {};
		var batHTop = h.battery || {};
		var batPctTop = (typeof batHTop.percent === "number") ? batHTop.percent : -1;
		var batTopStr = (batPctTop >= 0) ? (" | Заряд: " + batPctTop + "%" + (batHTop.charging ? " (зарядка)" : "")) : "";
		var balHTop = h.balance || {};
		var balPctTop = (balHTop.available && typeof balHTop.percent === "number" && balHTop.percent >= 0) ? Math.round(balHTop.percent) : -1;
		var balTopStr = (balPctTop >= 0) ? (" | ИИ: " + balPctTop + "%") : "";
		var tail = logs.slice(-8).join("\\n");
		var nextModel = (st.llm_model === "deepseek-flash" || st.llm_model === "deepseek-chat") ? "GigaChat-3-Ultra" : ((st.llm_model === "GigaChat-3-Ultra") ? "GigaChat-3-Lightning" : "deepseek-flash");
		var nextVoice = (st.tts_voice === "sveta") ? "masha" : "sveta";
		var vLabel = (st.tts_voice === "masha") ? "Маша" : "Света";

		var html = '<div id="masha-admin-card" style="width:780px;max-width:96vw;max-height:92vh;overflow-y:auto;background:#0f172a;border:1px solid rgba(255,255,255,0.22);border-radius:18px;padding:18px;color:#fff;font-family:Segoe UI,Arial,sans-serif;box-shadow:0 16px 48px rgba(0,0,0,0.65);">';
		html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">';
		html += '<div>';
		html += '<div style="font-size:20px;font-weight:700;">Управление Машей V4</div>';
		html += '<div style="font-size:12px;color:#94a3b8;margin-top:2px;">Время: ' + escHtml(data.server_time || "--:--") + batTopStr + balTopStr + ' | Автовыход: 2 мин</div>';
		html += '</div>';
		html += '<button type="button" id="masha-adm-close" style="' + btnStyle("#475569") + '">Закрыть X</button>';
		html += '</div>';

		if (statusMsg) {
			html += '<div style="background:#14532d;color:#bbf7d0;padding:8px 12px;border-radius:8px;margin-bottom:10px;font-size:14px;">' + escHtml(statusMsg) + '</div>';
		}

		var tabs = [
			{ id: "main", label: "Управление" },
			{ id: "note", label: "Заметка и голос" },
			{ id: "diag", label: "Диагностика" }
		];
		html += '<div style="display:flex;gap:8px;margin-bottom:14px;border-bottom:1px solid rgba(255,255,255,0.12);padding-bottom:10px;">';
		for (var ti = 0; ti < tabs.length; ti++) {
			var tb = tabs[ti];
			var tAct = (activeTab === tb.id);
			var tBg = tAct ? "#2563eb" : "#1e293b";
			var tBorder = tAct ? "#60a5fa" : "rgba(255,255,255,0.16)";
			html += '<button type="button" data-tab-id="' + tb.id + '" style="' + btnStyle(tBg, tBorder) + 'flex:1;margin:0;padding:11px 12px;">' + tb.label + '</button>';
		}
		html += '</div>';

		if (activeTab === "main") {
			var muteBg = st.muted ? "#dc2626" : "#16a34a";
			var muteTxt = st.muted ? "РЕЖИМ ТИШИНЫ ВКЛ - Вкл. звук" : "Звук активен - Режим тишины";
			html += '<div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px;">';
			html += '<button type="button" id="masha-adm-mute" style="' + btnStyle(muteBg) + 'flex:2;padding:14px;">' + muteTxt + '</button>';
			html += '<button type="button" id="masha-adm-stop" style="' + btnStyle("#d97706") + 'flex:1;padding:14px;">Стоп речь</button>';
			html += '<button type="button" id="masha-adm-reset" style="' + btnStyle("#0284c7") + 'flex:1;padding:14px;">Новый гость</button>';
			html += '</div>';

			html += '<div style="font-size:14px;color:#94a3b8;margin-bottom:6px;">Режим мероприятия:</div>';
			html += '<div style="display:flex;flex-wrap:wrap;margin-bottom:14px;">';
			for (var i = 0; i < presets.length; i++) {
				var p = presets[i];
				var isAct = (p.id === st.active_event);
				var pBg = isAct ? "#2563eb" : "#1e293b";
				var pBorder = isAct ? "#60a5fa" : "rgba(255,255,255,0.18)";
				html += '<button type="button" data-ev-id="' + escHtml(p.id) + '" style="' + btnStyle(pBg, pBorder) + '">' + escHtml(p.title) + '</button>';
			}
			html += '</div>';

			html += '<div style="font-size:14px;color:#94a3b8;margin-bottom:6px;">Акустика зала (шум сейчас: ' + escHtml(data.noise_level) + '):</div>';
			html += '<div style="display:flex;flex-wrap:wrap;align-items:center;margin-bottom:14px;">';
			var acModes = [
				{ id: "quiet", label: "Тихий холл" },
				{ id: "normal", label: "Обычный зал" },
				{ id: "noisy", label: "Шумная выставка" }
			];
			for (var ai = 0; ai < acModes.length; ai++) {
				var ac = acModes[ai];
				var acAct = ((st.acoustic_profile || "normal") === ac.id);
				html += '<button type="button" data-ac-id="' + ac.id + '" style="' + btnStyle(acAct ? "#0f766e" : "#1e293b", acAct ? "#2dd4bf" : "rgba(255,255,255,0.18)") + '">' + ac.label + '</button>';
			}
			html += '<button type="button" id="masha-adm-cal" style="' + btnStyle("#475569") + '">Калибровка шума (3с)</button>';
			html += '<button type="button" id="masha-adm-head" style="' + btnStyle("#475569") + '">Выровнять голову</button>';
			html += '<button type="button" id="masha-adm-min" style="' + btnStyle("#475569") + '">Свернуть окна</button>';
			html += '</div>';

			html += '<div style="font-size:14px;color:#94a3b8;margin-bottom:6px;">Громкость речи Маши:</div>';
			html += '<div style="display:flex;flex-wrap:wrap;margin-bottom:4px;">';
			var vols = [
				{ val: 0.6, label: "60%" },
				{ val: 0.85, label: "85%" },
				{ val: 1.0, label: "100%" },
				{ val: 1.25, label: "125%" }
			];
			var curVol = Number(st.tts_volume || 1.0);
			for (var vi = 0; vi < vols.length; vi++) {
				var v = vols[vi];
				var vAct = (Math.abs(curVol - v.val) < 0.06);
				html += '<button type="button" data-vol-val="' + v.val + '" style="' + btnStyle(vAct ? "#2563eb" : "#1e293b", vAct ? "#60a5fa" : "rgba(255,255,255,0.18)") + 'min-width:84px;">' + v.label + '</button>';
			}
			html += '</div>';
		} else if (activeTab === "note") {
			var curNote = st.custom_note || "";
			html += '<div style="display:flex;justify-content:space-between;align-items:center;font-size:14px;color:#94a3b8;margin-bottom:6px;">';
			html += '<span>Заметка на сегодня (приоритет над базой):</span>';
			html += '<span id="masha-adm-note-count">' + curNote.length + ' / 2000</span>';
			html += '</div>';
			html += '<div style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:8px;">';
			html += '<button type="button" data-note-tpl="sched" style="' + btnStyle("#334155") + 'padding:6px 10px;font-size:13px;">+ Расписание</button>';
			html += '<button type="button" data-note-tpl="change" style="' + btnStyle("#334155") + 'padding:6px 10px;font-size:13px;">+ Изменение</button>';
			html += '<button type="button" data-note-tpl="guests" style="' + btnStyle("#334155") + 'padding:6px 10px;font-size:13px;">+ Гости дня</button>';
			html += '</div>';
			html += '<textarea id="masha-adm-note" rows="5" maxlength="2000" placeholder="Программа дня, изменения в корпусе, важные гости..." style="width:100%;box-sizing:border-box;padding:10px;border-radius:10px;border:1px solid rgba(255,255,255,0.25);background:#1e293b;color:#fff;font-size:14px;font-family:inherit;resize:vertical;margin-bottom:8px;">' + escHtml(curNote) + '</textarea>';
			html += '<div style="display:flex;gap:8px;margin-bottom:14px;">';
			html += '<button type="button" id="masha-adm-save-note" style="' + btnStyle("#2563eb") + '">Сохранить заметку</button>';
			html += '<button type="button" id="masha-adm-clear-note" style="' + btnStyle("#475569") + '">Очистить</button>';
			html += '</div>';

			html += '<div style="font-size:14px;color:#94a3b8;margin-bottom:6px;">Приветствие дня (для прохожих, опционально):</div>';
			html += '<div style="display:flex;gap:8px;margin-bottom:14px;">';
			html += '<input id="masha-adm-daily-greet" type="text" maxlength="240" value="' + escHtml(st.daily_greeting || "") + '" placeholder="Пусто = стандартные приветствия выбранного мероприятия" style="flex:1;padding:10px;border-radius:10px;border:1px solid rgba(255,255,255,0.25);background:#1e293b;color:#fff;font-size:14px;">';
			html += '<button type="button" id="masha-adm-save-dg" style="' + btnStyle("#2563eb") + '">Сохранить</button>';
			html += '<button type="button" id="masha-adm-clear-dg" style="' + btnStyle("#475569") + '">Сбросить</button>';
			html += '</div>';

			html += '<div style="display:flex;flex-wrap:wrap;gap:6px;">';
			var gBg = st.greet_unknown_faces ? "#0f766e" : "#334155";
			var gTxt = st.greet_unknown_faces ? "Приветствовать прохожих: ВКЛ" : "Приветствовать прохожих: ВЫКЛ";
			html += '<button type="button" id="masha-adm-greet" style="' + btnStyle(gBg) + '">' + gTxt + '</button>';
			html += '<button type="button" id="masha-adm-model" style="' + btnStyle("#1e293b") + '">Модель: ' + escHtml(st.llm_model) + '</button>';
			html += '<button type="button" id="masha-adm-voice" style="' + btnStyle("#1e293b") + '">Голос: ' + vLabel + '</button>';
			html += '</div>';
		} else {
			var llmH = h.llm || {};
			var micH = h.mic || {};
			var ttsH = h.tts || {};
			var kskH = h.kiosk || {};
			var batH = h.battery || {};
			var batPct = (typeof batH.percent === "number") ? batH.percent : -1;
			var batDot = (batPct < 0) ? "#64748b" : ((batH.charging || batPct >= 50) ? "#22c55e" : (batPct >= 25 ? "#eab308" : "#ef4444"));
			var batInfo = (batPct >= 0) ? (batPct + "% | " + (batH.charging ? "На зарядке" : "От батареи")) : "Нет данных от контроллера";
			var llmDot = (llmH.ok === true) ? "#22c55e" : ((llmH.ready && llmH.ok === null) ? "#eab308" : "#ef4444");
			var llmInfo = (llmH.ok === true) ? ("OK | TTFT: " + escHtml(llmH.ttft) + "с") : (llmH.ready ? (llmH.ok === false ? ("Ошибка: " + escHtml(llmH.error || "сеть")) : "Ожидание запроса") : "Нет ключа/клиента");
			var micDot = micH.active ? "#22c55e" : "#ef4444";
			var micInfo = (micH.active ? "Активен" : "Нет потока") + " | Шум: " + escHtml(data.noise_level);
			var ttsDot = ttsH.ready ? "#22c55e" : (ttsH.loaded ? "#ef4444" : "#eab308");
			var ttsInfo = ttsH.ready ? ("Готов | Голос: " + escHtml(ttsH.voice || "sveta")) : (ttsH.loaded ? "Ошибка инициализации" : "Не загружен / Предпросмотр");
			var faceTxt = kskH.last_face ? (escHtml(kskH.last_face) + " (" + escHtml(kskH.last_face_age) + "с назад)") : "пока никого";
			var balH = h.balance || {};
			var balLvl = String(balH.level || "unknown");
			var balDot = (balLvl === "green") ? "#22c55e" : ((balLvl === "yellow") ? "#eab308" : ((balLvl === "red") ? "#ef4444" : "#64748b"));
			var balPct = (balH.available && typeof balH.percent === "number" && balH.percent >= 0) ? Number(balH.percent) : -1;
			var balText = "Ожидание баланса... | Сегодня: " + (balH.today_turns || 0) + " репл.";
			if (balPct >= 0) {
				var balAmtStr = "";
				if (balH.provider === "gigachat") {
					balAmtStr = (Number(balH.amount || 0) / 1000000).toFixed(1) + "M ток.";
				} else {
					balAmtStr = Number(balH.amount || 0).toFixed(2) + " " + escHtml(balH.currency || "CNY") + " (~" + Math.round(Number(balH.rub_approx || 0)) + " руб.)";
				}
				var cacheStr = (typeof balH.cache_hit_pct === "number" && balH.cache_hit_pct >= 0) ? (" | Кэш: " + Math.round(balH.cache_hit_pct) + "%") : "";
				balText = balPct.toFixed(1) + "% (" + balAmtStr + ") | ~" + (balH.est_turns_left || 0) + " репл.<br>Сегодня: " + (balH.today_turns || 0) + " репл." + cacheStr;
			}
			var cards = [
				{ title: "ИИ (" + escHtml(st.llm_model || "LLM") + ")", dot: llmDot, text: llmInfo },
				{ title: "Микрофон", dot: micDot, text: micInfo },
				{ title: "Kokoro TTS", dot: ttsDot, text: ttsInfo },
				{ title: "Киоск и лица", dot: "#22c55e", text: "Экран: " + escHtml(kskH.page || "index.php") + " | Гость: " + faceTxt },
				{ title: "Батарея робота", dot: batDot, text: batInfo },
				{ title: "Баланс и токены ИИ", dot: balDot, text: balText, barPct: balPct, barColor: balDot }
			];
			html += '<div style="font-size:14px;color:#94a3b8;margin-bottom:6px;">Светофор здоровья:</div>';
			html += '<div style="display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-bottom:12px;">';
			for (var ci = 0; ci < cards.length; ci++) {
				var cd = cards[ci];
				html += '<div style="background:#1e293b;border:1px solid rgba(255,255,255,0.14);border-radius:10px;padding:10px;">';
				html += '<div style="display:flex;align-items:center;gap:8px;font-weight:700;font-size:14px;margin-bottom:4px;">';
				html += '<span style="width:10px;height:10px;border-radius:50%;display:inline-block;background:' + cd.dot + ';"></span>';
				html += '<span>' + cd.title + '</span></div>';
				html += '<div style="font-size:13px;color:#cbd5e1;">' + cd.text + '</div>';
				if (typeof cd.barPct === "number" && cd.barPct >= 0) {
					var bw = Math.max(0, Math.min(100, cd.barPct)).toFixed(1);
					html += '<div style="margin-top:6px;height:6px;border-radius:999px;background:#0f172a;overflow:hidden;"><div style="height:100%;width:' + bw + '%;background:' + cd.barColor + ';"></div></div>';
				}
				html += '</div>';
			}
			html += '</div>';

			html += '<div style="font-size:14px;color:#94a3b8;margin-bottom:6px;">Последний диалог (Гость -> Маша):</div>';
			html += '<div style="background:#020617;border-radius:10px;padding:10px;margin-bottom:12px;max-height:140px;overflow-y:auto;font-size:13px;">';
			if (dlg.length === 0) {
				html += '<div style="color:#64748b;">Пока не было диалогов</div>';
			} else {
				var startD = Math.max(0, dlg.length - 4);
				for (var di = startD; di < dlg.length; di++) {
					var ex = dlg[di];
					html += '<div style="margin-bottom:8px;border-bottom:1px solid rgba(255,255,255,0.08);padding-bottom:6px;">';
					html += '<div style="color:#93c5fd;">[' + escHtml(ex.ts) + '] Гость: ' + escHtml(ex.user) + '</div>';
					html += '<div style="color:#e2e8f0;margin-top:2px;">Маша: ' + escHtml(ex.masha) + '</div>';
					html += '</div>';
				}
			}
			html += '</div>';

			html += '<div style="display:flex;justify-content:space-between;align-items:center;font-size:13px;color:#cbd5e1;margin-bottom:6px;">';
			html += '<span>Статус HUD: ' + escHtml(data.hud) + '</span>';
			html += '<button type="button" id="masha-adm-refresh" style="' + btnStyle("#334155") + 'padding:6px 10px;font-size:13px;">Обновить</button>';
			html += '</div>';
			html += '<pre style="margin:0;padding:10px;border-radius:10px;background:#020617;color:#94a3b8;font-size:12px;max-height:130px;overflow-y:auto;white-space:pre-wrap;">' + escHtml(tail || "Логи пока пусты") + '</pre>';
		}
		html += '</div>';
		modal.innerHTML = html;

		var closeEl = document.getElementById("masha-adm-close");
		if (closeEl) { closeEl.onclick = closeModal; }
		var tabBtns = modal.querySelectorAll("[data-tab-id]");
		for (var tbIdx = 0; tbIdx < tabBtns.length; tbIdx++) {
			tabBtns[tbIdx].onclick = function() {
				activeTab = this.getAttribute("data-tab-id") || "main";
				renderDashboard(modal, cachedData || data, "");
			};
		}

		var muteEl = document.getElementById("masha-adm-mute");
		if (muteEl) {
			muteEl.onclick = function() { applyUpdate(modal, { muted: !st.muted }, "", !st.muted ? "Режим тишины включен" : "Звук включен"); };
		}
		var stopEl = document.getElementById("masha-adm-stop");
		if (stopEl) {
			stopEl.onclick = function() { applyUpdate(modal, {}, "stop_speech", "Текущая речь остановлена"); };
		}
		var resetEl = document.getElementById("masha-adm-reset");
		if (resetEl) {
			resetEl.onclick = function() { applyUpdate(modal, {}, "reset_dialogue", "Память диалога очищена"); };
		}
		var evBtns = modal.querySelectorAll("[data-ev-id]");
		for (var j = 0; j < evBtns.length; j++) {
			evBtns[j].onclick = function() {
				var evId = this.getAttribute("data-ev-id");
				applyUpdate(modal, { active_event: evId }, "", "Мероприятие переключено");
			};
		}
		var acBtns = modal.querySelectorAll("[data-ac-id]");
		for (var ak = 0; ak < acBtns.length; ak++) {
			acBtns[ak].onclick = function() {
				var acId = this.getAttribute("data-ac-id");
				applyUpdate(modal, { acoustic_profile: acId }, "", "Профиль акустики обновлён");
			};
		}
		var calEl = document.getElementById("masha-adm-cal");
		if (calEl) {
			calEl.onclick = function() { applyUpdate(modal, {}, "calibrate_noise", "Калибровка шума запущена"); };
		}
		var headEl = document.getElementById("masha-adm-head");
		if (headEl) {
			headEl.onclick = function() { applyUpdate(modal, {}, "center_head", "Команда выравнивания головы отправлена"); };
		}
		var minEl = document.getElementById("masha-adm-min");
		if (minEl) {
			minEl.onclick = function() {
				applyUpdate(modal, {}, "minimize_windows", "Окна свёрнуты");
				setTimeout(closeModal, 350);
			};
		}
		var volBtns = modal.querySelectorAll("[data-vol-val]");
		for (var vk = 0; vk < volBtns.length; vk++) {
			volBtns[vk].onclick = function() {
				var vv = parseFloat(this.getAttribute("data-vol-val") || "1.0");
				applyUpdate(modal, { tts_volume: vv }, "", "Громкость изменена");
			};
		}

		var noteEl = document.getElementById("masha-adm-note");
		var noteCntEl = document.getElementById("masha-adm-note-count");
		if (noteEl && noteCntEl) {
			noteEl.oninput = function() {
				noteCntEl.textContent = noteEl.value.length + " / 2000";
				touchAutoClose();
			};
		}
		var tplBtns = modal.querySelectorAll("[data-note-tpl]");
		var tplMap = {
			"sched": "10:00 - Регистрация\\n11:00 - Открытие (актовый зал)\\n12:30 - Мастер-класс (каб. 205)",
			"change": "ВАЖНО: Сегодня столовая закрыта, работает буфет на первом этаже.",
			"guests": "Сегодня в гостях: руководство и почётные гости ЧКИ РУК."
		};
		for (var tk = 0; tk < tplBtns.length; tk++) {
			tplBtns[tk].onclick = function() {
				var key = this.getAttribute("data-note-tpl");
				var snippet = tplMap[key] || "";
				if (noteEl && snippet) {
					var cur = noteEl.value ? (noteEl.value.trim() + "\\n") : "";
					noteEl.value = (cur + snippet).slice(0, 2000);
					if (noteCntEl) { noteCntEl.textContent = noteEl.value.length + " / 2000"; }
					touchAutoClose();
				}
			};
		}
		var saveNoteEl = document.getElementById("masha-adm-save-note");
		if (saveNoteEl) {
			saveNoteEl.onclick = function() {
				applyUpdate(modal, { custom_note: noteEl ? noteEl.value : "" }, "", "Заметка обновлена");
			};
		}
		var clearNoteEl = document.getElementById("masha-adm-clear-note");
		if (clearNoteEl) {
			clearNoteEl.onclick = function() { applyUpdate(modal, { custom_note: "" }, "", "Заметка очищена"); };
		}
		var saveDgEl = document.getElementById("masha-adm-save-dg");
		if (saveDgEl) {
			saveDgEl.onclick = function() {
				var dgInp = document.getElementById("masha-adm-daily-greet");
				applyUpdate(modal, { daily_greeting: dgInp ? dgInp.value : "" }, "", "Приветствие дня обновлено");
			};
		}
		var clearDgEl = document.getElementById("masha-adm-clear-dg");
		if (clearDgEl) {
			clearDgEl.onclick = function() { applyUpdate(modal, { daily_greeting: "" }, "", "Приветствие дня сброшено"); };
		}
		var greetEl = document.getElementById("masha-adm-greet");
		if (greetEl) {
			greetEl.onclick = function() { applyUpdate(modal, { greet_unknown_faces: !st.greet_unknown_faces }, "", "Автоприветствия обновлены"); };
		}
		var modelEl = document.getElementById("masha-adm-model");
		if (modelEl) {
			modelEl.onclick = function() { applyUpdate(modal, { llm_model: nextModel }, "", "Модель переключена"); };
		}
		var voiceEl = document.getElementById("masha-adm-voice");
		if (voiceEl) {
			voiceEl.onclick = function() { applyUpdate(modal, { tts_voice: nextVoice }, "", "Голос переключен"); };
		}
		var refEl = document.getElementById("masha-adm-refresh");
		if (refEl) {
			refEl.onclick = function() { fetchAndRenderDashboard(modal, "Обновлено", true); };
		}
	}

	var blockRomb = false;
	function isOverlayTarget(el) {
		var cur = el;
		while (cur && cur !== document.body && cur !== document.documentElement) {
			if (cur.id === "masha-admin-modal" || cur.id === "masha-kiosk-hud") { return true; }
			cur = cur.parentNode;
		}
		return false;
	}
	function shouldBlockRomb(ev) {
		if (document.getElementById("masha-admin-modal")) { return true; }
		return !!(ev && ev.target && isOverlayTarget(ev.target));
	}
	function resetRombActive() {
		try {
			if (window.rombActiveButton) {
				window.rombActiveButton.down = false;
				window.rombActiveButton = null;
			}
		} catch(err) {}
	}
	function installRombGuard() {
		var names = ["RombMouseDown", "RombMouseMove", "RombMouseUp"];
		for (var idx = 0; idx < names.length; idx++) {
			(function(fnName) {
				var orig = window[fnName];
				if (typeof orig === "function" && !orig.__mashaGuarded) {
					var wrapped = function() {
						if (blockRomb || document.getElementById("masha-admin-modal")) {
							resetRombActive();
							return;
						}
						return orig.apply(this, arguments);
					};
					wrapped.__mashaGuarded = true;
					window[fnName] = wrapped;
				}
			})(names[idx]);
		}
	}
	function onDocCapture(ev) {
		installRombGuard();
		blockRomb = shouldBlockRomb(ev);
		if (blockRomb) { resetRombActive(); }
	}
	var guardEvents = ["mousedown", "mousemove", "mouseup", "touchstart", "touchmove", "touchend", "touchcancel"];
	for (var gi = 0; gi < guardEvents.length; gi++) {
		document.addEventListener(guardEvents[gi], onDocCapture, true);
	}
	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", installRombGuard);
	} else {
		installRombGuard();
	}
	setTimeout(installRombGuard, 0);

	window.__mashaOpenAdmin = function() {
		if (!document.body) { return; }
		var existing = document.getElementById("masha-admin-modal");
		if (existing) { return; }
		activeTab = "main";
		var modal = document.createElement("div");
		modal.id = "masha-admin-modal";
		modal.style.position = "fixed";
		modal.style.left = "0";
		modal.style.top = "0";
		modal.style.width = "100%";
		modal.style.height = "100%";
		modal.style.background = "rgba(2, 6, 23, 0.78)";
		modal.style.zIndex = "1000000";
		modal.style.display = "flex";
		modal.style.alignItems = "center";
		modal.style.justifyContent = "center";
		modal.addEventListener("mousedown", stopAll, false);
		modal.addEventListener("touchstart", stopAll, false);
		modal.addEventListener("mousedown", touchAutoClose, false);
		modal.addEventListener("touchstart", touchAutoClose, false);
		modal.addEventListener("keydown", touchAutoClose, false);
		modal.addEventListener("input", touchAutoClose, false);
		document.body.appendChild(modal);
		touchAutoClose();
		if (activePin) {
			fetchAndRenderDashboard(modal, "");
		} else {
			enteredPin = "";
			renderPinScreen(modal, "");
		}
	};
})();
// <<< [MASHA_V4_ADMIN_END]"""

    admin_marker_pattern = r'// >>> \[MASHA_V4_ADMIN_START\][\s\S]*?// <<< \[MASHA_V4_ADMIN_END\]'
    if re.search(admin_marker_pattern, text):
        text = re.sub(admin_marker_pattern, lambda _: masha_admin_block, text)
    else:
        text = text + "\n\n" + masha_admin_block

    return text

def patch_cheboksary_i_content(text: str) -> str:
    text = re.sub(r'(?m)^\s*SpeechRecognizion\(true\);', '// SpeechRecognizion(true);', text)
    text = re.sub(r'(?m)^\s*SpeechRecognizer\((true|false)\);', r'// SpeechRecognizer(\1);', text)

    chatbot_stub = '''// [Masha V3] Старый чат-бот и встроенный SAPI-голос отключены навсегда
// include("cheboksary-chatbot.i");
function RobotDialog(inx) { return; }
function RobotPrompt() { return; }
robotDialogCount = 0;'''
    text = re.sub(
        r'(?m)^(?:[ \t]*//[^\r\n]*Старый чат-бот[^\r\n]*\r?\n)+[ \t]*//\s*include\("cheboksary-chatbot\.i"\);\r?\n(?:[ \t]*function RobotDialog\(inx\) \{ return; \}\r?\n[ \t]*function RobotPrompt\(\) \{ return; \}\r?\n[ \t]*robotDialogCount = 0;\r?\n?)+',
        lambda _: chatbot_stub + '\n',
        text
    )
    if '// include("cheboksary-chatbot.i");' not in text:
        text = re.sub(r'(?m)^[ \t]*include\("cheboksary-chatbot\.i"\);', lambda _: chatbot_stub, text)

    text = re.sub(r'function RobotDialogs\(\)[\s\S]*?\n\}', lambda _: 'function RobotDialogs()\n{\n\treturn;\n}', text)
    text = re.sub(
        r'(if\s*\(\s*hasFace\s*\)[ \t]*(?://[^\r\n]*)?\r?\n[ \t]*)(?://\s*\[Masha V3\]\s*)?RobotDialogs\(\);',
        r'\1{\n\t\t\t}',
        text
    )

    text = re.sub(r'(?m)^([ \t]*)(?://\s*)+PlaySpeech\("Открываю главную страницу"\);', r'\1// PlaySpeech("Открываю главную страницу");', text)
    text = re.sub(r'(?m)^([ \t]*)(?://\s*)+PlaySpeech\("Посмотрите видео на моём экране"\);', r'\1// PlaySpeech("Посмотрите видео на моём экране");', text)
    text = re.sub(r'(?m)^([ \t]*)PlaySpeech\("Разрешите пройти"[^;]*\);', r'\1HttpRequestJSON("http://127.0.0.1:8765/speak?text=" + URLEncode("Разрешите пройти"), "", "", "");', text)
    text = re.sub(r'(?m)^([ \t]*)(?://\s*)+PlaySpeech\("Ну, пойду-ка я дальше"[^;]*\);', r'\1// PlaySpeech("Ну, пойду-ка я дальше");', text)

    text = re.sub(
        r'PlaySpeech\("Как же \(R:хорошо\|приятно\) подключиться к любимой зарядке"[\s\S]*?\);',
        'HttpRequestJSON("http://127.0.0.1:8765/speak?text=" + URLEncode("Подключилась к зарядке"), "", "", "");',
        text
    )
    text = re.sub(
        r'PlaySpeech\("Я \(G:отключился\|отключилась\) от зарядки"\);',
        'HttpRequestJSON("http://127.0.0.1:8765/speak?text=" + URLEncode("Отключилась от зарядки"), "", "", "");',
        text
    )
    text = re.sub(
        r'PlaySpeech\("Низкий заряд батареи\. Подключите меня к зарядке"[\s\S]*?\);',
        'HttpRequestJSON("http://127.0.0.1:8765/speak?text=" + URLEncode("Низкий заряд батареи. Пожалуйста, подключите меня к зарядке"), "", "", "");',
        text
    )

    masha_face_block = """	// >>> [MASHA_V3_FACE_START]
	frame("* faceIn")
	{
		activeMode = true;
		subjectMask = 0;
		Wandering(false);
		faceTrigger = true;
		hasFace = true;
		var personName = "";
		var rawPerson = "";
		var g = -1;
		var a = -1;
		var info;
		if (useFaceRecognizer)
		{
			info = GetFaceStatistic(1200, true);
			if (info != null)
			{
				if (info.gender != null) g = info.gender;
				if (info.age != null) a = info.age;
				if (info.person != null && info.person != "" && info.person != "null")
				{
					rawPerson = info.person;
				}
			}
			if (rawPerson == "" && IsFace())
			{
				var p1 = GetPerson();
				if (p1 != null && p1 != "" && p1 != "null")
				{
					sleep(250);
					if (IsFace() && GetPerson() == p1)
					{
						rawPerson = p1;
					}
				}
			}
			if (rawPerson != "")
			{
				var vip = GetVipPerson(rawPerson);
				if (vip != null && vip[0] != null && vip[0] != "" && vip[0] != "null")
				{
					personName = vip[0];
				}
				else if (useMySQL)
				{
					if (mysql_connect())
					{
						if (mysql_query("SELECT `name` FROM persons WHERE `folder`='" + rawPerson + "' LIMIT 1"))
						{
							var row;
							if (row = mysql_fetch_assoc())
							{
								if (row.name != null && row.name != "")
								{
									personName = row.name;
								}
							}
							mysql_free_result();
						}
						mysql_close();
					}
					if (personName == "") personName = rawPerson;
				}
				else
				{
					personName = rawPerson;
				}
			}
		}
		if (personName == null || personName == "null" || personName == "undefined") personName = "";
		var nowMs = GetTickCount();
		if (personName != "" && personName == lastFaceSentName && (nowMs - lastFaceSentTime < 15000))
		{
			return;
		}
		if (personName == "" && lastContinuousVip != "" && (nowMs - lastContinuousVipTime < 15000))
		{
			return;
		}
		lastFaceSentName = personName;
		lastFaceSentTime = nowMs;
		if (personName != "")
		{
			lastContinuousVip = personName;
			lastContinuousVipTime = nowMs;
		}
		print("FaceIn: name=", personName, " gender=", g, " age=", a, "\\n");
		HttpRequestJSON("http://127.0.0.1:8765/face?name=" + URLEncode(personName) + "&gender=" + toString(g) + "&age=" + toString(a), "", "", "");
		return;
	}
	// <<< [MASHA_V3_FACE_END]"""

    masha_active_block = """	// >>> [MASHA_V3_ACTIVE_START]
	frame("* ACTIVE")
	{
		activeMode = true;
		subjectMask = 0;
	}
	// <<< [MASHA_V3_ACTIVE_END]"""

    masha_body_block = """	// >>> [MASHA_V3_BODY_START]
	frame("* NOD")
	{
		print("Nod skipped\\n");
	}

	frame("* ENABLE FACE")
	{
		headLocked = false;
		LockFaceTrackerHead(false);
		presentMode = false;
		FaceTracker(true, true);
	}

	frame("* CENTER HEAD")
	{
		LockFaceTrackerHead(true);
		headLocked = true;
		FaceTracker(false);
		Head(0, 0);
		sleep(800);
		LockFaceTrackerHead(false);
		headLocked = false;
		presentMode = false;
		FaceTracker(true, true);
		print("CenterHead executed\\n");
	}
	// <<< [MASHA_V3_BODY_END]"""

    masha_continuous_face_block = """// >>> [MASHA_V3_CONTINUOUS_FACE_START]
var lastCandidatePerson = "";
var candidateMatches = 0;
var candidateMisses = 0;
var lastContinuousVip = "";
var lastContinuousVipTime = 0;
var lastFaceSentName = "";
var lastFaceSentTime = 0;
var emptyFaceTicks = 0;
var lastFaceAngle = 999;
var bounceCount = 0;
var bounceWindowStart = 0;
var multiFaceLockUntil = 0;

function CheckContinuousFace()
{
	if (!useFaceRecognizer) return;
	var nowMs = GetTickCount();

	if (multiFaceLockUntil > 0 && nowMs >= multiFaceLockUntil)
	{
		multiFaceLockUntil = 0;
		if (!headLocked) LockFaceTrackerHead(false);
	}

	if (!IsFace())
	{
		emptyFaceTicks++;
		if (emptyFaceTicks >= 5)
		{
			lastCandidatePerson = "";
			candidateMatches = 0;
			candidateMisses = 0;
			lastFaceAngle = 999;
			bounceCount = 0;
			if (lastContinuousVip != "")
			{
				lastContinuousVip = "";
			}
		}
		return;
	}

	emptyFaceTicks = 0;
	hasFace = true;

	var curAngle = GetFaceAngle();
	var curPerson = GetPerson();
	var jumped = false;
	if (lastFaceAngle != 999 && ((curAngle - lastFaceAngle > 18) || (lastFaceAngle - curAngle > 18)))
	{
		jumped = true;
	}
	if (curPerson != null && curPerson != "" && curPerson != "null" && lastCandidatePerson != "" && curPerson != lastCandidatePerson)
	{
		jumped = true;
	}
	lastFaceAngle = curAngle;

	if (jumped)
	{
		if (bounceWindowStart == 0 || (nowMs - bounceWindowStart > 8000))
		{
			bounceWindowStart = nowMs;
			bounceCount = 1;
		}
		else
		{
			bounceCount++;
		}
		if (bounceCount >= 2)
		{
			multiFaceLockUntil = nowMs + 12000;
			bounceCount = 0;
			if (!headLocked) LockFaceTrackerHead(true);
		}
	}

	if (curPerson != null && curPerson != "" && curPerson != "null")
	{
		if (curPerson == lastCandidatePerson)
		{
			candidateMatches++;
			candidateMisses = 0;
		}
		else
		{
			lastCandidatePerson = curPerson;
			candidateMatches = 1;
			candidateMisses = 0;
		}

		if (candidateMatches >= 2)
		{
			var pName = curPerson;
			var vip = GetVipPerson(curPerson);
			if (vip != null && vip[0] != null && vip[0] != "" && vip[0] != "null")
			{
				pName = vip[0];
			}
			else if (useMySQL)
			{
				if (mysql_connect())
				{
					if (mysql_query("SELECT `name` FROM persons WHERE `folder`='" + curPerson + "' LIMIT 1"))
					{
						var row;
						if (row = mysql_fetch_assoc())
						{
							if (row.name != null && row.name != "")
							{
								pName = row.name;
							}
						}
						mysql_free_result();
					}
					mysql_close();
				}
			}

			if (pName != lastContinuousVip || (nowMs - lastContinuousVipTime > 120000))
			{
				lastContinuousVip = pName;
				lastContinuousVipTime = nowMs;
				if (pName == lastFaceSentName && (nowMs - lastFaceSentTime < 15000))
				{
					return;
				}
				lastFaceSentName = pName;
				lastFaceSentTime = nowMs;
				print("ContinuousFace: Verified VIP detected: ", pName, "\\n");
				HttpRequestJSON("http://127.0.0.1:8765/face?name=" + URLEncode(pName), "", "", "");
			}
		}
	}
	else
	{
		if (lastCandidatePerson != "")
		{
			candidateMisses++;
			if (candidateMisses > 2)
			{
				lastCandidatePerson = "";
				candidateMatches = 0;
				candidateMisses = 0;
			}
		}
	}
}

function ReportBatteryTelemetry()
{
	DutyMode(false);
	var b = GetBattery();
	var chg = IsChargeConnected() ? 1 : 0;
	HttpRequestJSON("http://127.0.0.1:8765/telemetry?battery=" + toString(b) + "&charging=" + toString(chg), "", "", "");
}
// <<< [MASHA_V3_CONTINUOUS_FACE_END]"""

    marker_pattern = r'\t*// >>> \[MASHA_V3_FACE_START\][\s\S]*?// <<< \[MASHA_V3_FACE_END\]'
    if re.search(marker_pattern, text):
        text = re.sub(marker_pattern, lambda _: masha_face_block, text)
    else:
        frame_match = re.search(r'frame\("\*\s+faceIn"\)', text)
        if not frame_match:
            print("  [!] frame('* faceIn') не найден в cheboksary.i")
            return text

        start_idx = frame_match.start()
        open_brace_idx = text.find('{', start_idx)
        if open_brace_idx == -1:
            print("  [!] Открывающая скобка после frame('* faceIn') не найдена")
            return text

        depth = 0
        end_idx = -1
        for i in range(open_brace_idx, len(text)):
            if text[i] == '{':
                depth += 1
            elif text[i] == '}':
                depth -= 1
                if depth == 0:
                    end_idx = i + 1
                    break

        if end_idx == -1:
            print("  [!] Закрывающая скобка блока frame('* faceIn') не найдена!")
            return text

        text = text[:start_idx] + masha_face_block.lstrip() + text[end_idx:]

    marker_active = r'\t*// >>> \[MASHA_V3_ACTIVE_START\][\s\S]*?// <<< \[MASHA_V3_ACTIVE_END\]'
    if re.search(marker_active, text):
        text = re.sub(marker_active, lambda _: masha_active_block, text)
    else:
        text = re.sub(r'(?m)^\s*frame\("\*\s+ACTIVE"\)\s*\{[\s\S]*?\}', lambda _: masha_active_block.strip(), text)

    marker_cont = r'\t*// >>> \[MASHA_V3_CONTINUOUS_FACE_START\][\s\S]*?// <<< \[MASHA_V3_CONTINUOUS_FACE_END\]'
    if re.search(marker_cont, text):
        text = re.sub(marker_cont, lambda _: masha_continuous_face_block, text)
    elif "var chargeFilter" in text:
        text = text.replace("var chargeFilter", masha_continuous_face_block + "\n\nvar chargeFilter", 1)
    else:
        text = text + "\n\n" + masha_continuous_face_block

    if "SetTimer('CheckContinuousFace();'" not in text and 'SetTimer("CheckContinuousFace();"' not in text:
        if "SetTimer('CheckCharge();', 200);" in text:
            text = text.replace(
                "SetTimer('CheckCharge();', 200);",
                "SetTimer('CheckCharge();', 200);\nSetTimer('CheckContinuousFace();', 1000);",
                1
            )

    if "SetTimer('ReportBatteryTelemetry();'" not in text and 'SetTimer("ReportBatteryTelemetry();"' not in text:
        if "SetTimer('CheckContinuousFace();', 1000);" in text:
            text = text.replace(
                "SetTimer('CheckContinuousFace();', 1000);",
                "SetTimer('CheckContinuousFace();', 1000);\nSetTimer('ReportBatteryTelemetry();', 15000);\nReportBatteryTelemetry();",
                1
            )

    text = text.replace("GetTickCount() - batteryCheckTime > 60000)", "GetTickCount() - batteryCheckTime > 600000)")
    text = text.replace("if (bat>=0 && bat<25)", "if (bat>=1 && bat<25)")

    startup_old_pattern = (
        r'FaceTracker\(true,\s*true\);[^\r\n]*\r?\n'
        r'if\s*\(useFaceRecognizer\)\s*FaceRecognizer\(true\);\r?\n'
        r'(?://[^\r\n]*\r?\n)*'
        r'LockFaceTrackerHead\(false\);[^\r\n]*\r?\n+'
        r'SetBrowserURL\([\'"]index\.php[\'"]\);\r?\n+'
        r'(?://[^\r\n]*\r?\n)*'
        r'Head\(10\s*,\s*10\);\r?\n'
        r'sleep\(100\);\r?\n'
        r'Head\(0\s*,\s*0\);\r?\n'
        r'sleep\(1000\);'
    )
    startup_new_block = (
        "LockFaceTrackerHead(true);\n"
        "headLocked = true;\n"
        "Head(0, 0);\n"
        "sleep(800);\n"
        "LockFaceTrackerHead(false);\n"
        "headLocked = false;\n"
        "FaceTracker(true, true);\n"
        "if (useFaceRecognizer) FaceRecognizer(true);\n"
        "SetBrowserURL('index.php');"
    )
    if re.search(startup_old_pattern, text):
        text = re.sub(startup_old_pattern, lambda _: startup_new_block, text, count=1)

    masha_faceout_block = """	// >>> [MASHA_V3_FACEOUT_START]
	frame("* faceOut")
	{
		hasFace = false;
		lastCandidatePerson = "";
		candidateMatches = 0;
		candidateMisses = 0;
		lastContinuousVip = "";
		emptyFaceTicks = 0;
		lastFaceAngle = 999;
		bounceCount = 0;
		bounceWindowStart = 0;
		multiFaceLockUntil = 0;
		if (!headLocked) LockFaceTrackerHead(false);
		print("FaceOut: face lost\\n");
		HttpRequestJSON("http://127.0.0.1:8765/face/out", "", "", "");
	}
	// <<< [MASHA_V3_FACEOUT_END]"""

    marker_faceout = r'\t*// >>> \[MASHA_V3_FACEOUT_START\][\s\S]*?// <<< \[MASHA_V3_FACEOUT_END\]'
    if re.search(marker_faceout, text):
        text = re.sub(marker_faceout, lambda _: masha_faceout_block, text)
    else:
        text = re.sub(r'(?m)^[ \t]*frame\("\*\s+faceOut"\)\s*\{[^}]*\}', lambda _: masha_faceout_block.rstrip(), text, count=1)

    masha_mute_block = """	// >>> [MASHA_V3_MUTE_START]
	frame("* SPEECH OFF")
	{
		speechEnable = false;
		print("SpeechOff -> mute=1\\n");
		HttpRequestJSON("http://127.0.0.1:8765/mute?state=1", "", "", "");
	}

	frame("* SPEECH ON")
	{
		speechEnable = true;
		print("SpeechOn -> mute=0\\n");
		HttpRequestJSON("http://127.0.0.1:8765/mute?state=0", "", "", "");
	}
	// <<< [MASHA_V3_MUTE_END]"""

    marker_mute = r'\t*// >>> \[MASHA_V3_MUTE_START\][\s\S]*?// <<< \[MASHA_V3_MUTE_END\]'
    if re.search(marker_mute, text):
        text = re.sub(marker_mute, lambda _: masha_mute_block, text)
    else:
        text = re.sub(
            r'(?m)^[ \t]*frame\("\*\s+SPEECH\s+OFF"\)\s*\{[^}]*\}\s*frame\("\*\s+SPEECH\s+ON"\)\s*\{[^}]*\}',
            lambda _: masha_mute_block.rstrip(),
            text,
            count=1,
        )

    text = re.sub(r'(?:\r?\n)*[ \t]*// >>> \[MASHA_V3_BODY_START\][\s\S]*?// <<< \[MASHA_V3_BODY_END\]', '', text)
    text = text.rstrip() + "\n"
    if "// <<< [MASHA_V3_MUTE_END]" in text:
        text = text.replace("// <<< [MASHA_V3_MUTE_END]", "// <<< [MASHA_V3_MUTE_END]\n\n" + masha_body_block, 1)
    elif "// <<< [MASHA_V3_FACEOUT_END]" in text:
        text = text.replace("// <<< [MASHA_V3_FACEOUT_END]", "// <<< [MASHA_V3_FACEOUT_END]\n\n" + masha_body_block, 1)
    else:
        text = text.rstrip() + "\n\n" + masha_body_block + "\n"

    return text

def restart_kiosk_browser():
    import shutil
    chrome_paths = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
        Path(r"C:\Users") / os.environ.get("USERNAME", "") / "AppData" / "Local" / "Google" / "Chrome" / "Application" / "chrome.exe"
    ]
    which_chrome = shutil.which("chrome")
    if which_chrome:
        chrome_paths.insert(0, Path(which_chrome))

    chrome_exe = next((p for p in chrome_paths if p.exists()), None)
    if not chrome_exe:
        print("  [-] chrome.exe не найден по стандартным путям.")
        return

    print("  [*] Перезапуск киоска (Google Chrome)...")
    run_cmd(["taskkill", "/f", "/im", "chrome.exe"])
    import time
    time.sleep(1.0)
    kiosk_args = [
        str(chrome_exe),
        "--kiosk",
        "--disable-session-crashed-bubble",
        "--noerrdialogs",
        "--no-first-run",
        "--autoplay-policy=no-user-gesture-required",
        "--ignore-certificate-errors",
        "--allow-running-insecure-content",
        "--disable-infobars",
        "--always-authorize-plugins",
        "--disable-translate",
        "--disable-pinch",
        "--overscroll-history-navigation=0",
        "https://cheboksary/index.php"
    ]
    try:
        DETACHED = 0x00000008 | 0x00000200
        subprocess.Popen(kiosk_args, creationflags=DETACHED, close_fds=True)
        print("  + Киоск Chrome успешно перезапущен на странице https://cheboksary/index.php")
    except Exception as e:
        print(f"  [-] Ошибка запуска Chrome: {e}")

def main():
    print("=" * 70)
    print("   МАША V3/V4: НАСТРОЙКА КИОСКА, ОТКЛЮЧЕНИЕ СТАРОГО ГОЛОСА И ПЛАШКИ")
    print("=" * 70)

    print("[1/7] Проверка и закрытие старых фоновых процессов...")
    run_cmd(["taskkill", "/f", "/im", "SRServer.exe"])
    run_cmd(["taskkill", "/f", "/im", "mimic.exe"])
    import time
    time.sleep(0.5)
    print("  + Процессы SRServer и mimic проверены.")

    dynrobot_candidates = [
        Path(r"C:\dynrobot"),
        Path(r"C:\DynRobot"),
        Path(r"D:\dynrobot"),
        Path(r"D:\DynRobot"),
        Path(r"C:\Robot\DynRobot"),
        Path(r"D:\Robot\DynRobot"),
        Path(r"C:\Robot"),
        Path(__file__).resolve().parent.parent / "DynRobot",
        Path(__file__).resolve().parent.parent / "Masha_Data_Export" / "DynRobot"
    ]
    raw_dyn_dirs = [cand for cand in dynrobot_candidates if cand.exists()]
    if not raw_dyn_dirs:
        for drive_root in [Path("C:/"), Path("D:/")]:
            if drive_root.exists():
                try:
                    for sub in drive_root.iterdir():
                        if sub.is_dir() and (sub / "dynrobot.exe").exists():
                            raw_dyn_dirs.append(sub)
                except Exception:
                    pass

    dynrobot_dirs = []
    seen_dyn_dirs = set()
    for cand in raw_dyn_dirs:
        try:
            norm = str(cand.resolve()).lower()
        except Exception:
            norm = str(cand).lower()
        if norm not in seen_dyn_dirs:
            seen_dyn_dirs.add(norm)
            dynrobot_dirs.append(cand)

    print("\n[2/7] Отключение плашки 'Распознавание выключено'...")
    if dynrobot_dirs:
        for dynrobot_dir in dynrobot_dirs:
            sr_exe = dynrobot_dir / "SRServer.exe"
            sr_bak = dynrobot_dir / "SRServer.exe.bak"
            if sr_exe.exists():
                try:
                    if sr_bak.exists():
                        sr_bak.unlink()
                    sr_exe.rename(sr_bak)
                    print(f"  + {sr_exe} переименован в .bak (плашка больше не появится).")
                except Exception as e:
                    print(f"  [-] Не удалось переименовать SRServer.exe: {e}")
            elif sr_bak.exists():
                print(f"  + SRServer.exe в {dynrobot_dir.name} уже обезврежен (.bak).")
    else:
        print("  [-] Каталог DynRobot не найден, пропускаем SRServer.exe.")

    print("\n[3/7] Настройка параметров config.txt...")
    if dynrobot_dirs:
        for dynrobot_dir in dynrobot_dirs:
            cfg_file = dynrobot_dir / "config.txt"
            if not cfg_file.exists():
                continue
            backup_file(cfg_file)
            try:
                try:
                    with open(cfg_file, "r", encoding="cp1251") as f:
                        content = f.read()
                    encoding_used = "cp1251"
                except Exception:
                    with open(cfg_file, "r", encoding="utf-8", errors="replace") as f:
                        content = f.read()
                    encoding_used = "utf-8"

                content = re.sub(r'(?m)^(?!\s*;)\s*RU_LANGUAGE_DRIVER\s*=.*', 'RU_LANGUAGE_DRIVER = NONE', content)
                content = re.sub(r'(?m)^(?!\s*;)\s*SPEECH_RECOGNIZE_DRIVER\s*=.*', 'SPEECH_RECOGNIZE_DRIVER = NONE', content)
                content = re.sub(r'(?m)^(?!\s*;)\s*ALTERNATIVE_SPEECH_RECOGNIZE_DRIVER\s*=.*', 'ALTERNATIVE_SPEECH_RECOGNIZE_DRIVER = NONE', content)
                content = re.sub(r'(?m)^(?!\s*;)\s*SR_SERVER_COMMAND\s*=.*', ';SR_SERVER_COMMAND = SRServer.exe', content)
                content = re.sub(r'(?m)^(?!\s*;)\s*FACE_RECOGNIZER_USE\s*=.*', 'FACE_RECOGNIZER_USE = 1', content)
                content = re.sub(r'(?m)^(?!\s*;)\s*VA_FACE_RECOGNIZER_CONFIDENCE\s*=.*', 'VA_FACE_RECOGNIZER_CONFIDENCE = 0.72', content)
                content = re.sub(r'(?m)^(?!\s*;)\s*VA_MIN_DETECT_CONFIDENCE\s*=.*', 'VA_MIN_DETECT_CONFIDENCE = 0.50', content)
                content = re.sub(r'(?m)^(?!\s*;)\s*FACE_OUT_PERIOD\s*=.*', 'FACE_OUT_PERIOD = 2000', content)
                content = re.sub(r'https?://(?:cheboksary|127\.0\.0\.1|localhost)/index2\.html', 'https://cheboksary/index.php', content)

                with open(cfg_file, "w", encoding=encoding_used) as f:
                    f.write(content)
                print(f"  + config.txt в {dynrobot_dir.name} успешно обновлен (старый голос отключен, порог лиц = 0.72).")

                target_facedb = dynrobot_dir / "FaceDB"
                if target_facedb.exists():
                    putin_dir = target_facedb / "Путин"
                    if not putin_dir.exists():
                        src_candidates = [
                            Path(__file__).resolve().parent / "FaceDB" / "Путин",
                            Path(__file__).resolve().parent.parent / "DynRobot" / "FaceDB" / "Путин",
                            Path(__file__).resolve().parent.parent / "Masha_Data_Export" / "DynRobot" / "FaceDB" / "Путин",
                            Path(__file__).resolve().parent.parent / "DynRobot" / "FaceDB" / "Путин"
                        ]
                        for sc in src_candidates:
                            if sc.exists():
                                import shutil
                                shutil.copytree(str(sc), str(putin_dir))
                                print(f"  + Восстановлен профиль VIP в FaceDB: {putin_dir}")
                                break
                    else:
                        print(f"  + FaceDB профиль VIP (Путин) проверен: {putin_dir}")
            except Exception as e:
                print(f"  [-] Ошибка при редактировании config.txt: {e}")
    else:
        print("  [-] config.txt не найден.")

    print("\n[4/7] Настройка соосности сенсорного киоска (dynrobot.js)...")
    js_candidates = [
        Path(r"C:\WebServers\home\cheboksary\www\dynrobot.js"),
        Path(r"C:\Denwer\WebServers\home\cheboksary\www\dynrobot.js"),
        Path(r"C:\Denwer\home\cheboksary\www\dynrobot.js"),
        Path(r"C:\dynrobot\www\dynrobot.js"),
        Path(r"C:\DynRobot\www\dynrobot.js"),
        Path(r"D:\WebServers\home\cheboksary\www\dynrobot.js"),
        Path(r"D:\Denwer\WebServers\home\cheboksary\www\dynrobot.js"),
        Path(r"D:\Denwer\home\cheboksary\www\dynrobot.js"),
        Path(r"D:\dynrobot\www\dynrobot.js"),
        Path(r"D:\DynRobot\www\dynrobot.js"),
        Path(r"Z:\home\cheboksary\www\dynrobot.js"),
        Path(__file__).resolve().parent.parent / "Masha_Data_Export" / "home" / "cheboksary" / "www" / "dynrobot.js",
        Path(__file__).resolve().parent.parent / "Masha_Data_Export" / "WebServers" / "home" / "cheboksary" / "www" / "dynrobot.js"
    ]
    for dynrobot_dir in dynrobot_dirs:
        js_candidates.extend([
            dynrobot_dir / "www" / "dynrobot.js",
            dynrobot_dir / "html" / "dynrobot.js"
        ])

    patched_js_count = 0
    seen_js_paths = set()
    for js_path in js_candidates:
        try:
            abs_p = str(js_path.resolve()).lower() if js_path.exists() else str(js_path).lower()
        except Exception:
            abs_p = str(js_path).lower()
        if abs_p in seen_js_paths:
            continue
        seen_js_paths.add(abs_p)

        if js_path.exists():
            try:
                backup_file(js_path)
                try:
                    with open(js_path, "r", encoding="cp1251") as f:
                        js_text = f.read()
                    encoding_used = "cp1251"
                except Exception:
                    with open(js_path, "r", encoding="utf-8", errors="replace") as f:
                        js_text = f.read()
                    encoding_used = "utf-8"

                patched_js = patch_dynrobot_js_content(js_text)

                if patched_js.count("{") != patched_js.count("}") or patched_js.count("(") != patched_js.count(")"):
                    raise ValueError(f"Дисбаланс скобок в {js_path}: {{ {patched_js.count('{')}!={patched_js.count('}')} }} или ( {patched_js.count('(')}!={patched_js.count(')')} )")

                with open(js_path, "w", encoding=encoding_used) as f:
                    f.write(patched_js)
                print(f"  + dynrobot.js успешно пропатчен (идемпотентно, с валидацией): {js_path}")
                patched_js_count += 1
            except Exception as e:
                print(f"  [-] Ошибка патча {js_path}: {e}")

    if patched_js_count == 0:
        print("  [i] dynrobot.js не найден по стандартным путям.")

    print("\n[5/7] Настройка скрипта cheboksary.i (распознавание лиц)...")
    patched_i_count = 0
    if dynrobot_dirs:
        for dynrobot_dir in dynrobot_dirs:
            script_file = dynrobot_dir / "scripts" / "cheboksary.i"
            if not script_file.exists():
                continue
            try:
                backup_file(script_file)
                try:
                    with open(script_file, "r", encoding="cp1251") as f:
                        script_text = f.read()
                    encoding_used = "cp1251"
                except Exception:
                    with open(script_file, "r", encoding="utf-8", errors="replace") as f:
                        script_text = f.read()
                    encoding_used = "utf-8"

                patched_script = patch_cheboksary_i_content(script_text)

                depth = code_brace_depth(patched_script)
                if depth != 0:
                    raise ValueError(f"Дисбаланс блоков iScript в {script_file}: глубина={depth}")

                with open(script_file, "w", encoding=encoding_used) as f:
                    f.write(patched_script)
                print(f"  + cheboksary.i в {dynrobot_dir.name} успешно слинкован со шлюзом Маши (Dwell 2.2с, activeMode, * NOD).")
                patched_i_count += 1
            except Exception as e:
                print(f"  [-] Ошибка патча {script_file}: {e}")
    if patched_i_count == 0:
        print("  [-] cheboksary.i не найден.")

    print("\n[6/7] Очистка желтой плашки 'Распознавание выключено' в index2.html...")
    clean_index2_html = """<!DOCTYPE html>
<html>
<head>
    <meta charset="windows-1251">
    <title>ЧКИ РУК Киоск</title>
    <style>
        * { box-sizing: border-box; }
        html, body {
            padding: 0;
            margin: 0;
            width: 100%;
            height: 100%;
            overflow: hidden;
            background: #ffffff;
        }
        iframe {
            width: 100%;
            height: 100%;
            border: none;
            display: block;
        }
        .rec, #rec, #status, #text {
            display: none !important;
            visibility: hidden !important;
            height: 0 !important;
            width: 0 !important;
            opacity: 0 !important;
            pointer-events: none !important;
        }
    </style>
</head>
<body>
    <iframe src="index.php" allow="autoplay; camera; microphone"></iframe>
</body>
</html>"""
    html_candidates = [
        Path(r"C:\WebServers\home\cheboksary\www\index2.html"),
        Path(r"C:\Denwer\WebServers\home\cheboksary\www\index2.html"),
        Path(r"C:\Denwer\home\cheboksary\www\index2.html"),
        Path(r"D:\WebServers\home\cheboksary\www\index2.html"),
        Path(r"D:\Denwer\WebServers\home\cheboksary\www\index2.html"),
        Path(r"D:\Denwer\home\cheboksary\www\index2.html"),
        Path(r"Z:\home\cheboksary\www\index2.html"),
        Path(r"C:\WebServers\Masha_Data_Export\home\cheboksary\www\index2.html"),
        Path(r"C:\WebServers\Masha_Data_Export\WebServers\home\cheboksary\www\index2.html"),
        Path(__file__).resolve().parent.parent / "Masha_Data_Export" / "home" / "cheboksary" / "www" / "index2.html"
    ]
    patched_html_count = 0
    seen_html_paths = set()
    for h_path in html_candidates:
        try:
            abs_h = str(h_path.resolve()).lower() if h_path.exists() else str(h_path).lower()
        except Exception:
            abs_h = str(h_path).lower()
        if abs_h in seen_html_paths:
            continue
        seen_html_paths.add(abs_h)
        if h_path.exists():
            try:
                backup_file(h_path)
                with open(h_path, "w", encoding="cp1251") as f:
                    f.write(clean_index2_html)
                print(f"  + index2.html очищен от плашки: {h_path}")
                patched_html_count += 1
            except Exception as e:
                print(f"  [-] Ошибка очистки {h_path}: {e}")

    if "--no-restart-chrome" in sys.argv:
        print("\n[7/7] Перезапуск Chrome пропущен (--no-restart-chrome).")
    else:
        print("\n[7/7] Перезапуск сенсорного киоска Chrome...")
        restart_kiosk_browser()

    print("\n" + "=" * 70)
    print("  [ГОТОВО] Все компоненты киоска, лиц и звуков настроены корректно!")
    print("=" * 70)

if __name__ == "__main__":
    main()
