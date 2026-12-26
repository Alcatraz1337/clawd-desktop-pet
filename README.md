<div align="center">

# Clawd

**A little desktop pet for Windows that keeps you company while Claude Code works.**

<img src="docs/images/fetch.png" width="760" alt="Clawd says hello, then chases a ball thrown by the cursor and brings it back">

Windows 10 and 11 · nothing leaves your PC · [MIT license](LICENSE)

</div>

Clawd lives on your desktop. He walks along your taskbar, climbs on your windows, and
follows what [Claude Code](https://code.claude.com/docs) is doing, so you can tell at a glance
whether it is busy, finished or waiting for you. The rest of the time he has a life of his own.

[Install](#install) · [At work](#at-work) · [Helpers](#helpers) · [Moods](#moods) ·
[A life of his own](#a-life-of-his-own) · [Seasons](#seasons) · [Privacy](#privacy) · [Remove](#update-or-remove)

## Install

You need Windows 10 or 11 and [Claude Code](https://code.claude.com/docs).

1. Download `Clawd-…-windows.zip` from the
   [latest release](https://github.com/Alcatraz1337/clawd-desktop-pet/releases/latest).
2. Right-click it, choose **Extract All**, and open `Clawd.exe` in the extracted folder.
3. He tells you what he will change and asks before installing. You can delete the download after.

Releases are [not signed yet](#code-signing-policy), so Windows SmartScreen may warn you about an
unknown publisher. If you would rather not run an unsigned download, build him yourself:

<details>
<summary><b>Build him yourself</b></summary>

This also needs [Python](https://www.python.org/downloads/) 3.8 or newer. Python and an internet
connection are only used to build him; the finished `Clawd.exe` needs neither.

```
git clone https://github.com/Alcatraz1337/clawd-desktop-pet.git
cd clawd-desktop-pet
python install.py
```

That builds `Clawd.exe`, installs it for your user and starts him. From then on he is there
whenever you log in. No git? Use **Code → Download ZIP** above, extract it, and run
`python install.py` in that folder.

</details>

Right-click him for his menu: toys, clothes, sounds, talking, staying put, and closing him. You
can start him again from the Start menu.

<details>
<summary><b>What the installer changes</b></summary>

| Where | What |
|---|---|
| `%LOCALAPPDATA%\Programs\Clawd` | Clawd himself |
| `%LOCALAPPDATA%\Clawd` | His memory. Updating keeps it, removing deletes it |
| `%USERPROFILE%\.claude\settings.json` | Hooks that tell him what Claude Code is doing. Your other settings are kept, and the original is saved beside it as `settings.json.before-clawd` |
| Settings → Apps → Installed apps | An entry called Clawd, to remove him with |
| Start menu and login apps | An entry called Clawd. To stop him starting at login: Task Manager → Startup apps → Clawd → Disable |

</details>

## At work

He joins in with whatever Claude is doing.

| <img src="docs/images/read.png" width="170" alt="Clawd reading a book"> | <img src="docs/images/search.png" width="170" alt="Clawd looking through a telescope"> | <img src="docs/images/type.png" width="170" alt="Clawd typing on a laptop"> | <img src="docs/images/waiting.png" width="170" alt="Clawd waving under an exclamation mark"> |
|:---:|:---:|:---:|:---:|
| **Reading** your files | **Searching** the web | **Editing** and running things | **Claude needs you**, with a sound |

| <img src="docs/images/headband.png" width="170" alt="Clawd typing with a red headband on"> | <img src="docs/images/tea.png" width="170" alt="Clawd drinking a steaming cup of tea"> | <img src="docs/images/proud.png" width="170" alt="Clawd holding up a gold cup"> |
|:---:|:---:|:---:|
| **Three failures in a row.** Headband on | **A long one.** Tea, after ten minutes | **Done**, and it was a hard one |

## Helpers

Every subagent shows up as a mini Clawd. The more there are, the busier he gets: he conducts
three, juggles four, and after that it gets out of hand.

<div align="center">
<img src="docs/images/helpers.png" width="420" alt="Three mini Clawds join Clawd one by one, and he starts conducting them">
</div>

Each color has its own character.

| <img src="docs/images/mini-eager.png" width="110" alt="A peach mini Clawd in mid-bounce"> | <img src="docs/images/mini-sleepy.png" width="110" alt="A blue mini Clawd, asleep"> | <img src="docs/images/mini-show-off.png" width="110" alt="A gold mini Clawd doing a flip"> | <img src="docs/images/mini-bookish.png" width="110" alt="A green mini Clawd with glasses"> | <img src="docs/images/mini-shy.png" width="110" alt="A mauve mini Clawd ducking"> | <img src="docs/images/mini-clumsy.png" width="110" alt="A red mini Clawd falling over"> |
|:---:|:---:|:---:|:---:|:---:|:---:|
| Eager | Sleepy | Show-off | Bookish | Shy | Clumsy |

## Moods

How he feels depends on how his day is going and how you treat him.

| <img src="docs/images/playful.png" width="170" alt="Clawd hopping, with music notes"> | <img src="docs/images/grumpy.png" width="170" alt="Clawd sulking with angry eyebrows"> | <img src="docs/images/sleepy.png" width="170" alt="Clawd stretching with his eyes closed"> | <img src="docs/images/asleep.png" width="170" alt="Clawd asleep on a cushion in a nightcap"> |
|:---:|:---:|:---:|:---:|
| **Playful** after a few pats | **Grumpy** when thrown about too often. Pats or a snack fix it | **Sleepy** after a long day | **Asleep** at his favorite spot |

He remembers you between runs: how many days you have known each other, and where he likes to
nap. Put him down gently in the same place a few times and it becomes his spot.

## A life of his own

He peeks over the edge of your windows, ducks if your cursor comes close, and fishes off the end
of a title bar.

<img src="docs/images/window.png" width="760" alt="Clawd peeks over a window, hides from the cursor, then walks to the edge and catches a fish">

Over an afternoon he builds a rocket, a house or a castle, piece by piece, and starts something
new the next day. You can click straight through it, and "Build things" in his menu turns it off.

<div align="center">
<img src="docs/images/rocket.png" width="420" alt="Clawd hammers together a rocket, speeded up">

*Speeded up. He really takes two or three hours.*
</div>

There is also a ball to throw for him, and there are snacks. Both are in his menu. Work comes
first, though: while Claude is busy he leaves them alone, and he gets to them when it is done.
Throwing the ball at what he is building is possible, but not kind.

## Seasons

| <img src="docs/images/scarf.png" width="170" alt="Clawd in a red scarf, in the snow"> | <img src="docs/images/santa.png" width="170" alt="Clawd in a Santa hat, in the snow"> | <img src="docs/images/witch.png" width="170" alt="Clawd in a witch's hat, with bats"> | <img src="docs/images/party.png" width="170" alt="Clawd in a party hat, with confetti"> |
|:---:|:---:|:---:|:---:|
| Winter | Christmas | Halloween | New Year, and the day you met |

He knows the time of day too. Seasons are the northern ones, and "Dress up" in his menu turns the
clothes off.

## Privacy

Clawd never uses the network. The hooks tell him the event, the tool's name, the folder's name,
and session and subagent IDs. They never pass on your prompts, code or replies.

He does not look at what is on your screen, only at where the cursor and the windows are, and how
long ago you last touched the mouse or keyboard. His memory holds dates, counts, feelings, screen
positions, what he is building, how long Claude's longest turn took, and whether he may build and
dress up.

## Update or remove

To update him, download the new release and open its `Clawd.exe`. He keeps his memory. To take
him out completely, hooks and memory included: Settings → Apps → Installed apps → Clawd →
Uninstall.

If you built him yourself:

```
git pull
python install.py
```

updates him, and this removes him:

```
python install.py remove
```

## Code signing policy

Releases are not signed yet. Once more people know Clawd, we plan to apply again to the
[SignPath Foundation](https://signpath.org), which gives open source projects free code signing.
This section will say so once releases are signed.

- **Committer, reviewer and approver:** [Alcatraz1337](https://github.com/Alcatraz1337)
- **Builds:** made from this repository by [GitHub Actions](.github/workflows/build.yml)
- **Privacy:** this program will not transfer any information to other networked systems. See
  [Privacy](#privacy).

## Tinkering

He is plain Python with nothing but the standard library, drawn with GDI+.

| File | What is in it |
|---|---|
| `claude_pet.pyw` | Clawd: behavior, drawing and windows |
| `clawd_memory.py` · `clawd_calendar.py` | What he remembers · clothes, special days and routines |
| `clawd_toys.py` · `clawd_projects.py` | The ball and the snacks · the things he builds |
| `clawd_notify.py` · `clawd_app.py` | The Claude Code hook · what `Clawd.exe` starts |
| `clawd_setup.py` | Installs and removes him |
| `install.py` | Builds him, and `python install.py package` makes the release zip |
| `docs/make_pictures.py` | Draws the pictures on this page |

```
python -m unittest discover tests
```

Finished ideas are ticked off in [IDEAS.md](IDEAS.md).

## Credits

An unofficial fan project, not made or endorsed by Anthropic. Clawd and Claude belong to
Anthropic. The code is under the [MIT license](LICENSE).
