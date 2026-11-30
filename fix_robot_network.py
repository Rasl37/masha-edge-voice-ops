import ctypes
import json
import socket
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import brain_llm


def _run_ps(ps_script: str) -> tuple[int, str, str]:
    full = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n" + ps_script
    res = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", full],
        capture_output=True,
        timeout=25,
    )
    out = res.stdout.decode("utf-8", errors="replace").strip()
    err = res.stderr.decode("utf-8", errors="replace").strip()
    return res.returncode, out, err


def _run_cmd(cmd_args: list[str]) -> tuple[int, str]:
    res = subprocess.run(cmd_args, capture_output=True, timeout=15)
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            txt = (res.stdout + res.stderr).decode(enc)
            return res.returncode, txt.strip()
        except Exception:
            continue
    return res.returncode, ""


def _is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _collect_network_state() -> dict:
    ps = r"""
$adapters = @(Get-NetAdapter -ErrorAction SilentlyContinue | Select-Object Name,InterfaceAlias,InterfaceDescription,Status,LinkSpeed,ifIndex)
$ips = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object InterfaceIndex,InterfaceAlias,IPAddress,PrefixLength)
$routes = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | Select-Object InterfaceIndex,InterfaceAlias,NextHop,RouteMetric)
$ifaces = @(Get-NetIPInterface -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object InterfaceIndex,InterfaceAlias,InterfaceMetric,Dhcp)
$dns = @(Get-DnsClientServerAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object InterfaceIndex,InterfaceAlias,ServerAddresses)
@{
    adapters = $adapters
    ips = $ips
    routes = $routes
    ifaces = $ifaces
    dns = $dns
} | ConvertTo-Json -Depth 5 -Compress
"""
    rc, out, err = _run_ps(ps)
    if rc != 0 or not out:
        raise RuntimeError(f"Не удалось прочитать сетевую конфигурацию Windows: {err or out}")
    data = json.loads(out)
    for key in ("adapters", "ips", "routes", "ifaces", "dns"):
        val = data.get(key)
        if val is None:
            data[key] = []
        elif isinstance(val, dict):
            data[key] = [val]
    return data


def _find_wifi_ifindices(state: dict, wlan_name: str = "") -> list[dict]:
    found = []
    for ad in state.get("adapters", []):
        alias = str(ad.get("InterfaceAlias") or ad.get("Name") or "")
        desc = str(ad.get("InterfaceDescription") or "")
        low_all = f"{alias} {desc}".lower()
        if any(x in low_all for x in ("radmin", "virtual", "loopback", "bluetooth", "vmware", "hyper-v", "vbox", "tap-")):
            continue
        is_wlan_match = bool(wlan_name and alias.lower() == wlan_name.lower())
        is_wifi_kw = any(k in low_all for k in ("беспровод", "wi-fi", "wifi", "wlan", "wireless", "mercusys", "802.11"))
        if is_wlan_match or is_wifi_kw:
            found.append(ad)
    return found


def _active_wlan_name() -> str:
    rc, txt = _run_cmd(["netsh", "wlan", "show", "interfaces"])
    if rc != 0 or not txt:
        return ""
    for line in txt.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            kl = k.strip().lower()
            if kl in ("имя", "name") and v.strip():
                return v.strip()
    return ""


def _can_resolve_sber() -> bool:
    for host in ("ngw.devices.sberbank.ru", "gigachat.devices.sberbank.ru"):
        try:
            socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except Exception:
            return False
    return True


def _tcp_reachable(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def _print_state_summary(title: str, state: dict):
    print(f"\n=== {title} ===")
    ip_by_idx = {}
    for row in state.get("ips", []):
        ip_by_idx.setdefault(row.get("InterfaceIndex"), []).append(f"{row.get('IPAddress')}/{row.get('PrefixLength')}")
    route_by_idx = {}
    for row in state.get("routes", []):
        route_by_idx.setdefault(row.get("InterfaceIndex"), []).append(f"{row.get('NextHop')} (metric {row.get('RouteMetric')})")
    metric_by_idx = {row.get("InterfaceIndex"): row.get("InterfaceMetric") for row in state.get("ifaces", [])}
    dns_by_idx = {}
    for row in state.get("dns", []):
        srvs = row.get("ServerAddresses") or []
        if isinstance(srvs, str):
            srvs = [srvs]
        dns_by_idx[row.get("InterfaceIndex")] = srvs

    for ad in state.get("adapters", []):
        idx = ad.get("ifIndex")
        alias = ad.get("InterfaceAlias") or ad.get("Name")
        status = ad.get("Status")
        speed = ad.get("LinkSpeed")
        ips_str = ", ".join(ip_by_idx.get(idx, [])) or "-"
        gw_str = ", ".join(route_by_idx.get(idx, [])) or "-"
        dns_str = ", ".join(dns_by_idx.get(idx, [])) or "auto"
        ifm = metric_by_idx.get(idx, "-")
        print(f"  [{idx}] {alias} | {status} {speed} | IP={ips_str} | GW={gw_str} | DNS={dns_str} | Metric={ifm}")


def apply_robot_network_fixes() -> int:
    if not _is_admin():
        print("[!] ОШИБКА: для изменения сетевых настроек требуются права Администратора!")
        print("    Запустите fix_robot_network.bat от имени Администратора.")
        return 1

    state = _collect_network_state()
    _print_state_summary("СОСТОЯНИЕ СЕТИ ДО ИСПРАВЛЕНИЯ", state)

    dyn_ifaces = {}
    for row in state.get("ips", []):
        if str(row.get("IPAddress") or "").strip() == "11.0.0.2":
            dyn_ifaces[int(row["InterfaceIndex"])] = str(row.get("InterfaceAlias") or "")

    bogus_dns_ifaces = {}
    for row in state.get("dns", []):
        srvs = row.get("ServerAddresses") or []
        if isinstance(srvs, str):
            srvs = [srvs]
        if any(str(s).strip() == "11.0.0.1" for s in srvs):
            bogus_dns_ifaces[int(row["InterfaceIndex"])] = str(row.get("InterfaceAlias") or "")

    bogus_gw_ifaces = {}
    for row in state.get("routes", []):
        if str(row.get("NextHop") or "").strip() == "11.0.0.1":
            bogus_gw_ifaces[int(row["InterfaceIndex"])] = str(row.get("InterfaceAlias") or "")

    print("\n[1/3] Исправление адаптера DynPult (сохранение 11.0.0.2/24, удаление ложного шлюза/DNS 11.0.0.1)...")
    if not dyn_ifaces and not bogus_dns_ifaces and not bogus_gw_ifaces:
        print("  [i] Интерфейсы со шлюзом/DNS 11.0.0.1 не обнаружены (уже чисто).")
    else:
        for idx, alias in dyn_ifaces.items():
            _run_cmd(["netsh", "interface", "ipv4", "set", "address", f"name={alias}", "static", "11.0.0.2", "255.255.255.0", "none"])
            _run_ps(
                f"Remove-NetRoute -InterfaceIndex {idx} -DestinationPrefix '0.0.0.0/0' -Confirm:$false -ErrorAction SilentlyContinue; "
                f"Set-NetIPInterface -InterfaceIndex {idx} -InterfaceMetric 500 -ErrorAction SilentlyContinue"
            )
            print(f"  + [{idx}] {alias}: IP 11.0.0.2/24 сохранён для DynPult, шлюз 0.0.0.0/0 удалён, метрика=500.")

        for idx, alias in bogus_gw_ifaces.items():
            if idx not in dyn_ifaces:
                _run_ps(f"Remove-NetRoute -InterfaceIndex {idx} -DestinationPrefix '0.0.0.0/0' -Confirm:$false -ErrorAction SilentlyContinue")
                print(f"  + [{idx}] {alias}: удалён паразитный маршрут 0.0.0.0/0 -> 11.0.0.1.")

        for idx, alias in bogus_dns_ifaces.items():
            _run_ps(f"Set-DnsClientServerAddress -InterfaceIndex {idx} -ResetServerAddresses -ErrorAction SilentlyContinue")
            _run_cmd(["netsh", "interface", "ipv4", "delete", "dnsservers", f"name={alias}", "all"])
            print(f"  + [{idx}] {alias}: удалён паразитный DNS 11.0.0.1.")

        if dyn_ifaces:
            post_chk = _collect_network_state()
            for idx, alias in dyn_ifaces.items():
                has_11 = any(
                    int(r.get("InterfaceIndex", -1)) == idx and str(r.get("IPAddress") or "").strip() == "11.0.0.2"
                    for r in post_chk.get("ips", [])
                )
                if not has_11:
                    _run_cmd(["netsh", "interface", "ipv4", "set", "address", f"name={alias}", "static", "11.0.0.2", "255.255.255.0", "none"])
                    print(f"  [!] Переустановлен DynPult IP 11.0.0.2/24 на [{idx}] {alias}.")

    print("\n[2/3] Настройка Wi-Fi адаптера для роуминга и автоматического DNS...")
    wlan_name = _active_wlan_name()
    wifi_adapters = _find_wifi_ifindices(state, wlan_name=wlan_name)
    if not wifi_adapters:
        print("  [!] Беспроводной адаптер Wi-Fi не найден.")
    else:
        up_wifi = [w for w in wifi_adapters if str(w.get("Status") or "").lower() == "up"] or wifi_adapters
        for w in up_wifi:
            w_idx = int(w["ifIndex"])
            w_alias = str(w.get("InterfaceAlias") or w.get("Name") or "")
            _run_ps(
                f"Set-DnsClientServerAddress -InterfaceIndex {w_idx} -ResetServerAddresses -ErrorAction SilentlyContinue; "
                f"Set-NetIPInterface -InterfaceIndex {w_idx} -InterfaceMetric 10 -ErrorAction SilentlyContinue"
            )
            print(f"  + [{w_idx}] {w_alias}: DNS переключён на автоматический (DHCP), приоритет метрики=10.")

        _run_cmd(["ipconfig", "/flushdns"])
        if not _can_resolve_sber():
            if _tcp_reachable("77.88.8.8", 53, timeout=2.0):
                for w in up_wifi:
                    w_idx = int(w["ifIndex"])
                    w_alias = str(w.get("InterfaceAlias") or w.get("Name") or "")
                    _run_ps(
                        f"Set-DnsClientServerAddress -InterfaceIndex {w_idx} "
                        f"-ServerAddresses ('77.88.8.8','8.8.8.8') -ErrorAction SilentlyContinue"
                    )
                    print(f"  + [{w_idx}] {w_alias}: DNS роутера не ответил, включён резерв 77.88.8.8 / 8.8.8.8.")
                _run_cmd(["ipconfig", "/flushdns"])

    after_state = _collect_network_state()
    _print_state_summary("СОСТОЯНИЕ СЕТИ ПОСЛЕ ИСПРАВЛЕНИЯ", after_state)
    return 0


def main() -> int:
    apply_mode = ("--apply" in sys.argv) and ("--dry-run" not in sys.argv)
    print("=" * 68)
    print("  ДИАГНОСТИКА И НАСТРОЙКА СЕТИ РОБОТА МАША V4.0.0 (ЧКИ РУК)")
    print("=" * 68)

    if apply_mode:
        rc = apply_robot_network_fixes()
        if rc != 0:
            return rc
    else:
        print("[Режим --dry-run] Сетевые настройки Windows не изменяются (только проверка).")
        try:
            state = _collect_network_state()
            _print_state_summary("ТЕКУЩАЯ КОНФИГУРАЦИЯ СЕТИ", state)
        except Exception as e:
            print(f"[!] Предупреждение чтения адаптеров: {e}")

    print("\n[3/3] Проверка доступности шлюзов DeepSeek и Сбер GigaChat...")
    diag = brain_llm.diagnose_gigachat_connection()
    ds_bal = ", ".join(f"{b.get('total_balance')} {b.get('currency')}" for b in (diag.get("deepseek_balance") or [])) or "-"
    print(f"  • DeepSeek (api.deepseek.com:443): tcp={diag['deepseek_tcp_ok']} | ok={diag['deepseek_ok']} ({diag['deepseek_ms']} мс) | баланс={ds_bal} | IPs={diag['deepseek_ips']}")
    if diag["deepseek_error"]:
        print(f"    Ошибка DeepSeek: {diag['deepseek_error']}")

    print(f"  • Sber OAuth (ngw.devices.sberbank.ru:9443): tcp={diag['oauth_tcp_ok']} | ok={diag['oauth_ok']} ({diag['oauth_ms']} мс) | IPs={diag['oauth_ips']}")
    if not diag["oauth_tcp_ok"]:
        print("    [!] ВНИМАНИЕ: порт 9443 заблокирован — резерв GigaChat OAuth не сможет получить токен!")
    if diag["oauth_error"]:
        print(f"    Ошибка Sber OAuth: {diag['oauth_error']}")

    print(f"  • Sber Основной (api.giga.chat:443): tcp={diag['primary_tcp_ok']} | IPs={diag['primary_ips']} {diag['primary_error']}")
    print(f"  • Sber Резерв (gigachat.devices.sberbank.ru:443): tcp={diag['sber_tcp_ok']} | IPs={diag['sber_ips']} {diag['sber_error']}")

    if diag["balances"]:
        bal_str = ", ".join(f"{b['usage']}: {b['value']:,}" for b in diag["balances"])
        print(f"  • Баланс GigaChat: {bal_str}")
    elif diag["balance_error"]:
        print(f"  • Баланс GigaChat: {diag['balance_error']}")

    sber_ok = bool(diag["oauth_ok"] and (diag["primary_tcp_ok"] or diag["sber_tcp_ok"]))
    ok_all = bool(diag["deepseek_ok"] or sber_ok)
    print("\n" + ("=" * 68))
    if ok_all:
        print("  [ГОТОВО] Сеть и ИИ-шлюзы (DeepSeek / резерв Сбера) работают!")
    else:
        print("  [ВНИМАНИЕ] Нет связи ни с DeepSeek, ни со Сбером — проверьте строки выше.")
    print("=" * 68)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
