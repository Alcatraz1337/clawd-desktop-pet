"""Builds Clawd.exe and installs it for the current Windows user.

    install.py            build, install or update, start him, and start him at every login
    install.py remove     close him and take everything out again

Python is only needed to run this script; the installed Clawd.exe carries its own.
"""
import os
import shutil
import struct
import subprocess
import sys
import time
import winreg
import zlib

import clawd_notify

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
BUILT = os.path.join(HERE, "dist", "Clawd")
APP = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Clawd")
EXE = os.path.join(APP, "Clawd.exe")
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
SHORTCUT = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows",
                        "Start Menu", "Programs", "Clawd.lnk")
CLAUDE = os.path.join(os.path.expanduser("~"), ".claude")
MEMORY = os.path.join(os.environ["LOCALAPPDATA"], "Clawd")      # what he remembers
# Where the script version of Clawd used to live.
OLD = [os.path.join(CLAUDE, "clawd", "claude_pet.pyw"),
       os.path.join(CLAUDE, "clawd", "claude_pet_error.log"),
       os.path.join(CLAUDE, "hooks", "clawd_notify.py")]


def write_icon(path):
    """Clawd himself, on a 16 x 16 grid, as a .ico file."""
    clay, eye = (0xD9, 0x77, 0x57, 255), (0, 0, 0, 255)
    grid = [[(0, 0, 0, 0)] * 16 for _ in range(16)]
    parts = [(4, 4, 8, 6, clay), (2, 6, 12, 2, clay), (5, 5, 1, 1, eye), (10, 5, 1, 1, eye)]
    parts += [(x, 10, 1, 2, clay) for x in (4, 6, 9, 11)]
    for x, y, w, h, color in parts:
        for row in grid[y:y + h]:
            row[x:x + w] = [color] * w

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + \
            struct.pack(">I", zlib.crc32(kind + data))

    images = []
    for size in (16, 32, 48, 256):
        k = size // 16
        rows = b"".join((b"\0" + b"".join(bytes(p) * k for p in row)) * k for row in grid)
        images.append((size, b"\x89PNG\r\n\x1a\n" +
                       chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) +
                       chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")))
    at = 6 + 16 * len(images)
    head = struct.pack("<HHH", 0, 1, len(images))
    for size, data in images:
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), at)
        at += len(data)
    with open(path, "wb") as f:
        f.write(head + b"".join(data for _, data in images))


def build():
    """PyInstaller, in its own environment so nothing is added to the system's Python."""
    python = os.path.join(BUILD, "venv", "Scripts", "python.exe")
    os.makedirs(BUILD, exist_ok=True)
    if not os.path.exists(python):
        subprocess.run([sys.executable, "-m", "venv", os.path.join(BUILD, "venv")], check=True)
    subprocess.run([python, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                    "pyinstaller"], check=True)
    icon = os.path.join(BUILD, "clawd.ico")
    write_icon(icon)
    # A folder rather than one self-extracting file: that would unpack itself again
    # for every single hook event.
    subprocess.run([python, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
                    "--onedir", "--name", "Clawd", "--icon", icon, "--log-level", "WARN",
                    "--distpath", os.path.dirname(BUILT), "--workpath", BUILD,
                    "--specpath", BUILD, "--paths", HERE,
                    os.path.join(HERE, "clawd_app.py")], check=True)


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
    done = subprocess.run(["powershell", "-NoProfile", "-Command", script], env=env)
    if done.returncode or not os.path.exists(SHORTCUT):
        print("Could not add him to the Start menu. You can still start him from:\n ", EXE)


def install():
    build()
    os.makedirs(CLAUDE, exist_ok=True)
    close_pet()
    delete_app()
    shutil.copytree(BUILT, APP)
    clawd_notify.configure(EXE)
    delete_old()
    make_shortcut()
    start_at_login(True)
    subprocess.Popen([EXE], cwd=APP)
    print("Clawd is installed, and will be here whenever you log in.")


def remove():
    close_pet()
    clawd_notify.configure(None)
    start_at_login(False)
    delete_app()
    delete_old()
    for name in ("memory.json", "memory.json.tmp"):
        if os.path.exists(os.path.join(MEMORY, name)):
            os.remove(os.path.join(MEMORY, name))
    if os.path.isdir(MEMORY) and not os.listdir(MEMORY):
        os.rmdir(MEMORY)
    if os.path.exists(SHORTCUT):
        os.remove(SHORTCUT)
    print("Clawd has been removed. Bye for now!")


if __name__ == "__main__":
    try:
        if sys.platform != "win32" or sys.version_info < (3, 8):
            raise SystemExit("Clawd needs Windows and Python 3.8 or newer.")
        remove() if "remove" in sys.argv else install()
    except SystemExit as stop:
        print(stop)
    except Exception as problem:
        print("Something went wrong:", problem)
    if "--quiet" not in sys.argv and sys.stdin and sys.stdin.isatty():
        input("\nPress Enter to close.")
