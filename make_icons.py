"""Draws the panel's icons into icons/. Dev-only (needs Pillow); the PNGs are shipped.

    python make_icons.py
"""
import os

from PIL import Image, ImageDraw

SIZE = 32          # shipped size (shown at 16 px, so it stays sharp on high-DPI)
SCALE = 8          # supersampling for smooth edges
WHITE = (255, 255, 255, 255)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")


def canvas():
    img = Image.new("RGBA", (SIZE * SCALE, SIZE * SCALE), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def s(*v):
    return [x * SCALE for x in v]


def save(img, name):
    img.resize((SIZE, SIZE), Image.LANCZOS).save(os.path.join(OUT, name))


def media_pool():
    # Bin folder with a film frame inside.
    img, d = canvas()
    w = 2.2 * SCALE
    d.line(s(3, 9, 3, 27, 29, 27, 29, 11, 15, 11, 12, 7, 4, 7, 3, 9), fill=WHITE, width=int(w), joint="curve")
    d.rectangle(s(10, 15, 22, 23), outline=WHITE, width=int(1.8 * SCALE))
    for y in (16.5, 19.5, 21.5):
        d.rectangle(s(11, y - 0.6, 12.2, y + 0.6), fill=WHITE)
        d.rectangle(s(19.8, y - 0.6, 21, y + 0.6), fill=WHITE)
    save(img, "media_pool.png")


def timeline():
    # Edit page glyph: clip bars stacked on tracks, with a playhead.
    img, d = canvas()
    r = 1.2 * SCALE
    d.rounded_rectangle(s(3, 6, 17, 11), radius=r, fill=WHITE)
    d.rounded_rectangle(s(9, 14, 29, 19), radius=r, fill=WHITE)
    d.rounded_rectangle(s(3, 22, 13, 27), radius=r, fill=WHITE)
    d.rounded_rectangle(s(16, 22, 25, 27), radius=r, fill=WHITE)
    d.line(s(21, 3, 21, 12), fill=WHITE, width=int(2 * SCALE))
    save(img, "timeline.png")


def sync():
    # Two waveforms lined up on a shared sync line.
    img, d = canvas()
    w = int(2 * SCALE)
    for cy, heights in ((10, (2, 5, 3, 6, 2, 4, 1)), (23, (1, 4, 2, 6, 3, 5, 2))):
        for i, h in enumerate(heights):
            x = 6 + i * 3.4
            d.line(s(x, cy - h * 0.75, x, cy + h * 0.75), fill=WHITE, width=w)
    d.line(s(16, 2, 16, 30), fill=WHITE, width=int(1.4 * SCALE))
    save(img, "sync.png")


def bolt():
    # Lightning bolt for Quick Apply.
    img, d = canvas()
    d.polygon([(x * SCALE, y * SCALE) for x, y in
               ((18, 2), (6, 18), (14.5, 18), (12, 30), (26, 13), (17.5, 13), (21, 2))], fill=WHITE)
    save(img, "bolt.png")


def trash():
    # Trash can with lid.
    img, d = canvas()
    w = int(2.2 * SCALE)
    d.line(s(5, 8, 27, 8), fill=WHITE, width=w)
    d.line(s(12, 8, 13, 4, 19, 4, 20, 8), fill=WHITE, width=w, joint="curve")
    d.line(s(8, 8, 9.5, 28, 22.5, 28, 24, 8), fill=WHITE, width=w, joint="curve")
    for x in (13, 16, 19):
        d.line(s(x, 12, x, 24), fill=WHITE, width=int(1.6 * SCALE))
    save(img, "trash.png")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for draw in (media_pool, timeline, sync, bolt, trash):
        draw()
    print("Wrote icons to", OUT)
