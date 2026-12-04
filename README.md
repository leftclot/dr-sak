# DR SAK - edit for DaVinci Resolve Studio

**DR SAK** = DaVinci Resolve Swiss Army Knife. *DR SAK - edit* is a floating, always-on-top panel of one-click buttons for the Edit page. It runs entirely offline inside Resolve. (It was called QuickBar before v2.0.0.)

## Install

1. Install **64-bit Python 3** (python.org) if you don't have it. Resolve uses it to run `.py` scripts.
2. In cmd, from this folder: `powershell -ExecutionPolicy Bypass -File install.ps1` (or right-click `install.ps1` > Run with PowerShell). It also removes the old QuickBar install.
3. Restart Resolve, open a project, then **Workspace > Scripts > DR SAK - edit**.

Re-run `install.ps1` after editing either file; the panel reloads its actions every time it's opened.

## Buttons

| Button | What it does | Safety net |
|---|---|---|
**Media Pool**

| Button | What it does | Safety net |
|---|---|---|
| Move unused media to 📁 | Moves media pool clips not used in **any** timeline into the `_DR SAK Trash` bin | Drag them back out of the bin |
| 🗑 Empty | **Permanently** removes clips in `_DR SAK Trash` (and the old `_QuickBar Trash`) from the project (the files stay on disk). Skips any still used in a timeline | None (irreversible) |
| Stack selected clips at playhead | Adds the clips selected in the Media Pool at the playhead, one clip per track, first clicked on top. Uses empty space on existing tracks or adds tracks; never overwrites | Timeline backup |
| Delete backup timelines | **Permanently** deletes every `[DR SAK backup]` / `[QuickBar backup]` timeline except the open one | None (irreversible) |

**Timeline**

| Button | What it does | Safety net |
|---|---|---|
| ⌫ Remove Disabled Clips | Deletes every disabled clip (video, audio, subtitle) from the open timeline, leaving gaps | Timeline backup |
| + ⌫ ripple | Same, closing the gaps | Timeline backup |
| Delete Empty Tracks | Deletes every empty video and audio track in the open timeline. Locked tracks and track 1 (if all are empty) are kept. Clips and their links are untouched | Timeline backup |
| Arrange selected onto one track | Moves the selected timeline clips onto one new video track (and one new audio track for audio), keeping their timings. Where they overlap, clips from higher tracks overwrite lower ones, like an overwrite edit: a longer clip stays visible before, between and after the clips on top | Timeline backup |

**Sync**

| Button | What it does | Safety net |
|---|---|---|
| Sync selected to audio | Lines up the selected clips with the one selected audio-only clip (the reference, which doesn't move), by **Waveform** or **Timecode**. Works even when selected clips share a track. **Stacked**: a clip that would overlap something moves to the next free track up. **Overwrite**: clips go back to their own track and cut into whatever is there | Timeline backup |

**⚡ Quick Apply**

Type values into the boxes, then click a row's **Apply** to set that property on the clips selected in the timeline (and their linked clips), or **Apply all to selected clips** for every row. It applies at once, with no confirm and no backup timeline: it only changes property values, which you can retype.

| Row | Sets | Applies to |
|---|---|---|
| Zoom X / Y | Zoom (1.000 = 100%). **Link** turns the clip's zoom gang on (Y follows X) or off (X and Y set separately) | Video clips |
| Position X / Y | Position in pixels | Video clips |
| Rotation | Rotation angle in degrees | Video clips |
| Volume | Clip volume in dB | Audio clips |

**Read from clip** fills the boxes from the first selected video clip (and audio clip, for Volume). **Reset** puts the boxes back to Zoom 1.000 and 0.0 for the rest, without applying anything.

Every button first shows what it will do (e.g. "Move 37 clips…?"). Click **Confirm** to run it.

"Timeline backup" means the action first saves a `<name> [DR SAK backup]` copy of the timeline. To go back, open that copy from the media pool. **Delete backup timelines** removes them all when you no longer need them.

## Limitations

- Media used only *inside* a compound clip or Fusion comp can look unused. That's why clips go to a trash bin first: check it before emptying.
- Timelines in the media pool are never touched.
- Resolve's API has no razor. When an overwrite lands in the middle of a longer clip (Sync Overwrite, Arrange), the part after the new clip is re-added as a separate clip from the media pool with the original's attributes copied over. Titles, generators and speed-changed clips can't be re-added, so their part after the new clip is removed (the status message says how many).
- Stack works out each clip's length from its frame count and frame rate; unusual media may come out a frame or two off.

## Versioning

The version is `__version__` in `DR SAK - edit.py` and shows in the window title. On every change, bump it (`MAJOR.MINOR.PATCH`), add an entry to `CHANGELOG.md`, and tag the commit `vX.Y.Z`.

## Adding a button

In `sak_edit_actions.py`, write a `plan(resolve)` function and add it to `ACTIONS`. The module docstring explains the contract, including drop-down options. Use the existing actions as templates. The Resolve API reference is `DaVinciResolveScript.pyi` (with `resolve_api_README.md`) in this folder.
