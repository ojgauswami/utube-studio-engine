"""Not Your Type style 2D pose-to-pose storytime animator (Preview-Only, zero YouTube upload).

Drives mouth shapes via Rhubarb Lip Sync (Hindi/Hinglish/English phonetic mode)
with a pure-Python RMS audio envelope fallback, and renders snappy 24fps comedy
frames (Hold swaps, squash-and-stretch pops, punchline whip-zooms, camera shakes,
and pop-in captions) into a local/Drive preview MP4.
"""

import argparse
import audioop
import json
import math
import os
import random
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from storytime_studio.character_kit import ensure_starter_character_pack

FPS = 24
WIDTH = 1920
HEIGHT = 1080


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
    """Create a 24fps frame-by-frame pose, mouth, zoom, and shake timeline."""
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

        # 3-frame squash/pop right after a pose snap, plus punchline zoom
        since_snap = f - last_snap_frame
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
            "caption": caption,
        })
    return duration, timeline


def render_storytime_preview(audio_path, assets_dir, out_mp4, bg_image=None, cues=None, words=None):
    """Render a 1080p 24fps Not-Your-Type-style preview MP4 (zero YouTube upload)."""
    assets_root, _ = ensure_starter_character_pack(assets_dir)
    work_dir = tempfile.mkdtemp(prefix="storytime-")
    try:
        wav_path = os.path.join(work_dir, "voice_48k.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(audio_path), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", wav_path],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        duration, timeline = build_timeline(wav_path, cues=cues, words=words)

        # Load character PNG layers into memory for fast compositing
        cache = {}
        for folder in ("bodies", "eyes", "mouths", "hands"):
            cache[folder] = {
                p.stem: Image.open(p).convert("RGBA")
                for p in (assets_root / folder).glob("*.png")
            }

        bg = Image.new("RGBA", (WIDTH, HEIGHT), (242, 238, 226, 255))
        if bg_image and Path(bg_image).is_file():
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
            char = Image.new("RGBA", (800, 900), (0, 0, 0, 0))
            for folder, key in (
                ("bodies", state["body"]),
                ("eyes", state["eyes"]),
                ("mouths", state["mouth"]),
                ("hands", state["hand"]),
            ):
                layer = cache[folder].get(key) or next(iter(cache[folder].values()))
                char.alpha_composite(layer)

            if state["zoom"] != 1.0:
                nw, nh = int(800 * state["zoom"]), int(900 * state["zoom"])
                char = char.resize((nw, nh), Image.Resampling.BILINEAR)
            cx = (WIDTH - char.width) // 2 + state["shake_x"]
            cy = HEIGHT - char.height + 20 + state["shake_y"]
            frame.alpha_composite(char, (max(-200, cx), max(-200, cy)))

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
    parser.add_argument("--assets", default="storytime_studio/assets/my_character", help="Character PNG folder")
    parser.add_argument("--bg", default=None, help="Optional background image")
    parser.add_argument("--out", default="output/preview_final.mp4", help="Output MP4 path")
    args = parser.parse_args()
    out_path, dur = render_storytime_preview(args.audio, args.assets, args.out, bg_image=args.bg)
    print(f"PREVIEW READY ({dur:.2f}s): {out_path}")


if __name__ == "__main__":
    main()
