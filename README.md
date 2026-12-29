# Kapi

Kapi is a pixel art capybara who floats above every window on Windows and works alongside Claude: she types on her calculator while Claude works, jumps when something succeeds, and sulks under a rain cloud when it fails.

## What's in this repo

| Folder | Contents |
| --- | --- |
| `desktop/` | The floating window app (Python, tkinter, Pillow), skills, Typing Buddy, and shortcut scripts |
| `kapi/` | The Claude Code mod that writes each session's status to `~/.claude/kapi/sessions/` |
| `tools/` | Generators for Kapi's sprites and the `preview.html` page |

To make a pet of your own, see [How to build a desktop pet](how-to-build-a-desktop-pet.md).

## Running Kapi

You need Windows, Python 3 and Pillow (`pip install pillow`).

```powershell
pythonw desktop\kapi_desktop.pyw
```

Optional shortcuts for the Start menu and for starting with Windows:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\install-startmenu.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\install-startup.ps1
```

`remove-startmenu.ps1` and `remove-startup.ps1` remove them again.

To make Kapi react to Claude Code, load the `kapi/` folder as a plugin for all sessions through `CLAUDE_CODE_PLUGIN_DIRS` in `~/.claude/settings.json`. Her panel inside Claude doesn't open by itself; type `/kapi` to show it in a session.

## Privacy

- Typing Buddy only notes when a key is pressed, never which key.
- For the Chat tab, Kapi only checks whether there is a Stop button in the Claude window. She never reads the chat.

## License

[MIT](LICENSE)
