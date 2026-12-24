"""Modular 2D cartoon character starter kit (RG Bucket List x Not Your Type style).

Supports Om ('oj'), Akash ('akash'), Anil ('anil'), and Dogesh Bhau ('dogesh'),
generating crisp transparent PNG layers (bodies, eyes, mouths, hands) that can be
replaced 1-for-1 with hand-drawn PNGs anytime.
"""

from pathlib import Path
from PIL import Image, ImageDraw

BODY_POSES = ("neutral", "leaning", "slouching")
EYE_STATES = ("normal", "shocked", "angry", "deadpan", "crying")
MOUTH_SHAPES = ("X", "A", "B", "C", "D", "E", "F")
HAND_POSES = ("down", "pointing", "facepalm", "shrug")

CANVAS_SIZE = (800, 900)
OUTLINE = (18, 20, 26, 255)
HAIR = (26, 26, 34, 255)

CHARACTER_PROFILES = {
    "oj": {
        "skin": (228, 178, 142, 255),
        "shirt": (139, 184, 216, 255),
        "shirt_shade": (108, 156, 190, 255),
        "hair_style": "side_swept",
        "glasses": False,
        "beard": "stubble",
        "pendant": False,
        "watch": True,
    },
    "akash": {
        "skin": (222, 170, 134, 255),
        "shirt": (139, 184, 216, 255),
        "shirt_shade": (108, 156, 190, 255),
        "hair_style": "long_wavy",
        "glasses": True,
        "beard": "light",
        "pendant": False,
        "watch": True,
    },
    "anil": {
        "skin": (212, 158, 122, 255),
        "shirt": (122, 176, 214, 255),
        "shirt_shade": (92, 145, 184, 255),
        "hair_style": "short_crop",
        "glasses": False,
        "beard": "full",
        "pendant": True,
        "watch": False,
    },
}


def _new_layer():
    return Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))


def _draw_dogesh_body(pose):
    img = _new_layer()
    d = ImageDraw.Draw(img)
    tan = (206, 146, 86, 255)
    cream = (244, 232, 210, 255)
    tilt = 18 if pose == "leaning" else 0
    # Curled tail + body
    d.arc([160, 480, 320, 660], 110, 310, fill=tan, width=28)
    d.rounded_rectangle([260 + tilt, 520, 560 + tilt, 880], radius=110, fill=tan, outline=OUTLINE, width=10)
    d.ellipse([320 + tilt, 560, 500 + tilt, 860], fill=cream)
    # Head + floppy ears
    hx, hy = 410 + tilt, 340
    d.polygon([(hx - 150, hy - 70), (hx - 210, hy + 40), (hx - 110, hy + 20)], fill=(172, 114, 62, 255), outline=OUTLINE)
    d.polygon([(hx + 150, hy - 70), (hx + 210, hy + 40), (hx + 110, hy + 20)], fill=(172, 114, 62, 255), outline=OUTLINE)
    d.ellipse([hx - 155, hy - 145, hx + 155, hy + 135], fill=tan, outline=OUTLINE, width=10)
    d.ellipse([hx - 95, hy - 20, hx + 95, hy + 125], fill=cream)
    # Cute dark nose
    d.ellipse([hx - 28, hy + 10, hx + 28, hy + 50], fill=OUTLINE)
    return img


def _draw_body(pose, profile):
    img = _new_layer()
    d = ImageDraw.Draw(img)
    skin = profile["skin"]
    shirt = profile["shirt"]
    shade = profile["shirt_shade"]
    lean_x = 34 if pose == "leaning" else 0
    slouch_y = 32 if pose == "slouching" else 0

    # Sky-blue mandarin-collar kurta
    torso = [
        (255 + lean_x, 515 + slouch_y),
        (545 + lean_x, 515 + slouch_y),
        (585, 895),
        (215, 895),
    ]
    d.polygon(torso, fill=shirt, outline=OUTLINE)
    d.polygon([(400 + lean_x, 520 + slouch_y), (545 + lean_x, 520 + slouch_y), (578, 895), (430, 895)], fill=shade)
    d.line(torso + [torso[0]], fill=OUTLINE, width=10)
    # Mandarin collar + placket
    d.rectangle([355 + lean_x, 495 + slouch_y, 445 + lean_x, 535 + slouch_y], fill=shirt, outline=OUTLINE, width=8)
    d.line([(400 + lean_x, 535 + slouch_y), (400 + lean_x, 665 + slouch_y)], fill=OUTLINE, width=7)

    if profile.get("pendant"):
        d.line([(365 + lean_x, 520 + slouch_y), (400 + lean_x, 625 + slouch_y), (435 + lean_x, 520 + slouch_y)], fill=OUTLINE, width=5)
        d.ellipse([388 + lean_x, 615 + slouch_y, 412 + lean_x, 645 + slouch_y], fill=(130, 72, 42, 255), outline=OUTLINE, width=4)

    # Neck & Head
    d.rectangle([365 + lean_x, 455 + slouch_y, 435 + lean_x, 520 + slouch_y], fill=skin, outline=OUTLINE, width=9)
    hx, hy = 400 + lean_x, 305 + slouch_y
    d.ellipse([hx - 158, hy - 172, hx + 158, hy + 168], fill=skin, outline=OUTLINE, width=11)

    # Beard / stubble detail
    if profile["beard"] == "full":
        d.arc([hx - 135, hy + 20, hx + 135, hy + 162], 15, 165, fill=(38, 34, 38, 190), width=16)
    elif profile["beard"] in ("stubble", "light"):
        d.arc([hx - 125, hy + 38, hx + 125, hy + 158], 20, 160, fill=(45, 40, 42, 110), width=10)
    # Light mustache
    d.arc([hx - 48, hy + 48, hx + 48, hy + 78], 195, 345, fill=HAIR, width=7)

    # Signature hair silhouette
    hs = profile["hair_style"]
    if hs == "side_swept":
        hair_pts = [
            (hx - 160, hy - 30), (hx - 178, hy - 135), (hx - 95, hy - 210),
            (hx + 15, hy - 238), (hx + 125, hy - 205), (hx + 172, hy - 110),
            (hx + 158, hy - 35), (hx + 110, hy - 112), (hx + 15, hy - 128),
            (hx - 85, hy - 96), (hx - 135, hy - 110),
        ]
    elif hs == "long_wavy":
        hair_pts = [
            (hx - 185, hy + 35), (hx - 190, hy - 125), (hx - 90, hy - 215),
            (hx + 25, hy - 230), (hx + 140, hy - 190), (hx + 185, hy - 80),
            (hx + 175, hy + 45), (hx + 142, hy - 65), (hx + 45, hy - 120),
            (hx - 75, hy - 100), (hx - 145, hy - 55),
        ]
    else:
        hair_pts = [
            (hx - 158, hy - 40), (hx - 160, hy - 140), (hx - 70, hy - 205),
            (hx + 50, hy - 205), (hx + 155, hy - 145), (hx + 158, hy - 40),
            (hx + 115, hy - 108), (hx, hy - 122), (hx - 115, hy - 108),
        ]
    d.polygon(hair_pts, fill=HAIR, outline=OUTLINE)
    d.line(hair_pts + [hair_pts[0]], fill=OUTLINE, width=9)
    return img


def _draw_eyes(state, profile):
    img = _new_layer()
    d = ImageDraw.Draw(img)
    skin = profile["skin"]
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
            d.rectangle([cx - 38, cy - 32, cx + 38, cy - 2], fill=skin)
            d.line([(cx - 38, cy - 2), (cx + 38, cy - 2)], fill=OUTLINE, width=9)
            d.ellipse([cx - 10, cy + 4, cx + 10, cy + 20], fill=OUTLINE)
    else:
        for cx in (lx, rx):
            d.ellipse([cx - 38, cy - 36, cx + 38, cy + 36], fill=(255, 255, 255, 255), outline=OUTLINE, width=8)
            d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=OUTLINE)
            d.rectangle([cx - 18, cy + 32, cx + 18, cy + 105], fill=(120, 205, 255, 220), outline=OUTLINE, width=5)
        d.line([(lx - 40, cy - 36), (lx + 36, cy - 58)], fill=OUTLINE, width=9)
        d.line([(rx + 40, cy - 36), (rx - 36, cy - 58)], fill=OUTLINE, width=9)

    if profile.get("glasses"):
        for cx in (lx, rx):
            d.rounded_rectangle([cx - 50, cy - 42, cx + 50, cy + 42], radius=12, outline=OUTLINE, width=10)
        d.line([(lx + 50, cy - 8), (rx - 50, cy - 8)], fill=OUTLINE, width=10)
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
    else:
        d.ellipse([cx - 24, cy - 22, cx + 24, cy + 28], fill=inner, outline=OUTLINE, width=9)
    return img


def _draw_hands(pose, profile):
    img = _new_layer()
    d = ImageDraw.Draw(img)
    skin = profile["skin"]
    shirt = profile["shirt"]
    if pose == "down":
        for x0, x1 in ((220, 265), (535, 580)):
            d.rounded_rectangle([x0, 620, x1, 790], radius=20, fill=shirt, outline=OUTLINE, width=9)
        if profile.get("watch"):
            d.rectangle([216, 755, 269, 780], fill=(45, 45, 55, 255), outline=OUTLINE, width=5)
    elif pose == "pointing":
        d.rounded_rectangle([220, 620, 265, 790], radius=20, fill=shirt, outline=OUTLINE, width=9)
        d.line([(535, 620), (685, 540)], fill=OUTLINE, width=36)
        d.line([(535, 620), (685, 540)], fill=shirt, width=20)
        d.ellipse([660, 505, 725, 565], fill=skin, outline=OUTLINE, width=8)
        d.line([(710, 520), (775, 500)], fill=skin, width=18)
    elif pose == "facepalm":
        d.line([(240, 650), (355, 360)], fill=OUTLINE, width=36)
        d.line([(240, 650), (355, 360)], fill=shirt, width=20)
        d.ellipse([320, 285, 415, 385], fill=skin, outline=OUTLINE, width=9)
    else:
        for sx, ex in ((255, 130), (545, 670)):
            d.line([(sx, 610), (ex, 550)], fill=OUTLINE, width=34)
            d.line([(sx, 610), (ex, 550)], fill=shirt, width=18)
            d.ellipse([ex - 30, 515, ex + 30, 575], fill=skin, outline=OUTLINE, width=8)
    return img


def ensure_starter_character_pack(assets_dir, character_id="oj"):
    """Create all 19 starter transparent PNG layers for 'oj', 'akash', 'anil', or 'dogesh'."""
    root = Path(assets_dir)
    if character_id == "dogesh":
        categories = {
            "bodies": (BODY_POSES, _draw_dogesh_body),
            "eyes": (EYE_STATES, lambda s: _draw_eyes(s, CHARACTER_PROFILES["oj"])),
            "mouths": (MOUTH_SHAPES, _draw_mouth),
            "hands": (HAND_POSES, lambda _: _new_layer()),
        }
    else:
        profile = CHARACTER_PROFILES.get(character_id, CHARACTER_PROFILES["oj"])
        categories = {
            "bodies": (BODY_POSES, lambda p: _draw_body(p, profile)),
            "eyes": (EYE_STATES, lambda s: _draw_eyes(s, profile)),
            "mouths": (MOUTH_SHAPES, _draw_mouth),
            "hands": (HAND_POSES, lambda p: _draw_hands(p, profile)),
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
