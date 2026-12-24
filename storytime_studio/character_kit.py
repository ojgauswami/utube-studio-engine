"""Modular 2D cartoon character starter kit (Rhubarb-standard mouths, eyes, bodies, hands).

Generates crisp, supersampled transparent PNG layers you can use immediately or
replace 1-for-1 with your own hand-drawn PNGs in the same folder structure.
"""

from pathlib import Path
from PIL import Image, ImageDraw

BODY_POSES = ("neutral", "leaning", "slouching")
EYE_STATES = ("normal", "shocked", "angry", "deadpan", "crying")
MOUTH_SHAPES = ("X", "A", "B", "C", "D", "E", "F")
HAND_POSES = ("down", "pointing", "facepalm", "shrug")

CANVAS_SIZE = (800, 900)
OUTLINE = (18, 20, 26, 255)
SKIN = (246, 206, 172, 255)
SHIRT = (38, 128, 235, 255)
SHIRT_SHADE = (25, 96, 185, 255)
HAIR = (28, 28, 36, 255)


def _new_layer():
    return Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))


def _draw_body(pose):
    img = _new_layer()
    d = ImageDraw.Draw(img)
    lean_x = 34 if pose == "leaning" else 0
    slouch_y = 32 if pose == "slouching" else 0

    # Torso / hoodie
    torso = [
        (255 + lean_x, 515 + slouch_y),
        (545 + lean_x, 515 + slouch_y),
        (585, 895),
        (215, 895),
    ]
    d.polygon(torso, fill=SHIRT, outline=OUTLINE)
    d.line(torso + [torso[0]], fill=OUTLINE, width=10)
    d.polygon([(400 + lean_x, 520 + slouch_y), (545 + lean_x, 520 + slouch_y), (578, 895), (430, 895)], fill=SHIRT_SHADE)
    d.line(torso + [torso[0]], fill=OUTLINE, width=10)

    # Neck
    d.rectangle([365 + lean_x, 455 + slouch_y, 435 + lean_x, 530 + slouch_y], fill=SKIN, outline=OUTLINE, width=9)

    # Head (bold cartoon oval)
    hx, hy = 400 + lean_x, 305 + slouch_y
    d.ellipse([hx - 165, hy - 180, hx + 165, hy + 175], fill=SKIN, outline=OUTLINE, width=11)

    # Spiky expressive hair
    hair_pts = [
        (hx - 165, hy - 35), (hx - 180, hy - 125), (hx - 110, hy - 195),
        (hx - 35, hy - 235), (hx + 25, hy - 195), (hx + 105, hy - 225),
        (hx + 175, hy - 120), (hx + 162, hy - 35),
        (hx + 115, hy - 95), (hx + 30, hy - 110), (hx - 60, hy - 92), (hx - 120, hy - 115),
    ]
    d.polygon(hair_pts, fill=HAIR, outline=OUTLINE)
    d.line(hair_pts + [hair_pts[0]], fill=OUTLINE, width=9)
    return img


def _draw_eyes(state):
    img = _new_layer()
    d = ImageDraw.Draw(img)
    lx, rx, cy = 335, 465, 285

    if state == "normal":
        for cx in (lx, rx):
            d.ellipse([cx - 34, cy - 36, cx + 34, cy + 36], fill=(255, 255, 255, 255), outline=OUTLINE, width=8)
            d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=OUTLINE)
        d.arc([lx - 42, cy - 68, lx + 42, cy - 30], 190, 350, fill=OUTLINE, width=8)
        d.arc([rx - 42, cy - 68, rx + 42, cy - 30], 190, 350, fill=OUTLINE, width=8)
    elif state == "shocked":
        for cx in (lx, rx):
            d.ellipse([cx - 46, cy - 50, cx + 46, cy + 50], fill=(255, 255, 255, 255), outline=OUTLINE, width=9)
            d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=OUTLINE)
        d.arc([lx - 48, cy - 88, lx + 48, cy - 42], 190, 350, fill=OUTLINE, width=9)
        d.arc([rx - 48, cy - 88, rx + 48, cy - 42], 190, 350, fill=OUTLINE, width=9)
        # Sweat drop
        d.polygon([(545, 200), (570, 250), (520, 250)], fill=(120, 205, 255, 255), outline=OUTLINE)
    elif state == "angry":
        for cx in (lx, rx):
            d.ellipse([cx - 34, cy - 30, cx + 34, cy + 30], fill=(255, 255, 255, 255), outline=OUTLINE, width=8)
            d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=OUTLINE)
        d.line([(lx - 44, cy - 54), (lx + 40, cy - 26)], fill=OUTLINE, width=11)
        d.line([(rx + 44, cy - 54), (rx - 40, cy - 26)], fill=OUTLINE, width=11)
    elif state == "deadpan":
        for cx in (lx, rx):
            d.ellipse([cx - 34, cy - 28, cx + 34, cy + 28], fill=(255, 255, 255, 255), outline=OUTLINE, width=8)
            d.rectangle([cx - 38, cy - 32, cx + 38, cy - 2], fill=SKIN)
            d.line([(cx - 38, cy - 2), (cx + 38, cy - 2)], fill=OUTLINE, width=9)
            d.ellipse([cx - 10, cy + 4, cx + 10, cy + 20], fill=OUTLINE)
    else:  # crying / panicked
        for cx in (lx, rx):
            d.ellipse([cx - 38, cy - 36, cx + 38, cy + 36], fill=(255, 255, 255, 255), outline=OUTLINE, width=8)
            d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=OUTLINE)
            d.rectangle([cx - 18, cy + 32, cx + 18, cy + 105], fill=(120, 205, 255, 220), outline=OUTLINE, width=5)
        d.line([(lx - 40, cy - 36), (lx + 36, cy - 58)], fill=OUTLINE, width=9)
        d.line([(rx + 40, cy - 36), (rx - 36, cy - 58)], fill=OUTLINE, width=9)
    return img


def _draw_mouth(shape):
    img = _new_layer()
    d = ImageDraw.Draw(img)
    cx, cy = 400, 395
    inner = (135, 26, 42, 255)
    tongue = (235, 110, 125, 255)
    teeth = (255, 255, 255, 255)

    if shape == "X":
        d.line([(cx - 42, cy), (cx + 42, cy + 4)], fill=OUTLINE, width=9)
    elif shape == "A":
        d.rounded_rectangle([cx - 46, cy - 10, cx + 46, cy + 12], radius=10, fill=OUTLINE)
    elif shape == "B":
        d.rounded_rectangle([cx - 50, cy - 16, cx + 50, cy + 20], radius=12, fill=teeth, outline=OUTLINE, width=8)
    elif shape == "C":
        d.rounded_rectangle([cx - 52, cy - 20, cx + 52, cy + 32], radius=18, fill=inner, outline=OUTLINE, width=8)
        d.rectangle([cx - 38, cy - 18, cx + 38, cy - 4], fill=teeth)
    elif shape == "D":
        d.ellipse([cx - 56, cy - 26, cx + 56, cy + 54], fill=inner, outline=OUTLINE, width=9)
        d.chord([cx - 40, cy + 10, cx + 40, cy + 52], 0, 180, fill=tongue)
        d.rectangle([cx - 36, cy - 22, cx + 36, cy - 6], fill=teeth)
    elif shape == "E":
        d.ellipse([cx - 36, cy - 22, cx + 36, cy + 32], fill=inner, outline=OUTLINE, width=9)
    else:  # F (round O/W)
        d.ellipse([cx - 24, cy - 22, cx + 24, cy + 28], fill=inner, outline=OUTLINE, width=9)
    return img


def _draw_hands(pose):
    img = _new_layer()
    d = ImageDraw.Draw(img)
    if pose == "down":
        for x0, x1 in ((220, 265), (535, 580)):
            d.rounded_rectangle([x0, 620, x1, 790], radius=20, fill=SHIRT, outline=OUTLINE, width=9)
    elif pose == "pointing":
        d.rounded_rectangle([220, 620, 265, 790], radius=20, fill=SHIRT, outline=OUTLINE, width=9)
        d.line([(535, 620), (685, 540)], fill=OUTLINE, width=36)
        d.line([(535, 620), (685, 540)], fill=SHIRT, width=20)
        d.ellipse([660, 505, 725, 565], fill=SKIN, outline=OUTLINE, width=8)
        d.line([(710, 520), (775, 500)], fill=SKIN, width=18)
    elif pose == "facepalm":
        d.line([(240, 650), (355, 360)], fill=OUTLINE, width=36)
        d.line([(240, 650), (355, 360)], fill=SHIRT, width=20)
        d.ellipse([320, 285, 415, 385], fill=SKIN, outline=OUTLINE, width=9)
    else:  # shrug
        for sx, ex in ((255, 130), (545, 670)):
            d.line([(sx, 610), (ex, 550)], fill=OUTLINE, width=34)
            d.line([(sx, 610), (ex, 550)], fill=SHIRT, width=18)
            d.ellipse([ex - 30, 515, ex + 30, 575], fill=SKIN, outline=OUTLINE, width=8)
    return img


def ensure_starter_character_pack(assets_dir):
    """Create all 19 starter transparent PNG layers if not already provided by the user."""
    root = Path(assets_dir)
    categories = {
        "bodies": (BODY_POSES, _draw_body),
        "eyes": (EYE_STATES, _draw_eyes),
        "mouths": (MOUTH_SHAPES, _draw_mouth),
        "hands": (HAND_POSES, _draw_hands),
    }
    created = 0
    for folder, (items, drawer) in categories.items():
        sub = root / folder
        sub.mkdir(parents=True, exist_ok=True)
        for name in items:
            target = sub / f"{name}.png"
            if not target.is_file():
                drawer(name).save(target, "PNG")
                created += 1
    return root, created
