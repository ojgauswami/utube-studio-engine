import os
import shutil
import subprocess
import textwrap
from pathlib import Path


def build_manim_scene_script(chapters, theme):
    """Build a pure-geometry ManimCE Python script (no text, so foreground UI never overlaps)."""
    bg = theme["bg"]
    accent = theme["accent"]
    count = max(2, min(4, len(chapters)))
    return textwrap.dedent(f"""
        from manim import *

        config.background_color = "{bg}"

        class StudioMotionScene(Scene):
            def construct(self):
                accent = "{accent}"
                grid = NumberPlane(
                    background_line_style={{"stroke_color": accent, "stroke_opacity": 0.14, "stroke_width": 1}}
                )
                self.add(grid)
                for idx in range({count}):
                    if idx % 2 == 0:
                        bars = VGroup(*[
                            Rectangle(width=0.55, height=0.8 + ((i + idx) % 4) * 0.65, color=accent, fill_opacity=0.45)
                            for i in range(6)
                        ]).arrange(RIGHT, buff=0.35, aligned_edge=DOWN).shift(RIGHT * 2.2 + DOWN * 0.4)
                        ring = Circle(radius=1.6, color=accent, stroke_opacity=0.35).shift(LEFT * 3.2)
                        self.play(Create(ring), LaggedStart(*[GrowFromEdge(b, DOWN) for b in bars], lag_ratio=0.1), run_time=1.3)
                        self.wait(0.7)
                        self.play(FadeOut(ring), FadeOut(bars), run_time=0.4)
                    else:
                        nodes = VGroup(*[Circle(radius=0.42, color=accent, fill_opacity=0.25) for _ in range(3)]).arrange(RIGHT, buff=2.1).shift(RIGHT * 1.4)
                        arrows = VGroup(
                            Arrow(nodes[0].get_right(), nodes[1].get_left(), color=accent),
                            Arrow(nodes[1].get_right(), nodes[2].get_left(), color=accent),
                        )
                        self.play(Create(nodes), GrowArrow(arrows[0]), GrowArrow(arrows[1]), run_time=1.3)
                        self.wait(0.7)
                        self.play(FadeOut(nodes), FadeOut(arrows), run_time=0.4)
    """).strip() + "\n"


def render_manim_broll(chapters, theme, work_dir):
    """Render a real ManimCE vector motion-graphics MP4 if manim is installed; else return None."""
    if not shutil.which("manim") or not chapters:
        return None
    script_path = os.path.join(work_dir, "manim_motion.py")
    media_dir = os.path.join(work_dir, "manim_media")
    out_mp4 = os.path.join(work_dir, "manim_broll.mp4")
    with open(script_path, "w", encoding="utf-8") as file:
        file.write(build_manim_scene_script(chapters, theme))
    try:
        subprocess.run(
            [
                "manim", "render", "-ql", "--fps", "15",
                "--media_dir", media_dir, "-o", "manim_raw.mp4",
                script_path, "StudioMotionScene",
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=180,
        )
        rendered = next(Path(media_dir).rglob("manim_raw.mp4"), None)
        if not rendered or not rendered.is_file():
            return None
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(rendered), "-an",
                "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", out_mp4,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        if os.path.isfile(out_mp4) and os.path.getsize(out_mp4) > 0:
            print("MANIM PASS: rendered pure vector motion-graphics B-roll.")
            return out_mp4
    except Exception as error:
        print(f"MANIM INFO: vector motion render skipped ({type(error).__name__}); using GSAP+SVG layer.")
    return None
