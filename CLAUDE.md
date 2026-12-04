# DR SAK - edit for DaVinci Resolve

The Karpathy coding principles (think before coding, simplicity first, surgical changes, goal-driven execution) come from `S:\andro work\CLAUDECODE\CLAUDE.md`, which Claude Code loads for every folder under CLAUDECODE. Follow them here; this file only adds what is specific to this project.

## What this is

DR SAK = DaVinci Resolve Swiss Army Knife (formerly QuickBar). `DR SAK - edit` is a floating, always-on-top panel of one-click Edit-page buttons that runs inside DaVinci Resolve Studio (offline, Resolve's Python 3 scripting). Tool sets for other pages may follow as separate panels.

- `DR SAK - edit.py`: the panel UI (Fusion `UIManager`), option drop-downs and the confirm/cancel flow. Holds `__version__`.
- `sak_edit_actions.py`: the buttons. Each is a `plan(resolve)` function listed in `ACTIONS`. The module docstring is the contract.
- `icons/`: white PNG icons for headings and buttons, drawn by `make_icons.py` (dev-only, needs Pillow). Edit the script and re-run it rather than editing PNGs by hand.
- `install.ps1`: copies both files and `icons/` into `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion` (`Scripts\Utility` and `DR SAK`) and removes the old QuickBar install.
- `README.md`: the user-facing docs, including the buttons table. `CHANGELOG.md`: one entry per version.
- `DaVinciResolveScript.pyi` and `resolve_api_README.md`: copies of Resolve's API reference, kept locally and git-ignored (Blackmagic's files, not ours to publish). Recopy them from `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\` if missing.

## Rules for changes

- **Plan, then run.** A `plan` function only inspects the project. All changes happen in the `run` callable after the user clicks Confirm. Never change the project inside `plan`.
- **Every timeline edit goes through `with_backup`.** The backup is the user's way back; there is no Undo button. Media actions that can't be reversed must say so in their confirm message (like Empty). Quick Apply is the exception: it only sets clip property values, so it applies at once with no confirm or backup.
- **Copy existing actions as templates.** Don't add new abstractions for one button.
- **Use only real Resolve API calls.** Check them in `DaVinciResolveScript.pyi`. Don't guess method names. The API has no razor/split.
- When a button is added or changed, update the buttons table in `README.md`, bump `__version__` and add a `CHANGELOG.md` entry.

## Testing

There are no automated tests; the code only runs inside Resolve. After editing:

1. Check the syntax: `python -m py_compile "DR SAK - edit.py" sak_edit_actions.py`
2. Run `install.ps1`.
3. Ask the user to open the panel in Resolve (Workspace > Scripts > DR SAK - edit) and try the changed button on a throwaway project. Don't claim it works until they confirm.
