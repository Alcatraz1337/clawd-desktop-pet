"""Clawd.exe: the pet, and the hook that tells him what Claude Code is doing.

    Clawd.exe           the pet himself
    Clawd.exe notify    run by Claude Code's hooks; passes one event on and exits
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

import claude_pet
try:
    claude_pet.main()
except Exception:
    claude_pet.crash()
