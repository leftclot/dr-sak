# Changelog

## 2.3.2 - 2026-12-04
- The panel opens at 430 × 700: wide enough for the Quick Apply Zoom row, without the empty space at the bottom.

## 2.3.1 - 2026-12-03
- Fixed: unticking **Link** had no effect, because the clip's own zoom gang kept X and Y together. Link now switches each clip's zoom gang on or off before applying, and Read from clip picks it up.
- Quick Apply boxes are wider so values are readable; the window opens 400 px wide.
- New **Reset** button puts the boxes back to Zoom 1.000 and 0.0 for the rest.

## 2.3.0 - 2026-12-03
- New **⚡ Quick Apply** section: set Zoom, Position, Rotation and Volume on the selected timeline clips from typed values, per row or all at once, plus **Read from clip** to fill the boxes from the selected clip.

## 2.2.0 - 2026-12-03
- New: **Delete Empty Tracks** (Timeline) deletes empty video and audio tracks; clips and links are untouched, locked tracks are kept.
- Renamed "Remove all unused in timelines" to "Move unused media to" with a bin icon, and "⌫ Disabled Clips" to "⌫ Remove Disabled Clips".
- Removed the General section and the Undo button. Timeline actions still save a `[DR SAK backup]` copy you can switch back to.

## 2.1.1 - 2026-12-03
- Fixed: the panel opened too narrow, clipping the "Remove all unused in timelines | Empty" row until the window was resized. It now opens 360 px wide.

## 2.1.0 - 2026-12-03
- Fixed: Arrange (and Sync → Overwrite) removed everything of a longer clip after the first clip placed over it. The rest is now re-added as its own clip, so the longer clip stays visible between and after the clips on top.
- Headings are bigger, white and have icons (Media Pool, Timeline, Sync, General).
- Media Pool: "Remove all unused in timelines" and "🗑 Empty" share one row; "Stack selected clips at playhead"; "Delete backup timelines" moved here.
- Timeline: "⌫ Disabled Clips" and "+ ⌫ ripple" share one row.

## 2.0.0 - 2026-12-03
- Renamed QuickBar to **DR SAK - edit** (DaVinci Resolve Swiss Army Knife). New Scripts menu entry, files (`DR SAK - edit.py`, `sak_edit_actions.py`), trash bin `_DR SAK Trash` and backup suffix `[DR SAK backup]`. The installer removes the old QuickBar install; old trash and backups are still cleaned up.
- New: Stack selected at playhead, Sync selected to audio (Waveform/Timecode, Stacked/Overwrite), Arrange selected onto one track, Delete backup timelines.
- All timeline-editing buttons share one backup-and-undo mechanism.

## 1.2.0 - 2026-12-03
- Fixed: "Delete disabled clips" failed with "Could not create a backup timeline" on the second run, because the backup name already existed. Later backups are now numbered (`<name> [QuickBar backup] 2`, `3`, ...).
- Numbers in status messages are shown in white; the rest stays teal.

## 1.1.0 - 2026-12-03
- Removed the "Remove unused (current timeline)" button.
- Status and warning messages at the bottom of the panel are now teal.
- Empty QuickBar Trash confirm message notes the clips remain in their source folder on disk.
- Version number shown in the window title.

## 1.0.0
- First release: Remove unused (all timelines / current timeline), Empty QuickBar Trash, Delete disabled clips (+ ripple), Undo last.
