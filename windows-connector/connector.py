"""EA Host Windows launcher. Standard library only. No password handling."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request

API = "https://eahost.co.za/api/terminal-launch/redeem"
SCHEME = r"Software\Classes\eahostmt5"
ROOT = Path(os.environ.get("LOCALAPPDATA", ".")) / "EA Host Connector"


class Stop(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise Stop("Unexpected redirect. Launch cancelled.")


def redeem(link):
    match = re.fullmatch(r"eahostmt5://launch/([a-f0-9]{64})/?", link)
    if not match:
        raise Stop("Invalid EA Host link.")
    req = urllib.request.Request(API, json.dumps({"ticket": match[1]}).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=15) as response:
            return json.loads(response.read(4096))
    except (ValueError, OSError):
        raise Stop("Link expired, used or unavailable. Request a fresh launch in EA Host.") from None


def settings(row):
    if not isinstance(row, dict) or set(row) != {"broker", "login", "server"}:
        raise Stop("Unexpected account response.")
    broker, login, server = (row[k] for k in ("broker", "login", "server"))
    if not (all(isinstance(v, str) for v in row.values())
            and re.fullmatch("[a-z0-9]{1,32}", broker)
            and re.fullmatch("[1-9][0-9]{0,15}", login)
            and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 ._()-]{0,255}", server)
            and server == server.strip()):
        raise Stop("Account format unsupported. Check the server in MT5.")
    # Account identity is independent of the display broker and letter case.
    key = hashlib.sha256((server.lower() + "/" + login).encode()).hexdigest()
    config = (f"[Common]\nLogin={login}\nServer={server}\n"
              "[Experts]\nEnabled=0\nAllowLiveTrading=0\nAllowDllImport=0\n")
    return key, config


def check_terminal(exe):
    # No account or browser data is interpreted as PowerShell source.
    command = r"""
$ErrorActionPreference='Stop'
$f = Get-Item -LiteralPath $env:EAHOST_EXE
$s = Get-AuthenticodeSignature -LiteralPath $f.FullName
if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch '(^|, )CN=MetaQuotes( |,|$)' -or $f.VersionInfo.ProductName -notmatch 'MetaTrader 5') {exit 2}
foreach ($p in (Get-CimInstance Win32_Process -Filter "Name='terminal64.exe'")) {
  if (!$p.ExecutablePath -or $p.ExecutablePath -eq $f.FullName) {exit 3}
}
"""
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", command],
                            env=dict(os.environ, EAHOST_EXE=str(exe)), timeout=30,
                            creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)
    if result.returncode == 3:
        raise Stop("This terminal is already open or another instance cannot be identified. No switch attempted.")
    if result.returncode:
        raise Stop("Cannot verify the signed MetaQuotes MT5 terminal. Use a current official installation.")


def launch(row):
    import msvcrt
    from tkinter import filedialog, messagebox
    key, config = settings(row)
    if not messagebox.askyesno("EA Host", f"Open {row['broker']} #{row['login']} on {row['server']}?\n"
                               "Proceed only with owner permission and no other trading session for this account. "
                               "A saved MT5 login may be used. Verify the account in MT5 before attaching any EA.",
                               default="no"):
        return
    folder = ROOT / "Terminals" / key
    folder.mkdir(parents=True, exist_ok=True)
    exe = folder / "terminal64.exe"
    with (folder / "launch.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if not exe.exists():
            selected = filedialog.askopenfilename(title="Select official MT5 terminal64.exe for this broker",
                                                  filetypes=[("MetaTrader 5", "terminal64.exe")])
            if not selected:
                return
            source = Path(selected)
            if source.name.lower() != "terminal64.exe":
                raise Stop("Select terminal64.exe.")
            # Never copy profiles, credentials, plugins or existing robots.
            temp = folder / "candidate.exe"
            try:
                shutil.copyfile(source, temp)
                check_terminal(temp)
                temp.rename(exe)
            finally:
                temp.unlink(missing_ok=True)
        check_terminal(exe)
        ini = folder / "ea-host.ini"
        ini.write_text(config, encoding="ascii", newline="\r\n")
        process = subprocess.Popen([str(exe), "/portable", "/config:" + str(ini)], cwd=folder)
        # Hold the per-account lock while the terminal runs. No polling.
        process.wait()


def install(remove=False):
    import winreg
    from tkinter import messagebox
    script = ROOT / "connector.py"
    if remove:
        for suffix in (r"\shell\open\command", r"\shell\open", r"\shell", ""):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, SCHEME + suffix)
            except FileNotFoundError:
                pass
        script.unlink(missing_ok=True)
        messagebox.showinfo("EA Host", "Launcher removed. Terminal folders and MT5 data retained.")
        return
    python = Path(sys.executable).with_name("pythonw.exe")
    if sys.version_info < (3, 11) or not python.exists():
        raise Stop("Install Python 3.11 or later with Tcl/Tk from python.org.")
    ROOT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(__file__, script)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, SCHEME) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "URL:EA Host MT5")
        winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
        with winreg.CreateKey(key, r"shell\open\command") as cmd:
            winreg.SetValueEx(cmd, "", 0, winreg.REG_SZ, f'"{python}" -I "{script}" launch "%1"')
    messagebox.showinfo("EA Host", "Connector installed. Use Open in MT5 in Super Admin on this PC.")


if __name__ == "__main__":
    from tkinter import Tk, messagebox
    Tk().withdraw()
    try:
        if sys.argv[1:] in (["install"], ["remove"]):
            install(sys.argv[1] == "remove")
        elif len(sys.argv) == 3 and sys.argv[1] == "launch":
            launch(redeem(sys.argv[2]))
        else:
            raise Stop("Use the installer or open a launch link from EA Host.")
    except Stop as error:
        messagebox.showerror("EA Host", str(error))
    except Exception:
        messagebox.showerror("EA Host", "Launch unavailable. Check Windows permissions, MT5 signature and open terminals.")
