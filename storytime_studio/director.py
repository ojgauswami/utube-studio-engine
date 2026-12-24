"""Not Your Type x RG Bucket List 2D storytime animator (Preview-Only, zero YouTube upload).

Supports:
- Custom cast ('oj', 'akash', 'anil', 'dogesh') + side-character cutaway
- 2D anime/cartoon stylization of real photos (e.g., GVP campus / Riverfront)
- Rhubarb Lip Sync (Hindi/Hinglish/English phonetic mode) with RMS fallback
- 1-frame Hold swaps, 3-frame squash/stretch, punchline zooms, and 2-frame B&W impact flashes
"""

import argparse
import audioop
import json
import os
import random
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from storytime_studio.character_kit import ensure_starter_character_pack

FPS = 24
WIDTH = 1920
HEIGHT = 1080


def stylize_bg_2d_cartoon(bg_image_path, width=WIDTH, height=HEIGHT):
    """Convert a real photo (GVP, Riverfront, etc.) into a clean 2D anime-style backdrop."""
    img = Image.open(bg_image_path).convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
    # Smooth photographic noise while boosting color vibrancy
    smooth = img.filter(ImageFilter.MedianFilter(size=5))
    vibrant = ImageEnhance.Color(smooth).enhance(1.35)
    # Posterize into clean cel-shaded flat color bands
    cel = ImageOps.posterize(vibrant, 4)
    # Subtle dark ink edge outlines
    edges = img.convert("L").filter(ImageFilter.FIND_EDGES)
    edges = ImageOps.invert(edges).point(lambda p: 255 if p > 205 else 90).convert("RGB")
    blended = ImageChops.multiply(cel, edges)
    return blended.convert("RGBA")


def extract_rhubarb_cues(wav_path):
    """Run Rhubarb Lip Sync (phonetic mode for Hindi/Hinglish/English) if installed."""
    rhubarb = shutil.which("rhubarb")
    if not rhubarb:
        return None
    out_json = f"{wav_path}.rhubarb.json"
    try:
        subprocess.run(
            [rhubarb, "-f", "json", "--recognizer", "phonetic", "-o", out_json, wav_path],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=180,
        )
        data = json.loads(Path(out_json).read_text(encoding="utf-8"))
        return data.get("mouthCues", [])
    except Exception:
        return None


def analyze_audio_envelope(wav_path, fps=FPS):
    """Compute per-frame normalized RMS energy and fallback Rhubarb-style mouth shapes."""
    with wave.open(wav_path, "rb") as wf:
        rate = wf.getframerate()
        width = wf.getsampwidth()
        channels = wf.getnchannels()
        n_frames = wf.getnframes()
        duration = n_frames / float(rate)
        step = max(1, int(rate / fps))
        energies = []
        while True:
            raw = wf.readframes(step)
            if not raw:
                break
            if channels > 1:
                raw = audioop.tomono(raw, width, 0.5, 0.5)
            energies.append(audioop.rms(raw, width))
    peak = max(energies) or 1
    norm = [e / peak for e in energies]
    mouths = []
    for val in norm:
        if val < 0.08:
            mouths.append("X")
        elif val < 0.22:
            mouths.append("A")
        elif val < 0.42:
            mouths.append("B")
        elif val < 0.68:
            mouths.append("C")
        else:
            mouths.append("D")
    return duration, norm, mouths


def build_timeline(wav_path, cues=None, words=None):
    """Create a 24fps frame-by-frame pose, mouth, zoom, shake, and impact-flash timeline."""
    duration, norm, fallback_mouths = analyze_audio_envelope(wav_path, FPS)
    total_frames = max(1, int(duration * FPS))
    rhubarb_cues = extract_rhubarb_cues(wav_path)

    def mouth_at(t, frame_idx):
        if rhubarb_cues:
            for cue in rhubarb_cues:
                if cue["start"] <= t < cue["end"]:
                    val = cue["value"]
                    return val if val in {"X", "A", "B", "C", "D", "E", "F"} else "B"
        return fallback_mouths[min(frame_idx, len(fallback_mouths) - 1)]

    poses = ("neutral", "leaning", "neutral", "slouching")
    hands = ("down", "pointing", "shrug", "facepalm")
    eyes_cycle = ("normal", "normal", "shocked", "angry", "deadpan")

    timeline = []
    current_pose_idx = 0
    last_snap_frame = -100
    for f in range(total_frames):
        t = f / FPS
        energy = norm[min(f, len(norm) - 1)]
        is_punch = energy > 0.72 and (f - last_snap_frame) > FPS * 1.4
        if is_punch:
            current_pose_idx += 1
            last_snap_frame = f

        since_snap = f - last_snap_frame
        is_impact = 0 <= since_snap <= 1 and energy > 0.85
        if 0 <= since_snap <= 2:
            zoom = 1.16 - since_snap * 0.03
        elif energy > 0.78:
            zoom = 1.22
        else:
            zoom = 1.0

        shake_x = random.randint(-10, 10) if energy > 0.80 else 0
        shake_y = random.randint(-8, 8) if energy > 0.80 else 0

        body = poses[current_pose_idx % len(poses)]
        hand = hands[current_pose_idx % len(hands)]
        eyes = "shocked" if energy > 0.82 else eyes_cycle[current_pose_idx % len(eyes_cycle)]
        show_side = (current_pose_idx % 4 == 2)
        if cues:
            for cue in cues:
                if cue.get("start", 0) <= t <= cue.get("end", 0):
                    body = cue.get("body", body)
                    eyes = cue.get("eyes", eyes)
                    hand = cue.get("hand", hand)
                    break

        caption = ""
        if words:
            active = [w["word"] for w in words if w["start"] - 0.15 <= t <= w["end"] + 0.35]
            caption = " ".join(active[-5:])

        timeline.append({
            "t": t,
            "body": body,
            "eyes": eyes,
            "mouth": mouth_at(t, f),
            "hand": hand,
            "zoom": zoom,
            "shake_x": shake_x,
            "shake_y": shake_y,
            "is_impact": is_impact,
            "show_side": show_side,
            "caption": caption,
        })
    return duration, timeline


def _load_char_cache(assets_root):
    return {
        folder: {
            p.stem: Image.open(p).convert("RGBA")
            for p in (assets_root / folder).glob("*.png")
        }
        for folder in ("bodies", "eyes", "mouths", "hands")
    }


def render_storytime_preview(
    audio_path, assets_dir, out_mp4, bg_image=None, cues=None, words=None,
    character_id="oj", side_character_id=None, side_assets_dir=None, stylize_bg=True,
):
    """Render a 1080p 24fps Not-Your-Type-style preview MP4 (zero YouTube upload)."""
    assets_root, _ = ensure_starter_character_pack(assets_dir, character_id=character_id)
    cache = _load_char_cache(assets_root)
    side_cache = None
    if side_character_id:
        s_dir = side_assets_dir or os.path.join(os.path.dirname(str(assets_dir)), side_character_id)
        s_root, _ = ensure_starter_character_pack(s_dir, character_id=side_character_id)
        side_cache = _load_char_cache(s_root)

    work_dir = tempfile.mkdtemp(prefix="storytime-")
    try:
        wav_path = os.path.join(work_dir, "voice_48k.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(audio_path), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", wav_path],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        duration, timeline = build_timeline(wav_path, cues=cues, words=words)

        bg = Image.new("RGBA", (WIDTH, HEIGHT), (242, 238, 226, 255))
        if bg_image and Path(bg_image).is_file():
            if stylize_bg:
                bg = stylize_bg_2d_cartoon(bg_image, WIDTH, HEIGHT)
            else:
                bg = Image.open(bg_image).convert("RGBA").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        else:
            bd = ImageDraw.Draw(bg)
            bd.rectangle([0, 820, WIDTH, HEIGHT], fill=(212, 198, 175, 255))
            bd.line([(0, 820), (WIDTH, 820)], fill=(25, 25, 30, 255), width=8)

        frames_dir = os.path.join(work_dir, "frames")
        os.makedirs(frames_dir, exist_ok=True)
        font = ImageFont.load_default()

        for idx, state in enumerate(timeline):
            frame = bg.copy()
            active_cache = side_cache if (side_cache and state["show_side"]) else cache
            char = Image.new("RGBA", (800, 900), (0, 0, 0, 0))
            for folder, key in (
                ("bodies", state["body"]),
                ("eyes", state["eyes"]),
                ("mouths", state["mouth"]),
                ("hands", state["hand"]),
            ):
                layer = active_cache[folder].get(key) or next(iter(active_cache[folder].values()))
                char.alpha_composite(layer)

            if state["zoom"] != 1.0:
                nw, nh = int(800 * state["zoom"]), int(900 * state["zoom"])
                char = char.resize((nw, nh), Image.Resampling.BILINEAR)
            cx = (WIDTH - char.width) // 2 + state["shake_x"]
            cy = HEIGHT - char.height + 20 + state["shake_y"]
            frame.alpha_composite(char, (max(-200, cx), max(-200, cy)))

            if state["is_impact"]:
                frame = ImageOps.invert(frame.convert("RGB")).convert("L").convert("RGBA")

            if state["caption"]:
                cd = ImageDraw.Draw(frame)
                cd.rounded_rectangle([420, 930, 1500, 1035], radius=22, fill=(18, 20, 26, 225), outline=(245, 190, 40, 255), width=5)
                cd.text((460, 972), state["caption"], fill=(255, 255, 255, 255), font=font)

            frame.convert("RGB").save(os.path.join(frames_dir, f"f_{idx:06d}.jpg"), "JPEG", quality=90)

        Path(out_mp4).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", str(FPS), "-i", os.path.join(frames_dir, "f_%06d.jpg"),
                "-i", wav_path,
                "-af", "loudnorm=I=-16.0:LRA=7:TP=-1.5",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS), "-preset", "veryfast", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000",
                "-shortest", str(out_mp4),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        return str(out_mp4), duration
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description="Render a Not-Your-Type-style 2D storytime preview MP4 (no upload).")
    parser.add_argument("--audio", required=True, help="Path to your voice recording (.wav or .mp3)")
    parser.add_argument("--assets", default="storytime_studio/assets/oj", help="Character PNG folder")
    parser.add_argument("--character", default="oj", choices=("oj", "akash", "anil", "dogesh"))
    parser.add_argument("--side-character", default=None, choices=("oj", "akash", "anil", "dogesh"))
    parser.add_argument("--bg", default=None, help="Optional background image (GVP, Riverfront, etc.)")
    parser.add_argument("--out", default="output/preview_final.mp4", help="Output MP4 path")
    args = parser.parse_args()
    out_path, dur = render_storytime_preview(
        args.audio, args.assets, args.out,
        bg_image=args.bg, character_id=args.character, side_character_id=args.side_character,
    )
    print(f"PREVIEW READY ({dur:.2f}s): {out_path}")


if __name__ == "__main__":
    main()
