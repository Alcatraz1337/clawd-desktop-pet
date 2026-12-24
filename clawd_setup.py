"""Puts Clawd on this PC for the current Windows user, and takes him off again.

install.py uses this after building him. The downloaded Clawd.exe uses it on itself:

    Clawd.exe            from a fresh download: ask, then install. Installed: the pet himself
    Clawd.exe install    install or update without asking
    Clawd.exe remove     close him and take everything out again
"""
import os
import shutil
import subprocess
import sys
import time
import winreg

import clawd_notify

VERSION = "1.0.0"
APP = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Clawd")
EXE = os.path.join(APP, "Clawd.exe")
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
LISTED = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Clawd"      # Installed apps
SHORTCUT = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows",
                        "Start Menu", "Programs", "Clawd.lnk")
CLAUDE = os.path.join(os.path.expanduser("~"), ".claude")
MEMORY = os.path.join(os.environ["LOCALAPPDATA"], "Clawd")      # what he remembers
# Where the script version of Clawd used to live.
OLD = [os.path.join(CLAUDE, "clawd", "claude_pet.pyw"),
       os.path.join(CLAUDE, "clawd", "claude_pet_error.log"),
       os.path.join(CLAUDE, "hooks", "clawd_notify.py")]
PARTS = ("Clawd.exe", "_internal", "LICENSE.txt", "PYTHON-LICENSE.txt")
NO_WINDOW = 0x08000000

QUESTION = """Install Clawd for your Windows user?

This will:
\u2022 copy him to %LOCALAPPDATA%\\Programs\\Clawd
\u2022 add hooks to Claude Code's settings.json, so he knows what Claude is doing \
(a copy of your settings is kept beside it)
\u2022 add him to the Start menu, and start him whenever you log in

He never uses the network. You can remove him in Settings \u2192 Apps \u2192 Installed apps."""


def close_pet():
    import ctypes as C
    from ctypes import wintypes as W
    user32 = C.WinDLL("user32")
    user32.FindWindowW.restype = W.HWND
    user32.FindWindowW.argtypes = [W.LPCWSTR, W.LPCWSTR]
    user32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    pet = user32.FindWindowW("ClaudeDesktopPet", None)
    if pet:
        user32.PostMessageW(pet, 0x10, 0, 0)
        time.sleep(1.5)


def delete_app():
    for attempt in range(20):       # a hook may be using it for a moment
        if not os.path.exists(APP):
            return
        shutil.rmtree(APP, ignore_errors=True)
        time.sleep(0.25)
    if os.path.exists(APP):
        raise SystemExit("Could not replace " + APP + ". Is something using it?")


def delete_old():
    for path in OLD:
        if os.path.exists(path):
            os.remove(path)
    for folder in {os.path.dirname(p) for p in OLD}:
        if os.path.isdir(folder) and not os.listdir(folder):
            os.rmdir(folder)


def start_at_login(on):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        if on:
            winreg.SetValueEx(key, "Clawd", 0, winreg.REG_SZ, '"' + EXE + '"')
        else:
            try:
                winreg.DeleteValue(key, "Clawd")
            except FileNotFoundError:
                pass


def make_shortcut():
    script = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:CLAWD_LNK);"
              "$s.TargetPath = $env:CLAWD_EXE; $s.Arguments = '';"
              "$s.Description = 'Clawd, the Claude Code desktop pet'; $s.Save()")
    env = dict(os.environ, CLAWD_LNK=SHORTCUT, CLAWD_EXE=EXE)
    done = subprocess.run(["powershell", "-NoProfile", "-Command", script], env=env,
                          creationflags=NO_WINDOW)
    if done.returncode or not os.path.exists(SHORTCUT):
        print("Could not add him to the Start menu. You can still start him from:\n ", EXE)


def list_app(on):
    """His entry in Settings > Apps > Installed apps."""
    if not on:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, LISTED)
        except FileNotFoundError:
            pass
        return
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, LISTED) as key:
        for name, value in {"DisplayName": "Clawd", "DisplayVersion": VERSION,
                            "Publisher": "Alcatraz1337", "DisplayIcon": EXE,
                            "InstallLocation": APP,
                            "UninstallString": '"' + EXE + '" remove',
                            "URLInfoAbout": "https://github.com/Alcatraz1337/clawd-desktop-pet",
                            }.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        for name in ("NoModify", "NoRepair"):
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, 1)


def inside(path, folder):
    path, folder = (os.path.normcase(os.path.realpath(p)) for p in (path, folder))
    return path == folder or path.startswith(folder + os.sep)


def delete_app_later():
    """Clawd.exe cannot delete itself while it runs, so leave that to a hidden prompt."""
    script = ('for /l %i in (1,1,20) do @if exist "%CLAWD_APP%" '
              '(ping -n 2 127.0.0.1 >nul & rmdir /s /q "%CLAWD_APP%")')
    subprocess.Popen('cmd /d /c "' + script + '"', env=dict(os.environ, CLAWD_APP=APP),
                     cwd=os.environ.get("SystemRoot", "C:\\"), creationflags=NO_WINDOW,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)


def install(source):
    """Install the built Clawd in the folder source."""
    if inside(source, APP):
        raise RuntimeError("Clawd is already installed. To update him, open the new download.")
    if not os.path.exists(os.path.join(source, "_internal")):
        raise RuntimeError("Some of Clawd's files are missing. Extract the whole download first.")
    os.makedirs(CLAUDE, exist_ok=True)
    close_pet()
    delete_app()
    os.makedirs(APP)
    for part in PARTS:          # only his own files, whatever else is in that folder
        path = os.path.join(source, part)
        if os.path.isdir(path):
            shutil.copytree(path, os.path.join(APP, part))
        elif os.path.exists(path):
            shutil.copy2(path, APP)
    clawd_notify.configure(EXE)
    delete_old()
    make_shortcut()
    start_at_login(True)
    list_app(True)
    # PyInstaller: this is a new Clawd, not a helper of the one that is installing
    subprocess.Popen([EXE], cwd=APP, env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
    print("Clawd is installed, and will be here whenever you log in.")


def remove():
    close_pet()
    clawd_notify.configure(None)
    start_at_login(False)
    if inside(sys.executable, APP):
        delete_app_later()
    else:
        delete_app()
    delete_old()
    for name in ("memory.json", "memory.json.tmp"):
        if os.path.exists(os.path.join(MEMORY, name)):
            os.remove(os.path.join(MEMORY, name))
    if os.path.isdir(MEMORY) and not os.listdir(MEMORY):
        os.rmdir(MEMORY)
    if os.path.exists(SHORTCUT):
        os.remove(SHORTCUT)
    list_app(False)
    print("Clawd has been removed. Bye for now!")


def say(text, kind=0x40):
    import ctypes as C
    return C.windll.user32.MessageBoxW(None, text, "Clawd", kind | 0x10000)     # in front


def run(command):
    """What Clawd.exe does when it is not being the pet. command is install, remove or ask."""
    try:
        if command == "ask" and say(QUESTION, 0x24) != 6:       # yes or no; 6 is yes
            return
        if command == "remove":
            remove()
        else:
            install(os.path.dirname(sys.executable))
    except (Exception, SystemExit) as problem:
        say("Something went wrong: " + str(problem), 0x10)
        sys.exit(1)
