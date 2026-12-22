"""Tells Clawd, the desktop pet, what Claude Code is doing.

Claude Code runs this as a background hook. It hands the pet's window the event
name, the tool name and the session's folder name, and nothing else: no prompts,
code or replies. If the pet is not running, it does nothing.

Clawd.exe runs notify() for each event; install.py calls configure().
"""
import json
import os
import sys

EVENTS = {"UserPromptSubmit": None, "PreToolUse": None, "PostToolUse": None,
          "PostToolUseFailure": None, "Stop": None, "StopFailure": None,
          "Interrupt": None, "SessionEnd": None,
          "SubagentStart": None, "SubagentStop": None,
          "Notification": "permission_prompt|elicitation_dialog|agent_needs_input"}
MAGIC = 0xC1A3D


def notify():
    import ctypes as C
    from ctypes import wintypes as W

    class COPYDATA(C.Structure):
        _fields_ = [("kind", C.c_size_t), ("size", W.DWORD), ("data", C.c_void_p)]

    user32 = C.WinDLL("user32")
    user32.FindWindowW.restype = W.HWND
    user32.FindWindowW.argtypes = [W.LPCWSTR, W.LPCWSTR]
    user32.SendMessageTimeoutW.argtypes = [W.HWND, W.UINT, W.WPARAM, C.c_void_p,
                                           W.UINT, W.UINT, C.c_void_p]
    pet = user32.FindWindowW("ClaudeDesktopPet", None)
    if not pet:
        return
    event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    note = {
        "event": event.get("hook_event_name"),
        "session": event.get("session_id"),
        "tool": event.get("tool_name"),
        "folder": os.path.basename((event.get("cwd") or "").rstrip("\\/"))[:60],
        "sub": bool(event.get("agent_id")),
        "agent": event.get("agent_id"),
        "more": bool(event.get("background_tasks")),
    }
    raw = json.dumps(note).encode()
    buf = C.create_string_buffer(raw)
    msg = COPYDATA(MAGIC, len(raw), C.cast(buf, C.c_void_p))
    user32.SendMessageTimeoutW(pet, 0x4A, 0, C.byref(msg), 2, 1000, None)


def ours(hook):
    line = " ".join([hook.get("command", "")] + hook.get("args", []))
    return "Clawd.exe" in line or "clawd_notify.py" in line    # the latter: before the .exe


def configure(exe):
    """Point the hooks in ~/.claude/settings.json at exe, or remove them if it is None."""
    path = os.path.join(os.path.expanduser("~"), ".claude", "settings.json")
    text = "{}"
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    settings = json.loads(text)
    hooks = settings.get("hooks", {})
    if not any(ours(h) for groups in hooks.values() for g in groups for h in g["hooks"]):
        # keep the settings from before Clawd
        with open(path + ".before-clawd", "w", encoding="utf-8") as f:
            f.write(text)

    for name in list(hooks):       # drop our own entries, keep everyone else's
        for group in hooks[name]:
            group["hooks"] = [h for h in group["hooks"] if not ours(h)]
        hooks[name] = [g for g in hooks[name] if g["hooks"]]
        if not hooks[name]:
            del hooks[name]
    if exe:
        for name, matcher in EVENTS.items():
            group = {"hooks": [{"type": "command", "command": exe,
                                "args": ["notify"], "async": True, "timeout": 5}]}
            if matcher:
                group["matcher"] = matcher
            hooks.setdefault(name, []).append(group)
    if hooks:
        settings["hooks"] = hooks
    else:
        settings.pop("hooks", None)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
    os.replace(path + ".tmp", path)
    print("Clawd's hooks are", "in place." if exe else "removed.")

