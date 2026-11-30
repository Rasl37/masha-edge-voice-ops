import threading
import urllib.request
import urllib.parse

DYNROBOT_URL = "http://127.0.0.1:5000/command"

def send_command(cmd: str, timeout: float = 0.6) -> bool:
    try:
        quoted = urllib.parse.quote(cmd, encoding="cp1251", errors="replace")
        url = f"{DYNROBOT_URL}?cmd={quoted}"
        req = urllib.request.Request(url, headers={"User-Agent": "MashaV3-Core"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False

def send_command_async(cmd: str, timeout: float = 0.6):
    threading.Thread(target=send_command, args=(cmd, timeout), daemon=True).start()

def lock_head():
    send_command("* LOCK HEAD")

def enable_face_tracking():
    send_command("* UNLOCK HEAD")
    send_command("* ENABLE FACE")

def nod_async():
    send_command_async("* NOD")

def center_head():
    send_command_async("* CENTER HEAD")
