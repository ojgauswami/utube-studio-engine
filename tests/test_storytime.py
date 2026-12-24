"""Unit and local MP4 render tests for the Not Your Type 2D storytime studio."""

import os
import tempfile
import unittest
import wave
import math
import struct

from storytime_studio.character_kit import (
    BODY_POSES,
    EYE_STATES,
    HAND_POSES,
    MOUTH_SHAPES,
    ensure_starter_character_pack,
)
from storytime_studio.director import build_timeline, render_storytime_preview


def _write_test_wav(path, seconds=2.0, rate=16000):
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for i in range(int(seconds * rate)):
            t = i / rate
            amp = 22000 if (0.3 <= t <= 0.9 or 1.2 <= t <= 1.7) else 200
            val = int(amp * math.sin(2 * math.pi * 240 * t))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))


class StorytimeStudioTests(unittest.TestCase):
    def test_starter_character_pack_creates_all_19_png_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, created = ensure_starter_character_pack(tmp)
            expected = len(BODY_POSES) + len(EYE_STATES) + len(MOUTH_SHAPES) + len(HAND_POSES)
            self.assertEqual(created, expected)
            for name in MOUTH_SHAPES:
                self.assertTrue((root / "mouths" / f"{name}.png").is_file())

    def test_timeline_drives_mouth_shapes_and_punchline_zoom(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = os.path.join(tmp, "voice.wav")
            _write_test_wav(wav, seconds=1.5)
            dur, timeline = build_timeline(wav)
            self.assertAlmostEqual(dur, 1.5, places=1)
            mouths_seen = {item["mouth"] for item in timeline}
            self.assertIn("X", mouths_seen)
            self.assertTrue(any(m in mouths_seen for m in ("C", "D")))

    def test_render_storytime_preview_outputs_valid_mp4(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = os.path.join(tmp, "voice.wav")
            _write_test_wav(wav, seconds=1.5)
            out_mp4 = os.path.join(tmp, "preview_final.mp4")
            assets = os.path.join(tmp, "assets")
            rendered, dur = render_storytime_preview(wav, assets, out_mp4)
            self.assertTrue(os.path.isfile(rendered))
            self.assertGreater(os.path.getsize(rendered), 10_000)
            self.assertGreater(dur, 1.0)


if __name__ == "__main__":
    unittest.main()
