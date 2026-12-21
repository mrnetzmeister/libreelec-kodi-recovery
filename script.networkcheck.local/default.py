import subprocess
import time
from pathlib import Path
import xbmcgui


def run(*args):
    try:
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=4, text=True)
        return p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return "unbekannt"


def state(unit):
    return run("systemctl", "is-active", unit) or "unbekannt"


def main():
    ui = xbmcgui.Dialog()
    system = run("systemctl", "is-system-running")
    before = state("connman.service")
    rows = ["ConnMan vorher: " + before]
    if system in ("running", "degraded") and before in ("inactive", "failed"):
        if ui.yesno("Netzwerkcheck", "ConnMan jetzt starten?"):
            run("systemctl", "--no-block", "start", "connman.service")
            for _ in range(12):
                time.sleep(1)
                if state("connman.service") == "active" and "default" in run("ip", "-4", "route", "show", "default"):
                    break
    for name in ("dbus", "connman", "iwd"):
        rows.append(name + ": " + state(name + ".service"))
    for dev in ("eth0", "wlan0"):
        try:
            link = (Path("/sys/class/net") / dev / "operstate").read_text().strip()
        except OSError:
            link = "unbekannt"
        addr = run("ip", "-4", "addr", "show", "dev", dev)
        rows.append(dev + " " + link + (" / IPv4 vorhanden" if "inet " in addr else " / keine IPv4 erkannt"))
    ui.textviewer("Lokaler Netzwerkcheck", "\n".join(rows))


if __name__ == "__main__":
    main()
