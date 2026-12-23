import os
import shutil
import subprocess
import textwrap
from pathlib import Path


def build_manim_scene_script(chapters, theme):
    """Build a standalone ManimCE Python script for vector motion graphics."""
    bg = theme["bg"]
    accent = theme["accent"]
    text_color = theme["text"]
    items = [
        {
            "heading": (c.get("heading") or "Insight").strip()[:42] or "Insight",
            "takeaway": (c.get("takeaway") or "Key mechanism").strip()[:72] or "Key mechanism",
        }
        for c in chapters[:4]
    ]
    return textwrap.dedent(f"""
        from manim import *

        config.background_color = "{bg}"

        class StudioMotionScene(Scene):
            def construct(self):
                items = {items!r}
                accent = "{accent}"
                txt_col = "{text_color}"
                grid = NumberPlane(
                    background_line_style={{"stroke_color": accent, "stroke_opacity": 0.12, "stroke_width": 1}}
                )
                self.add(grid)
                for idx, item in enumerate(items):
                    box = RoundedRectangle(corner_radius=0.25, width=8.5, height=3.2, color=accent, fill_opacity=0.14)
                    title = Text(item["heading"], font_size=34, color=accent, weight=BOLD).move_to(box.get_top() + DOWN * 0.85)
                    sub = Text(item["takeaway"], font_size=22, color=txt_col).scale_to_fit_width(min(7.6, max(2.0, len(item["takeaway"]) * 0.14))).next_to(title, DOWN, buff=0.4)
                    grp = VGroup(box, title, sub)
                    if idx % 2 == 0:
                        bars = VGroup(*[
                            Rectangle(width=0.45, height=0.6 + ((i + idx) % 4) * 0.45, color=accent, fill_opacity=0.65)
                            for i in range(5)
                        ]).arrange(RIGHT, buff=0.25, aligned_edge=DOWN).to_edge(DOWN, buff=0.6)
                        self.play(Create(box), Write(title), FadeIn(sub, shift=UP * 0.2), LaggedStart(*[GrowFromEdge(b, DOWN) for b in bars], lag_ratio=0.1), run_time=1.4)
                        self.wait(0.8)
                        self.play(FadeOut(grp), FadeOut(bars), run_time=0.5)
                    else:
                        nodes = VGroup(*[Circle(radius=0.35, color=accent, fill_opacity=0.3) for _ in range(3)]).arrange(RIGHT, buff=1.8).to_edge(DOWN, buff=0.8)
                        arrows = VGroup(Arrow(nodes[0].get_right(), nodes[1].get_left(), color=accent), Arrow(nodes[1].get_right(), nodes[2].get_left(), color=accent))
                        self.play(Create(box), Write(title), FadeIn(sub), Create(nodes), GrowArrow(arrows[0]), GrowArrow(arrows[1]), run_time=1.4)
                        self.wait(0.8)
                        self.play(FadeOut(grp), FadeOut(nodes), FadeOut(arrows), run_time=0.5)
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
            print("MANIM PASS: rendered real vector motion-graphics B-roll.")
            return out_mp4
    except Exception as error:
        print(f"MANIM INFO: vector motion render skipped ({type(error).__name__}); using GSAP+Three.js layer.")
    return None
