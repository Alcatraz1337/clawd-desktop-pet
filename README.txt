CLAWD, THE CLAUDE CODE DESKTOP PET
==================================

You need
  - Windows 10 or 11
  - Claude Code (desktop app or terminal)
  - Python 3.8 or newer and an internet connection, only to build and install him.
    The finished Clawd.exe needs neither. To get Python:
        winget install Python.Python.3.12

Install
  1. Unzip this folder (right-click it, then Extract All).
  2. Double-click install.py.
     If it opens in an editor instead, open a terminal in this folder and run:
        py install.py
  It builds Clawd.exe, installs it and starts him. From then on he starts by himself
  when you log in. To stop that: Task Manager, Startup apps, Clawd, Disable.
  If you close him, start him again from the Start menu: "Clawd".
  Keep this folder if you want to update or remove him later. The build and dist
  folders in it can be deleted.

What he does
  - Joins in while a Claude Code session is working: types when Claude edits or runs things,
    reads a book when it reads, gets out a telescope when it searches the web
  - Ties on a headband after three failures in a row, has tea during long turns, and holds
    up a cup after a long or a hard one
  - Waves, with a sound, when a session needs you
  - Cheers, with a sound, when a session finishes
  - Brings out a mini Clawd for every subagent. Each color has its own character: one is
    always asleep, one shows off, one is clumsy...
  - Naps when you are away. Click him, or pick him up and throw him.
  - Has moods. Pats make him playful, being thrown about too often makes him sulk (a few
    pats fix that), being ignored bores him, and long days make him sleepy.
  - Remembers you: how many days you have known each other, and where he likes to nap.
    Put him down gently in the same place a few times and it becomes his spot.
  - Plays. Right-click him and choose "Play ball", then throw it: he brings it back, unless
    he is grumpy or worn out. Left lying around, he kicks it about himself.
  - Eats snacks, also from the menu. They cheer him up and perk him up, until he is full.
  - Potters about. He trips over his own feet, peeks over the edge of a window (he ducks if
    your cursor comes close), and fishes off the end of a title bar.
  - Builds a rocket, a house or a castle on the floor, piece by piece over an afternoon, and
    starts something new the next day. A thrown ball knocks bits off. "Build things" in the
    menu turns this off. You can click straight through whatever he has built.
  - Knows the time of day and year. A scarf in winter, a hat on special days, a nightcap in
    bed, and snow, confetti or bats now and then. Seasons are the northern ones. "Dress up"
    in the menu turns the clothes off, and he remembers that.
  - Right-click him for the menu: his mood, toys, clothes, sounds, talking, staying put, and closing him

What the installer changes
  - Puts Clawd in          AppData\Local\Programs\Clawd   in your user folder
  - Adds hooks to          .claude\settings.json    (your other settings are kept, and the
    original is saved beside it as settings.json.before-clawd)
  - Adds "Clawd" to the Start menu and to the apps that start when you log in
  - Keeps his memory in    AppData\Local\Clawd     (updating keeps it, removing deletes it)

Privacy
  The hooks tell Clawd the event, tool name, folder name, and session and subagent IDs.
  They never pass on your prompts, code or replies, and nothing leaves your PC.
  His memory holds only dates, counts, feelings, favourite spots, what he is
  building, how long Claude's longest turn took, and whether he may build and dress up.

Update
  Run the newer package's install.py. It replaces the old version.

Test
  py -m unittest discover tests

Remove
  Open a terminal in this folder and run:
      py install.py remove

An unofficial fan project. Clawd and Claude belong to Anthropic.
The code is under the MIT License; see LICENSE.
