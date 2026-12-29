# How to build a desktop pet that keeps you company while you work with Claude

Dec 15, 2026

The result is a small pixel art animal that floats above every window and gets to work whenever Claude does. This guide sums up how Kapi, a capybara in a graduation cap, was made together with Claude. The animal, its name and its style are yours to change; the method stays the same.

## What you end up with

What Kapi does, and your pet can copy:

- **Floats on the desktop**: a frameless window with a transparent background, always on top, draggable, in small, medium or large.
- **Reacts to Claude**: types on a calculator while Claude works, jumps when something succeeds, sulks under a rain cloud when it fails, and goes for a walk when nothing has happened for a while.
- **All sessions at once**: reacts to every Claude Code session and to the Chat tab in the Claude app.
- **Skills on right-click**: Dance party, Get shy, Take a nap, Think hard, Calculator rage quit, Say hello.
- **Says "Hi!"** every time it appears, for example after you turn on the laptop.
- **Typing Buddy**: when you type in any app, a little laptop appears and Kapi types along with you; it stops after 3 seconds without a keystroke.
- **Starts by itself** when Windows starts, and is in the Start menu.

## How it works

*Diagram: three signal sources feed one app that picks the animation (how it works · 3 signal sources, 1 app)*

All three sources only send simple signals. The desktop app decides which animation to show, so adding a new source doesn't change the other parts.

## The parts you need to build

There are four parts. The signal sender and the desktop app talk only through small files, so each can be built and tested on its own.

| Part | What it does | What Kapi uses |
| --- | --- | --- |
| Claude Code mod | Listens for every tool Claude runs, then writes a mood (`working`, `success`, `error`, `idle`) to one file per session in `~/.claude/<pet-name>/sessions/` | A Claude Code mod (plugin) in TypeScript, installed for all sessions through `CLAUDE_CODE_PLUGIN_DIRS` in `~/.claude/settings.json` |
| Desktop app | Floating window, animation drawing, right-click menu, skills, greeting, Typing Buddy; reads the status files and the two other signal sources | Python 3 with tkinter and Pillow; the Windows API through `ctypes` |
| Image generator | Draws the character and all its poses from code, producing the pixel data the app reads | Python scripts that write JSON and JS files made of rows of pixels |
| Installer | Shortcuts in the Startup folder and the Start menu, plus the app icon | Small PowerShell scripts and an `.ico` icon made by the generator |

The desktop app checks the state every 40 ms and redraws only when a pixel has changed, so it is light enough to leave running all day.

## Designing your own pet

Kapi is drawn entirely in code, with no images from the internet. That way every new pose is just more code, and the design is truly your own.

- **Settle the character first**: which animal, what makes it recognizable, which way it faces, and one thing it holds. Kapi wears a navy graduation cap with a yellow tassel, holds a gray calculator, and faces 3/4 to the right. Other examples: a cat with a coffee cup, or a penguin with a notebook.
- **Pixel canvas**: Kapi uses a 68 × 64 pixel canvas with a body of about 48 × 48. Each pixel is written as one letter, and each letter has a color in the palette (for example `o` for the outline, `B` for the body, `h` for the light side, `f` for the shaded side).
- **Shapes, not single pixels**: the body is made of ellipses and the arms of capsules with round paws, then an outline is added around the shape automatically. For a new pose you just move the arm points or tilt the body.
- **Faces as variants**: several kinds of eyes (normal, blinking, happy, sad, shy, sleepy, angry), mouths and blushes that can be combined freely.
- **Five basic moods**: idle (breathing and blinking), working (typing on the thing it holds), success (a jump and stars), error (sulking under a rain cloud), roam (going for a walk).
- **Skills as a sequence of steps**: each skill is a list of (duration, picture). Say hello, for example: look at the screen for 0.7 seconds, tilt the head for 0.6 seconds, raise a hand, wave 3 times, show a "Hi!" bubble, then smile.
- **Always look at the result**: render every pose at 4 to 5 times its size (without smoothing), check it by eye, then fix it. Many problems only show at this stage, such as hands that look like buttons or a laptop that is too small.

## Steps for building it with Claude

Kapi was built with Claude Code in the Claude desktop app (the Code tab), one feature per request. This order worked well, because you can see the result of each step before moving on.

1. **Character and five moods.** Describe the animal, the thing it holds and which way it faces. Ask Claude to draw it in code and show you an enlarged sheet of poses. Refine it until you like it.
2. **Claude Code mod.** Ask Claude for a mod that shows the pet in a corner of the app and reacts to the tools being run. The mod also writes the mood to a file, so the desktop app can read it too.
3. **Floating desktop window.** A Python app with a transparent window that is always on top, can be dragged, has a right-click menu (size, back to the corner, close), and can only run once at a time.
4. **Automatic start.** A shortcut in the Windows Startup folder, then one in the Start menu with the pet's icon, so it is easy to open again after you close it.
5. **Skills in the right-click menu.** Write each skill as numbered steps, with durations where they matter. The more detailed the description, the closer the result.
6. **A greeting when it appears.** The "Say hello" skill plays when the app opens and when the laptop wakes from sleep. Sleep is detected from a clock that suddenly jumps by more than 30 seconds.
7. **Typing Buddy.** The pet types along when you type in any app, and stops 3 seconds after the last keystroke. Only the time of a key press is noted, not the key.
8. **All Claude Code sessions.** Install the mod for all sessions through `CLAUDE_CODE_PLUGIN_DIRS`. Each session writes its own status file, and the desktop app combines them.
9. **Chat tab.** The desktop app asks Windows whether there is a Stop button in the Claude window. This step needs your explicit approval (see the pitfalls section).

Whenever the desktop app's code changes, close the app (right-click, Close) and open it again from the Start menu so that it uses the new code.

## Example requests for Claude

Replace the parts in square brackets with your own pet. Send them one at a time, and look at the result before moving on.

```text
Make a pixel art mascot called [name], a [animal] with [distinctive feature, e.g. a red scarf], holding [object], facing 3/4 to the right. Original design, don't imitate another app's mascot. Draw it in code, with no images from the internet. There are 5 states: idle, working (typing on [object]), success, error, roam. Show me all the poses enlarged.
```

```text
Make a Claude Code mod that shows [name] in the bottom-right corner of the app, draggable, in small/medium/large, and possible to turn on and off. [name] reacts to every tool: working while it runs, success when it succeeds, error when it fails. Also write the mood to a file so other apps can read it.
```

```text
Make [name] also appear as a floating window on the Windows desktop, above all windows, draggable, following the mood from that file. Right-click for size and closing. Start it automatically when Windows starts, and make a shortcut in the Start menu.
```

```text
Add the skill [skill name] to the right-click menu:
1. ...
2. ...
3. ...
```

```text
Install the [name] mod for all Claude Code sessions, and make [name] also react when I use the Chat tab in the Claude app.
```

## Technical pitfalls and how to avoid them

| Problem | Cause | Solution used |
| --- | --- | --- |
| The pet doesn't react to the Chat tab | Mods only run in Claude Code; regular chat runs on the server | The desktop app asks Windows (UI Automation) whether there is a Stop button in the Claude window |
| Claude refuses to read the Claude window | An automatic safeguard sees it as reading Claude's own window | Give explicit approval in the chat; Claude won't look for another way without it |
| Status gets mixed up when several sessions run at once | All sessions overwrite the same file | One file per session; the strongest wins: error, then success, then working |
| The pet keeps typing after a session is closed | The session was closed in the middle of a tool | The mod writes `working` again every 60 seconds; a status older than 3 minutes is ignored |
| Typing Buddy suddenly stops reacting | Windows silently removes a keyboard hook that responds slowly | The hook has its own thread and is installed again every 5 minutes |
| Typing in an admin window isn't detected | Windows separates admin apps from regular apps | Accepted as a limitation |
| The Startup or Start menu shortcut doesn't appear | Files in `%APPDATA%` created from inside the Claude app are visible only to that app | Create the shortcut from your own regular terminal |
| The pet's edges are blurry or have a halo | DPI scaling, and a clash with the transparent color | Turn on DPI awareness, scale with nearest-neighbor, and use a transparent key color that isn't in the drawing (`#ff00fe`) |
| The greeting plays by itself when the right-click menu stays open | The menu holds up the app's clock, which looks like the laptop waking from sleep | Reset the time marker whenever the menu opens |
| A new mod doesn't show up in a running session | The list of mods is read when a session starts | Open a new session |

## Privacy and limits

This pet watches what happens on your computer, so the rules were strict from the start:

- **Keyboard**: only when a key is pressed is noted, never which key. Nothing is saved to a file or sent anywhere.
- **Claude window**: the app only asks Windows whether there is a button called Stop. Windows does the matching of button names, so the chat, conversation titles and other text are never read.
- **Status files**: contain only a one-word mood, for example `{"mood": "working"}`.
- **Windows only**: the keyboard hook, the transparent window and the Stop button watch use the Windows API. On Mac or Linux these parts would have to be rebuilt.
- **Claude desktop app only**: claude.ai in a browser is not watched.
- **Chat tab**: pressing Stop yourself still counts as a finished reply, and errors in Chat are not detected.
