"""DR SAK - edit (DaVinci Resolve Swiss Army Knife) - a floating panel of
one-click edit actions for DaVinci Resolve.

Run from Workspace > Scripts > DR SAK - edit. Buttons are defined in
sak_edit_actions.py.
"""
import html
import importlib
import os
import re
import sys
import traceback

__version__ = "2.3.2"  # bump on every change and add a CHANGELOG.md entry
LIB_DIR = os.path.join(os.environ["APPDATA"], "Blackmagic Design", "DaVinci Resolve", "Support", "Fusion", "DR SAK")
ICON_DIR = os.path.join(LIB_DIR, "icons")
STATUS_STYLE = "color: #4FD1C5;"  # teal, readable on Resolve's dark grey
GROUP_ICONS = {"Media Pool": "media_pool.png", "Timeline": "timeline.png", "Sync": "sync.png", "Quick Apply": "bolt.png"}
# Quick Apply rows: (row id, label, fields from qa.QUICK_FIELDS, unit, default text)
QUICK_ROWS = [("zoom", "Zoom", ["zoom_x", "zoom_y"], "", "1.000"),
              ("pos", "Position", ["pos_x", "pos_y"], "", "0.0"),
              ("rotation", "Rotation", ["rotation"], "°", "0.0"),
              ("volume", "Volume", ["volume"], "dB", "0.0")]

try:
    resolve
except NameError:
    import DaVinciResolveScript as dvr
    resolve = dvr.scriptapp("Resolve")
try:
    bmd
except NameError:
    import DaVinciResolveScript as bmd

if LIB_DIR not in sys.path:
    sys.path.insert(0, LIB_DIR)
import sak_edit_actions as qa
importlib.reload(qa)  # Resolve keeps the interpreter alive; pick up edits on every launch

ui = resolve.Fusion().UIManager
dispatcher = bmd.UIDispatcher(ui)

pending = {"run": None}


def icon_path(name):
    path = os.path.join(ICON_DIR, name)
    return path if os.path.isfile(path) else None  # missing icons fall back to text only


def header(text):
    icon = icon_path(GROUP_ICONS.get(text, ""))
    img = '<img src="%s" width="16" height="16">&nbsp;' % icon.replace("\\", "/") if icon else ""
    return ui.Label({"Text": "<span>%s%s</span>" % (img, html.escape(text)), "Weight": 0,
                     "StyleSheet": "color: #FFFFFF;", "Font": ui.Font({"PixelSize": 17, "Bold": True})})


def action_button(action):
    props = {"ID": "act_" + action["id"], "Text": action["label"], "Weight": 0}
    icon = icon_path(action.get("icon", ""))
    if icon:
        props.update({"Icon": ui.Icon({"File": icon}), "IconSize": [16, 16]})
    return ui.Button(props)


def quick_apply_rows():
    rows = [header("Quick Apply"),
            ui.Label({"Text": "Applies to the clips selected in the timeline.", "Weight": 0,
                      "StyleSheet": "color: #8b8b93;"})]
    for row_id, label, fields, unit, default in QUICK_ROWS:
        cells = [ui.Label({"Text": label, "Weight": 0, "MinimumSize": [62, 0]})]
        for field in fields:
            if len(fields) > 1:
                cells.append(ui.Label({"Text": field[-1].upper(), "Weight": 0}))
            cells.append(ui.LineEdit({"ID": "qa_" + field, "Text": default, "Weight": 0, "MinimumSize": [72, 26], "MaximumSize": [72, 26]}))
        if unit:
            cells.append(ui.Label({"Text": unit, "Weight": 0}))
        if row_id == "zoom":
            cells.append(ui.CheckBox({"ID": "qa_zoom_link", "Text": "Link", "Checked": True, "Weight": 0}))
        cells += [ui.HGap(0, 1), ui.Button({"ID": "qa_apply_" + row_id, "Text": "Apply", "Weight": 0})]
        rows.append(ui.HGroup({"Weight": 0}, cells))
    rows.append(ui.HGroup({"Weight": 0}, [
        ui.Button({"ID": "qa_apply_all", "Text": "Apply all to selected clips"}),
        ui.Button({"ID": "qa_read", "Text": "Read from clip", "Weight": 0}),
        ui.Button({"ID": "qa_reset", "Text": "Reset", "Weight": 0}),
    ]))
    return rows


def build_layout():
    rows = []
    group = row = None
    for action in qa.ACTIONS:
        if action["group"] != group:
            group = action["group"]
            rows.append(header(group))
        for i, (name, _) in enumerate(action.get("options", [])):
            rows.append(ui.HGroup({"Weight": 0}, [
                ui.Label({"Text": name, "Weight": 0, "MinimumSize": [70, 0]}),
                ui.ComboBox({"ID": "opt_%s_%d" % (action["id"], i)}),
            ]))
        if action.get("row") and action.get("row") == row:
            rows[-1].append(action_button(action))  # same row as the previous button
        elif action.get("row"):
            rows.append([action_button(action)])
        else:
            rows.append(action_button(action))
        row = action.get("row")
    rows = [ui.HGroup({"Weight": 0}, r) if isinstance(r, list) else r for r in rows]
    rows += quick_apply_rows()
    rows += [
        ui.VGap(6),
        ui.Label({"ID": "Status", "Text": "Ready.", "WordWrap": True, "Weight": 1, "StyleSheet": STATUS_STYLE, "Alignment": {"AlignTop": True}}),
        ui.HGroup({"Weight": 0}, [
            ui.Button({"ID": "Confirm", "Text": "Confirm", "Enabled": False}),
            ui.Button({"ID": "Cancel", "Text": "Cancel", "Enabled": False}),
        ]),
    ]
    return ui.VGroup({"Spacing": 4}, rows)


win = dispatcher.AddWindow({
    "ID": "SakEditWin",
    "WindowTitle": "DR SAK - edit v" + __version__,
    "Geometry": [120, 120, 430, 700],  # wide enough for the widest button row; Resolve won't re-fit until a resize
    "WindowFlags": {"Window": True, "WindowStaysOnTopHint": True},
}, build_layout())
items = win.GetItems()
for action in qa.ACTIONS:
    for i, (_, choices) in enumerate(action.get("options", [])):
        items["opt_%s_%d" % (action["id"], i)].AddItems(choices)


def set_status(text):
    # Leading <span> makes Qt render rich text; numbers stand out in white.
    body = re.sub(r"\d+", lambda m: '<span style="color: #FFFFFF;">%s</span>' % m.group(), html.escape(text, quote=False))
    items["Status"].Text = "<span>%s</span>" % body


def set_pending(run):
    pending["run"] = run
    items["Confirm"].Enabled = run is not None
    items["Cancel"].Enabled = run is not None


def safely(fn):
    """Run fn, turning errors into a status message. Returns fn's result or None."""
    try:
        return fn()
    except qa.SakError as e:
        set_status(str(e))
    except Exception as e:
        traceback.print_exc()
        set_status("Error: %s (details in Workspace > Console)" % e)
    return None


def make_action_handler(action):
    def handler(ev):
        set_pending(None)
        if "options" in action:
            chosen = {name: items["opt_%s_%d" % (action["id"], i)].CurrentText
                      for i, (name, _) in enumerate(action["options"])}
            result = safely(lambda: action["plan"](resolve, chosen))
        else:
            result = safely(lambda: action["plan"](resolve))
        if isinstance(result, str):
            set_status(result)
        elif result:
            message, run = result
            set_status(message)
            set_pending(run)
    return handler


def on_confirm(ev):
    run = pending["run"]
    set_pending(None)
    status = safely(run)
    if status:
        set_status(status)


def on_cancel(ev):
    set_pending(None)
    set_status("Cancelled.")


def quick_values(fields):
    values = {}
    for field in fields:
        text = items["qa_" + field].Text.strip()
        try:
            values[field] = float(text)
        except ValueError:
            raise qa.SakError("%s: '%s' is not a number." % (qa.QUICK_FIELDS[field][2], text))
    if "zoom_y" in values and items["qa_zoom_link"].Checked:
        values["zoom_y"] = values["zoom_x"]
    return values


def make_quick_apply_handler(fields):
    def handler(ev):
        set_pending(None)
        linked = items["qa_zoom_link"].Checked if "zoom_x" in fields else None
        status = safely(lambda: qa.quick_apply(resolve, quick_values(fields), linked))
        if status:
            set_status(status)
    return handler


def on_quick_read(ev):
    set_pending(None)
    result = safely(lambda: qa.read_clip_values(resolve))
    if not result:
        return
    values, linked, status = result
    for field, value in values.items():
        items["qa_" + field].Text = qa.QUICK_FIELDS[field][3] % value
    if linked is not None:
        items["qa_zoom_link"].Checked = linked
    set_status(status)


def on_quick_reset(ev):
    for _, _, fields, _, default in QUICK_ROWS:
        for field in fields:
            items["qa_" + field].Text = default
    items["qa_zoom_link"].Checked = True
    set_status("Quick Apply boxes reset (Zoom 1.000, the rest 0.0). Nothing applied yet.")


def on_close(ev):
    dispatcher.ExitLoop()


for action in qa.ACTIONS:
    getattr(win.On, "act_" + action["id"]).Clicked = make_action_handler(action)
for row_id, _, fields, _, _ in QUICK_ROWS:
    getattr(win.On, "qa_apply_" + row_id).Clicked = make_quick_apply_handler(fields)
win.On.qa_apply_all.Clicked = make_quick_apply_handler([f for row in QUICK_ROWS for f in row[2]])
win.On.qa_read.Clicked = on_quick_read
win.On.qa_reset.Clicked = on_quick_reset
win.On.Confirm.Clicked = on_confirm
win.On.Cancel.Clicked = on_cancel
win.On.SakEditWin.Close = on_close

win.Show()
dispatcher.RunLoop()
win.Hide()
