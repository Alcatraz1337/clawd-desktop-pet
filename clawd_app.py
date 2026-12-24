"""Clawd.exe: the pet, and the hook that tells him what Claude Code is doing.

    Clawd.exe           the pet himself
    Clawd.exe notify    run by Claude Code's hooks; passes one event on and exits
    Clawd.exe install   install, update or (remove) take him out; see clawd_setup.py

Opened anywhere but where he is installed, he offers to install himself.
"""
import os
import sys

if sys.argv[1:] == ["notify"]:
    import clawd_notify
    try:
        clawd_notify.notify()
    except Exception:
        pass                # a pet must never get in the way of real work
    os._exit(0)

if getattr(sys, "frozen", False):
    import clawd_setup
    command = sys.argv[1] if sys.argv[1:] in (["install"], ["remove"]) else None
    if not command and not clawd_setup.inside(sys.executable, clawd_setup.APP):
        command = "ask"
    if command:
        clawd_setup.run(command)
        sys.exit(0)

import claude_pet
try:
    claude_pet.main()
except Exception:
    claude_pet.crash()
