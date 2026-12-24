"""Builds Clawd.exe and installs it for the current Windows user.

    install.py            build, install or update, start him, and start him at every login
    install.py remove     close him and take everything out again
    install.py package    only build, and zip him up for a release

Python is only needed to run this script; the installed Clawd.exe carries its own.
"""
import os
import shutil
import struct
import subprocess
import sys
import zlib

import clawd_setup

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
BUILT = os.path.join(HERE, "dist", "Clawd")
PYINSTALLER = "pyinstaller==6.22.3"
# What Windows shows in the properties of Clawd.exe.
DETAILS = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[StringFileInfo([StringTable("040904B0", [
      StringStruct("CompanyName", "Alcatraz1337"),
      StringStruct("FileDescription", "Clawd"),
      StringStruct("FileVersion", "{version}"),
      StringStruct("InternalName", "Clawd"),
      StringStruct("LegalCopyright", "Copyright (c) 2026 Alcatraz1337. MIT License."),
      StringStruct("OriginalFilename", "Clawd.exe"),
      StringStruct("ProductName", "clawd-desktop-pet"),
      StringStruct("ProductVersion", "{version}")])]),
    VarFileInfo([VarStruct("Translation", [1033, 1200])])])
"""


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
                    PYINSTALLER], check=True)
    icon = os.path.join(BUILD, "clawd.ico")
    write_icon(icon)
    details = os.path.join(BUILD, "details.txt")
    numbers = tuple(int(n) for n in clawd_setup.VERSION.split(".")) + (0,)
    with open(details, "w", encoding="utf-8") as f:
        f.write(DETAILS.format(numbers=numbers, version=clawd_setup.VERSION))
    # A folder rather than one self-extracting file: that would unpack itself again
    # for every single hook event.
    subprocess.run([python, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
                    "--onedir", "--name", "Clawd", "--icon", icon,
                    "--version-file", details, "--log-level", "WARN",
                    "--distpath", os.path.dirname(BUILT), "--workpath", BUILD,
                    "--specpath", BUILD, "--paths", HERE,
                    os.path.join(HERE, "clawd_app.py")], check=True)
    shutil.copy2(os.path.join(HERE, "LICENSE"), os.path.join(BUILT, "LICENSE.txt"))
    python_license = os.path.join(sys.base_prefix, "LICENSE.txt")
    if os.path.exists(python_license):      # not every Python comes with it
        shutil.copy2(python_license, os.path.join(BUILT, "PYTHON-LICENSE.txt"))


def package():
    build()
    if not os.path.exists(os.path.join(BUILT, "PYTHON-LICENSE.txt")):
        raise SystemExit("A release needs Python's license. Build it with Python from python.org.")
    name = os.path.join(os.path.dirname(BUILT), "Clawd-" + clawd_setup.VERSION + "-windows")
    print("Built", shutil.make_archive(name, "zip", os.path.dirname(BUILT), "Clawd"))


if __name__ == "__main__":
    failed = False
    try:
        if sys.platform != "win32" or sys.version_info < (3, 8):
            raise SystemExit("Clawd needs Windows and Python 3.8 or newer.")
        if "remove" in sys.argv:
            clawd_setup.remove()
        elif "package" in sys.argv:
            package()
        else:
            build()
            clawd_setup.install(BUILT)
    except SystemExit as stop:
        print(stop)
        failed = True
    except Exception as problem:
        print("Something went wrong:", problem)
        failed = True
    if "--quiet" not in sys.argv and sys.stdin and sys.stdin.isatty():
        input("\nPress Enter to close.")
    sys.exit(failed)
