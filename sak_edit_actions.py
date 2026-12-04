"""DR SAK - edit actions.

Each entry in ACTIONS is one button. To add a button, write a `plan` function
and add an entry to ACTIONS.

    plan(resolve) -> (message, run) | str
    plan(resolve, options) -> ...   when the entry has "options"
        Inspects the project without changing it. Return a plain string to just
        show a status message (e.g. "Nothing to remove"), or a confirm message
        plus a `run` callable that does the work once the user confirms.
        `options` maps each option name to the choice picked in the panel.

    run() -> status
        Does the work and returns the status message.

Quick Apply (quick_apply, read_clip_values) is not in ACTIONS: the panel's own
rows call it directly.

Optional entry keys:
    "options": [(name, [choices...]), ...]   drop-downs shown above the button
    "row": name                              consecutive entries with the same row share one line
    "icon": "file.png"                       icon from the icons folder, shown before the label
"""
import math

TRASH_BIN = "_DR SAK Trash"
BACKUP_SUFFIX = " [DR SAK backup]"
# Names used before the rename, so leftovers can still be cleaned up.
LEGACY_TRASH_BIN = "_QuickBar Trash"
LEGACY_BACKUP_SUFFIX = " [QuickBar backup]"
TRACK_TYPES = ("video", "audio", "subtitle")


class SakError(Exception):
    """Expected problem (no project, no timeline...) shown to the user as-is."""


# ---------------------------------------------------------------- helpers

def get_project(resolve):
    project = resolve.GetProjectManager().GetCurrentProject()
    if not project:
        raise SakError("No project open.")
    return project


def get_timeline(project):
    timeline = project.GetCurrentTimeline()
    if not timeline:
        raise SakError("No timeline open.")
    return timeline


def all_timelines(project):
    return [project.GetTimelineByIndex(i) for i in range(1, project.GetTimelineCount() + 1)]


def unique_timeline_name(project, base):
    # Resolve refuses to duplicate a timeline onto a name that already exists.
    names = {t.GetName() for t in all_timelines(project)}
    name, n = base, 2
    while name in names:
        name = "%s %d" % (base, n)
        n += 1
    return name


def timeline_items(timeline):
    for track_type in TRACK_TYPES:
        for index in range(1, timeline.GetTrackCount(track_type) + 1):
            for item in timeline.GetItemListInTrack(track_type, index) or []:
                yield item


def used_clip_ids(timelines):
    used = set()
    for timeline in timelines:
        for item in timeline_items(timeline):
            clip = item.GetMediaPoolItem()
            if clip:
                used.add(clip.GetUniqueId())
    return used


def walk_folders(folder):
    yield folder
    for sub in folder.GetSubFolderList() or []:
        yield from walk_folders(sub)


def trash_bins(media_pool):
    root = media_pool.GetRootFolder()
    return [sub for sub in root.GetSubFolderList() or [] if sub.GetName() in (TRASH_BIN, LEGACY_TRASH_BIN)]


def find_trash(media_pool):
    for bin_ in trash_bins(media_pool):
        if bin_.GetName() == TRASH_BIN:
            return bin_
    trash = media_pool.AddSubFolder(media_pool.GetRootFolder(), TRASH_BIN)
    if not trash:
        raise SakError("Could not create the '%s' bin." % TRASH_BIN)
    return trash


def is_timeline_clip(clip):
    return "timeline" in (clip.GetClipProperty("Type") or "").lower()


def plural(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def with_backup(project, timeline, change):
    """Back up `timeline`, then run change() -> status.

    The backup stays as a safety net the user can switch back to. If the change
    fails, the backup is swapped in under the original name."""
    media_pool = project.GetMediaPool()
    name = timeline.GetName()
    backup = timeline.DuplicateTimeline(unique_timeline_name(project, name + BACKUP_SUFFIX))
    if not backup:
        raise SakError("Could not create a backup timeline; nothing changed.")
    project.SetCurrentTimeline(timeline)

    try:
        return change()
    except Exception:
        project.SetCurrentTimeline(backup)
        media_pool.DeleteTimelines([timeline])
        backup.SetName(name)
        raise


# ---------------------------------------------------------------- track helpers

def item_id(item):
    return item.GetUniqueId()


def items_on_track(timeline, track_type, index):
    return timeline.GetItemListInTrack(track_type, index) or []


def range_free(timeline, track_type, index, start, end, ignore=()):
    return not any(item.GetStart() < end and item.GetEnd() > start and item_id(item) not in ignore
                   for item in items_on_track(timeline, track_type, index))


def add_track(timeline, track_type, subtype=None):
    ok = timeline.AddTrack(track_type, subtype) if subtype else timeline.AddTrack(track_type)
    if not ok:
        raise SakError("Could not add a new %s track." % track_type)
    return timeline.GetTrackCount(track_type)


def find_free_track(timeline, track_type, start, end, min_index, ignore=(), subtype=None):
    """Lowest track >= min_index with [start, end) free; adds a track if none is."""
    for index in range(max(min_index, 1), timeline.GetTrackCount(track_type) + 1):
        if range_free(timeline, track_type, index, start, end, ignore):
            return index
    return add_track(timeline, track_type, subtype)


def tail_source(item, timeline_fps):
    """(clip, source start, source end, clip frames per timeline frame) needed to
    re-create part of `item`, or None for items without media or with a speed change."""
    clip = item.GetMediaPoolItem()
    if not clip:
        return None
    try:
        clip_fps = float(clip.GetClipProperty("FPS") or 0) or timeline_fps
    except ValueError:
        clip_fps = timeline_fps
    ratio = clip_fps / timeline_fps
    src_start, src_end = item.GetSourceStartFrame(), item.GetSourceEndFrame()
    if abs((src_end - src_start) - (item.GetEnd() - item.GetStart()) * ratio) > 1:
        return None
    return clip, src_start, src_end, ratio


def recreate_tail(timeline, media_pool, item, source, track_type, index, cut, b):
    """Re-add `item`'s part from timeline frame `cut` to `b` as a new clip (there is no split API)."""
    clip, src_start, src_end, ratio = source
    src_in = src_start + (cut - item.GetStart()) * ratio
    tail = (media_pool.AppendToTimeline([{
        "mediaPoolItem": clip, "startFrame": src_in, "endFrame": src_end - 1,
        "mediaType": 1 if track_type == "video" else 2, "trackIndex": index, "recordFrame": cut,
    }]) or [None])[0]
    if not tail:
        return False
    if tail.GetEnd() != b:  # endFrame inclusive/exclusive differs between versions; pin it
        tail.SetEnd(b, False, False)
    attrs = "allVideoAttributes" if track_type == "video" else "allAudioAttributes"
    item.CopyAttributes([tail], {attrs: True, "allClipAttributes": True})
    return True


def clear_range(timeline, media_pool, track_type, index, start, end, keep=()):
    """Overwrite-style: empty [start, end) on a track by deleting or trimming clips.

    A clip spanning the whole range is cut at `start` and its part after `end` is
    re-created as a new clip. Returns how many such tails could not be kept."""
    fps = frame_rate(timeline)
    doomed, lost = [], 0
    for item in items_on_track(timeline, track_type, index):
        a, b = item.GetStart(), item.GetEnd()
        if item_id(item) in keep or b <= start or a >= end:
            continue
        if a >= start and b <= end:
            doomed.append(item)
        elif a < start:
            source = tail_source(item, fps) if b > end else None
            if not item.SetEnd(start, False, False):
                raise SakError("Could not trim a clip on %s %d." % (track_type, index))
            if b > end and not (source and recreate_tail(timeline, media_pool, item, source, track_type, index, end, b)):
                lost += 1
        elif not item.SetStart(end, False, False):
            raise SakError("Could not trim a clip on %s %d." % (track_type, index))
    if doomed and not timeline.DeleteClips(doomed, False):
        raise SakError("Could not remove clips on %s %d." % (track_type, index))
    return lost


def lost_note(lost):
    return " %s could not be kept (titles, generators or speed-changed clips)." % plural(lost, "clip tail") if lost else ""


def move_item(item, position):
    if not item.SetPosition(position, False):
        raise SakError("Resolve refused to move '%s'." % item.GetName())


def track_of(item):
    track_type, index = item.GetTrackTypeAndIndex()
    return track_type, int(index)


def frame_rate(timeline):
    rate = timeline.GetSettings()["timelineFrameRate"]
    return float(str(rate).split()[0])


def tc_to_frames(tc, fps):
    h, m, s, f = (int(p) for p in tc.replace(";", ":").replace(".", ":").split(":"))
    base = int(round(fps))
    frames = ((h * 3600 + m * 60 + s) * base) + f
    if ";" in tc:  # drop-frame
        drop = int(round(fps * 0.066666))
        minutes = h * 60 + m
        frames -= drop * (minutes - minutes // 10)
    return frames


def clip_length(clip, timeline_fps):
    """Clip length in timeline frames."""
    frames = int(clip.GetClipProperty("Frames") or 0)
    try:
        clip_fps = float(clip.GetClipProperty("FPS") or 0)
    except ValueError:
        clip_fps = 0
    return int(math.ceil(frames * timeline_fps / clip_fps)) if clip_fps else frames


# ---------------------------------------------------------------- media pool

def plan_remove_unused_all(resolve):
    project = get_project(resolve)
    media_pool = project.GetMediaPool()
    used = used_clip_ids(all_timelines(project))

    trash_ids = {b.GetUniqueId() for b in trash_bins(media_pool)}
    unused = []  # (clip, original folder)
    for folder in walk_folders(media_pool.GetRootFolder()):
        if folder.GetUniqueId() in trash_ids:
            continue
        for clip in folder.GetClipList() or []:
            if clip.GetUniqueId() not in used and not is_timeline_clip(clip):
                unused.append((clip, folder))

    if not unused:
        return "Nothing to remove: every clip is used in a timeline."

    def run():
        if not media_pool.MoveClips([clip for clip, _ in unused], find_trash(media_pool)):
            raise SakError("Resolve refused to move the clips.")
        return "Moved %s to '%s'." % (plural(len(unused), "clip"), TRASH_BIN)

    return ("Move %s not used in any timeline to '%s'?" % (plural(len(unused), "clip"), TRASH_BIN), run)


def plan_empty_trash(resolve):
    project = get_project(resolve)
    media_pool = project.GetMediaPool()
    clips = [clip for bin_ in trash_bins(media_pool) for clip in bin_.GetClipList() or []]
    if not clips:
        return "'%s' is empty." % TRASH_BIN

    # A trashed clip may have been put back into a timeline since; deleting it
    # would punch holes in that timeline, so keep it.
    used = used_clip_ids(all_timelines(project))
    doomed = [c for c in clips if c.GetUniqueId() not in used]
    kept = len(clips) - len(doomed)
    kept_note = " %s still used in a timeline will be kept." % plural(kept, "clip") if kept else ""
    if not doomed:
        return "Nothing deleted: %s in '%s' still used in a timeline." % (plural(kept, "clip"), TRASH_BIN)

    def run():
        if not media_pool.DeleteClips(doomed):
            raise SakError("Resolve refused to delete the clips.")
        return "Permanently deleted %s.%s" % (plural(len(doomed), "clip"), kept_note)

    return ("PERMANENTLY delete %s from the project? This cannot be undone. "
            "(clips remain in file source folder)%s" % (plural(len(doomed), "clip"), kept_note), run)


# ---------------------------------------------------------------- timeline

def _plan_delete_disabled(resolve, ripple):
    project = get_project(resolve)
    timeline = get_timeline(project)
    disabled = [item for item in timeline_items(timeline) if not item.GetClipEnabled()]
    if not disabled:
        return "No disabled clips in '%s'." % timeline.GetName()

    def run():
        def change():
            if not timeline.DeleteClips(disabled, ripple):
                raise SakError("Resolve refused to delete the clips.")
            return "Deleted %s from '%s'." % (plural(len(disabled), "disabled clip"), timeline.GetName())
        return with_backup(project, timeline, change)

    how = " and close the gaps (ripple)" if ripple else ""
    return ("Delete %s from '%s'%s?" % (plural(len(disabled), "disabled clip"), timeline.GetName(), how), run)


def plan_delete_disabled(resolve):
    return _plan_delete_disabled(resolve, ripple=False)


def plan_delete_disabled_ripple(resolve):
    return _plan_delete_disabled(resolve, ripple=True)


def plan_stack_media(resolve):
    project = get_project(resolve)
    media_pool = project.GetMediaPool()
    timeline = get_timeline(project)
    clips = media_pool.GetSelectedClips() or []
    if not clips:
        return "Select clips in the Media Pool first (click the one you want on top first)."

    def run():
        def change():
            fps = frame_rate(timeline)
            start = tc_to_frames(timeline.GetCurrentTimecode(), fps)
            next_video = next_audio = 1
            # Last clicked goes lowest, so the first clicked ends up on top.
            for clip in reversed(clips):
                clip_type = clip.GetClipProperty("Type") or ""
                end = start + clip_length(clip, fps)
                placed = []
                if "Video" in clip_type or "Audio" not in clip_type:
                    track = find_free_track(timeline, "video", start, end, next_video)
                    next_video = track + 1
                    placed += media_pool.AppendToTimeline([{"mediaPoolItem": clip, "mediaType": 1,
                                                            "trackIndex": track, "recordFrame": start}]) or []
                if "Audio" in clip_type:
                    track = find_free_track(timeline, "audio", start, end, next_audio, subtype="stereo")
                    next_audio = track + 1
                    placed += media_pool.AppendToTimeline([{"mediaPoolItem": clip, "mediaType": 2,
                                                            "trackIndex": track, "recordFrame": start}]) or []
                if not placed:
                    raise SakError("Resolve refused to add '%s' to the timeline." % clip.GetName())
                if len(placed) > 1:
                    timeline.SetClipsLinked(placed, True)
            return "Stacked %s at the playhead." % plural(len(clips), "clip")
        return with_backup(project, timeline, change)

    return ("Stack %s at the playhead in '%s', one per track (first clicked on top)?"
            % (plural(len(clips), "clip"), timeline.GetName()), run)


def plan_sync_to_audio(resolve, options):
    project = get_project(resolve)
    media_pool = project.GetMediaPool()
    timeline = get_timeline(project)
    selected = timeline.GetSelectedClips() or []

    def has_linked_video(item):
        return any(track_of(linked)[0] == "video" for linked in item.GetLinkedItems() or [])

    refs = [i for i in selected if track_of(i)[0] == "audio" and not has_linked_video(i)]
    if len(refs) != 1:
        return ("Select exactly one audio-only clip to sync to (found %d), plus the clips to line up with it."
                % len(refs))
    ref = refs[0]
    movers, seen = [], {item_id(ref)}
    for item in selected + [l for i in selected if track_of(i)[0] == "video" for l in i.GetLinkedItems() or []]:
        if item_id(item) not in seen and track_of(item)[0] in ("video", "audio"):
            seen.add(item_id(item))
            movers.append(item)
    if not movers:
        return "Select the clips to sync as well as the audio clip."

    waveform = options["Method"] == "Waveform"
    stacked = options["Placement"] == "Stacked"

    def run():
        def change():
            ref_start = ref.GetStart()
            original = {item_id(m): track_of(m) for m in movers}

            # Give every mover its own empty track; Resolve won't align clips sharing one.
            temp = {"video": [], "audio": []}
            for m in movers:
                track_type, index = original[item_id(m)]
                subtype = timeline.GetTrackSubType("audio", index) if track_type == "audio" else None
                new_index = add_track(timeline, track_type, subtype)
                temp[track_type].append(new_index)
                move_item(m, {"trackIndex": new_index})

            using = resolve.AUTO_ALIGN_CLIPS_USING_WAVEFORM if waveform else resolve.AUTO_ALIGN_CLIPS_USING_TIMECODE
            if not timeline.AutoAlignClips([ref] + movers, {"SyncUsing": using}):
                raise SakError("Resolve could not align the clips (%s)." % options["Method"].lower())

            lost = 0
            delta = ref.GetStart() - ref_start
            if delta:  # keep the reference where it was
                for item in [ref] + movers:
                    move_item(item, {"startFrame": item.GetStart() - delta})

            for m in sorted(movers, key=lambda m: original[item_id(m)][1]):
                track_type, index = original[item_id(m)]
                start, end = m.GetStart(), m.GetEnd()
                if stacked:
                    subtype = timeline.GetTrackSubType("audio", index) if track_type == "audio" else None
                    dest = find_free_track(timeline, track_type, start, end, index, {item_id(m)}, subtype)
                else:
                    dest = index
                    lost += clear_range(timeline, media_pool, track_type, dest, start, end, keep={item_id(ref), item_id(m)})
                if dest != track_of(m)[1]:
                    move_item(m, {"trackIndex": dest, "startFrame": start})

            for track_type, indexes in temp.items():
                for index in sorted(indexes, reverse=True):
                    if not items_on_track(timeline, track_type, index):
                        timeline.DeleteTrack(track_type, index)
            return "Synced %s to '%s' (%s, %s).%s" % (plural(len(movers), "clip"), ref.GetName(),
                                                      options["Method"].lower(), options["Placement"].lower(), lost_note(lost))
        return with_backup(project, timeline, change)

    return ("Sync %s to '%s' by %s, %s?" % (plural(len(movers), "clip"), ref.GetName(),
                                            options["Method"].lower(), options["Placement"].lower()), run)


def plan_arrange_one_track(resolve):
    project = get_project(resolve)
    media_pool = project.GetMediaPool()
    timeline = get_timeline(project)
    by_type = {"video": [], "audio": []}
    for item in timeline.GetSelectedClips() or []:
        track_type = track_of(item)[0]
        if track_type in by_type:
            by_type[track_type].append(item)
    count = len(by_type["video"]) + len(by_type["audio"])
    if count < 2:
        return "Select at least 2 clips in the timeline to arrange onto one track."

    def run():
        def change():
            lost = 0
            for track_type, items in by_type.items():
                if not items:
                    continue
                # Lowest track first, so clips from higher tracks overwrite (as seen in the viewer).
                items.sort(key=lambda i: (track_of(i)[1], i.GetStart()))
                subtype = timeline.GetTrackSubType("audio", track_of(items[0])[1]) if track_type == "audio" else None
                dest = add_track(timeline, track_type, subtype)
                for item in items:
                    start, end = item.GetStart(), item.GetEnd()
                    lost += clear_range(timeline, media_pool, track_type, dest, start, end, keep={item_id(item)})
                    move_item(item, {"trackIndex": dest, "startFrame": start})
            return "Arranged %s onto one track per type.%s" % (plural(count, "clip"), lost_note(lost))
        return with_backup(project, timeline, change)

    return ("Move %s onto a new track (higher tracks overwrite lower ones, timings unchanged)?"
            % plural(count, "clip"), run)


def plan_delete_backups(resolve):
    project = get_project(resolve)
    media_pool = project.GetMediaPool()
    current = project.GetCurrentTimeline()
    current_id = current.GetUniqueId() if current else None
    backups = [t for t in all_timelines(project)
               if (BACKUP_SUFFIX in t.GetName() or LEGACY_BACKUP_SUFFIX in t.GetName())
               and t.GetUniqueId() != current_id]
    if not backups:
        return "No backup timelines to delete."

    def run():
        if not media_pool.DeleteTimelines(backups):
            raise SakError("Resolve refused to delete the backup timelines.")
        return "Deleted %s." % plural(len(backups), "backup timeline")

    return ("PERMANENTLY delete %s? This cannot be undone."
            % plural(len(backups), "backup timeline"), run)


def empty_tracks(timeline, track_type):
    """Empty, unlocked tracks, highest first. Keeps track 1 if every track is empty
    (a timeline needs at least one)."""
    count = timeline.GetTrackCount(track_type)
    empty = [i for i in range(count, 0, -1)
             if not items_on_track(timeline, track_type, i) and not timeline.GetIsTrackLocked(track_type, i)]
    return empty[:count - 1] if len(empty) == count else empty


def plan_delete_empty_tracks(resolve):
    project = get_project(resolve)
    timeline = get_timeline(project)
    empty = {t: empty_tracks(timeline, t) for t in ("video", "audio")}
    if not empty["video"] and not empty["audio"]:
        return "No empty video or audio tracks in '%s'." % timeline.GetName()

    def run():
        def change():
            # Highest index first, so the remaining indexes stay valid. Clips (and their
            # links) are untouched; tracks above just shift down.
            for track_type, indexes in empty.items():
                for index in indexes:
                    if not timeline.DeleteTrack(track_type, index):
                        raise SakError("Resolve refused to delete %s track %d." % (track_type, index))
            return "Deleted %s and %s." % (plural(len(empty["video"]), "empty video track"),
                                           plural(len(empty["audio"]), "empty audio track"))
        return with_backup(project, timeline, change)

    return ("Delete %s and %s from '%s'? Locked tracks are kept." % (
        plural(len(empty["video"]), "empty video track"), plural(len(empty["audio"]), "empty audio track"),
        timeline.GetName()), run)


# ---------------------------------------------------------------- quick apply
# Not buttons in ACTIONS: the panel's Quick Apply rows call these directly and
# apply at once (no confirm, no backup: they only change clip property values).

QUICK_FIELDS = {  # panel field -> (TimelineItem property, track type, label, format)
    "zoom_x": ("ZoomX", "video", "Zoom X", "%.3f"),
    "zoom_y": ("ZoomY", "video", "Zoom Y", "%.3f"),
    "pos_x": ("Pan", "video", "Position X", "%.1f"),
    "pos_y": ("Tilt", "video", "Position Y", "%.1f"),
    "rotation": ("RotationAngle", "video", "Rotation", "%.1f"),
    "volume": ("AudioVolume", "audio", "Volume", "%.1f"),
}


def quick_targets(timeline):
    """Selected timeline items plus their linked items, by track type."""
    targets, seen = {"video": [], "audio": []}, set()
    for item in timeline.GetSelectedClips() or []:
        for i in [item] + list(item.GetLinkedItems() or []):
            track_type = track_of(i)[0]
            if track_type in targets and item_id(i) not in seen:
                seen.add(item_id(i))
                targets[track_type].append(i)
    if not targets["video"] and not targets["audio"]:
        raise SakError("Select clips in the timeline first.")
    return targets


def quick_apply(resolve, values, zoom_linked=None):
    """Set {field: number} on the selected clips. Returns the status message.

    zoom_linked sets each clip's zoom gang first: while a clip's gang is on,
    Resolve keeps Zoom Y equal to Zoom X whatever is sent."""
    timeline = get_timeline(get_project(resolve))
    targets = quick_targets(timeline)
    if zoom_linked is not None and ("zoom_x" in values or "zoom_y" in values):
        for item in targets["video"]:
            item.SetProperties({"ZoomGang": bool(zoom_linked)})
    props, done = {"video": {}, "audio": {}}, []
    for field, value in values.items():
        prop, track_type, label, fmt = QUICK_FIELDS[field]
        props[track_type][prop] = value
        done.append("%s %s" % (label, fmt % value))
    for track_type, changes in props.items():
        if not changes:
            continue
        if not targets[track_type]:
            raise SakError("No %s clips selected for %s." % (track_type, ", ".join(
                QUICK_FIELDS[f][2] for f in values if QUICK_FIELDS[f][1] == track_type)))
        failed = [i for i in targets[track_type] if not i.SetProperties(changes)]
        if failed:
            raise SakError("Resolve refused to change %s (value out of range?)." % plural(len(failed), "clip"))
    count = sum(len(targets[t]) for t in props if props[t])
    return "Set %s on %s." % (", ".join(done), plural(count, "clip"))


def read_clip_values(resolve):
    """({field: number}, zoom gang or None, status) from the first selected video and audio clip."""
    timeline = get_timeline(get_project(resolve))
    targets = quick_targets(timeline)
    values, names, linked = {}, [], None
    for track_type in ("video", "audio"):
        if not targets[track_type]:
            continue
        item = targets[track_type][0]
        names.append(item.GetName())
        current = item.GetProperties() or {}
        if track_type == "video" and "ZoomGang" in current:
            linked = bool(current["ZoomGang"])
        for field, (prop, field_type, _, _) in QUICK_FIELDS.items():
            if field_type == track_type and prop in current:
                values[field] = float(current[prop])
    return values, linked, "Read values from '%s'." % "' and '".join(dict.fromkeys(names))


# ---------------------------------------------------------------- registry

ACTIONS = [
    {"id": "unused_all", "group": "Media Pool", "label": "Move unused media to", "icon": "media_pool.png",
     "plan": plan_remove_unused_all, "row": "trash"},
    {"id": "empty_trash", "group": "Media Pool", "label": "Empty", "icon": "trash.png", "plan": plan_empty_trash,
     "row": "trash"},
    {"id": "stack", "group": "Media Pool", "label": "Stack selected clips at playhead", "plan": plan_stack_media},
    {"id": "delete_backups", "group": "Media Pool", "label": "Delete backup timelines", "plan": plan_delete_backups},
    {"id": "disabled", "group": "Timeline", "label": "⌫ Remove Disabled Clips", "plan": plan_delete_disabled,
     "row": "disabled"},
    {"id": "disabled_ripple", "group": "Timeline", "label": "+ ⌫ ripple", "plan": plan_delete_disabled_ripple,
     "row": "disabled"},
    {"id": "arrange", "group": "Timeline", "label": "Arrange selected onto one track", "plan": plan_arrange_one_track},
    {"id": "empty_tracks", "group": "Timeline", "label": "Delete Empty Tracks", "plan": plan_delete_empty_tracks},
    {"id": "sync", "group": "Sync", "label": "Sync selected to audio", "plan": plan_sync_to_audio,
     "options": [("Method", ["Waveform", "Timecode"]), ("Placement", ["Stacked", "Overwrite"])]},
]
