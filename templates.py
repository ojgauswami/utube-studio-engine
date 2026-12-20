import html
import json


def build_motion_html(data, chapters_timed, theme, layout_name, channel_label):
    bg = theme["bg"]
    accent = theme["accent"]
    text = theme["text"]
    chapters_json = json.dumps(chapters_timed)
    title_safe = html.escape(data["title"])
    channel_safe = html.escape(channel_label)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: 1920px; height: 1080px; overflow: hidden;
    background: {bg}; color: {text};
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    position: relative;
  }}
  .grid-bg {{
    position: absolute; inset: 0;
    background-image: linear-gradient(to right, rgba(255,255,255,0.04) 1px, transparent 1px),
                      linear-gradient(to bottom, rgba(255,255,255,0.04) 1px, transparent 1px);
    background-size: 64px 64px;
  }}
  .glow-orb {{
    position: absolute; width: 700px; height: 700px; border-radius: 50%;
    background: radial-gradient(circle, {accent}22 0%, transparent 70%);
    top: -150px; right: -100px; filter: blur(40px);
  }}
  .topbar {{
    position: absolute; top: 44px; left: 72px; right: 72px;
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 1px solid rgba(255,255,255,0.12); padding-bottom: 20px;
  }}
  .brand-badge {{
    display: flex; align-items: center; gap: 14px;
    font-size: 22px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase;
    color: {accent};
  }}
  .brand-dot {{ width: 14px; height: 14px; border-radius: 50%; background: {accent}; box-shadow: 0 0 18px {accent}; }}
  .layout-tag {{ font-size: 18px; opacity: 0.65; letter-spacing: 1.5px; text-transform: uppercase; }}
  .stage {{
    position: absolute; top: 150px; left: 72px; right: 72px; bottom: 180px;
    display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 56px; align-items: center;
  }}
  .chapter-num {{ font-size: 22px; font-weight: 700; color: {accent}; letter-spacing: 3px; text-transform: uppercase; margin-bottom: 18px; }}
  .heading {{ font-size: 62px; font-weight: 800; line-height: 1.12; margin-bottom: 28px; }}
  .sub-point {{ font-size: 30px; line-height: 1.5; opacity: 0.88; border-left: 4px solid {accent}; padding-left: 24px; }}
  .visual-card {{
    background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.12);
    border-radius: 28px; padding: 48px; height: 100%;
    display: flex; flex-direction: column; justify-content: center; align-items: center;
    box-shadow: 0 24px 80px rgba(0,0,0,0.45); position: relative;
  }}
  .kpi-number {{ font-size: 112px; font-weight: 900; color: {accent}; line-height: 1; margin-bottom: 16px; }}
  .kpi-label {{ font-size: 28px; text-align: center; opacity: 0.85; max-width: 480px; }}
  .bar-group {{ width: 100%; display: flex; flex-direction: column; gap: 22px; margin-top: 32px; }}
  .bar-track {{ width: 100%; height: 22px; background: rgba(255,255,255,0.08); border-radius: 99px; overflow: hidden; }}
  .bar-fill {{ height: 100%; background: {accent}; border-radius: 99px; transition: width 0.8s ease; }}
  .caption-bar {{
    position: absolute; bottom: 52px; left: 140px; right: 140px;
    background: rgba(0,0,0,0.72); border: 1px solid rgba(255,255,255,0.14);
    border-radius: 18px; padding: 20px 36px; text-align: center;
    font-size: 32px; font-weight: 600; line-height: 1.35;
  }}
  .progress-line {{ position: absolute; bottom: 0; left: 0; height: 8px; background: {accent}; width: 0%; }}
</style>
</head>
<body>
  <div class="grid-bg"></div><div class="glow-orb"></div>
  <div class="topbar">
    <div class="brand-badge"><span class="brand-dot"></span>{channel_safe}</div>
    <div class="layout-tag">{title_safe[:68]}</div>
  </div>
  <div class="stage">
    <div>
      <div class="chapter-num" id="ch-num">CHAPTER 01</div>
      <div class="heading" id="ch-heading">{title_safe}</div>
      <div class="sub-point" id="ch-takeaway">Loading visual breakdown...</div>
    </div>
    <div class="visual-card">
      <div class="kpi-number" id="kpi-val">01</div>
      <div class="kpi-label" id="kpi-desc">Key System Insight</div>
      <div class="bar-group">
        <div class="bar-track"><div class="bar-fill" id="bar-1" style="width:84%"></div></div>
        <div class="bar-track"><div class="bar-fill" id="bar-2" style="width:42%;opacity:.55"></div></div>
      </div>
    </div>
  </div>
  <div class="caption-bar" id="live-caption">{title_safe}</div>
  <div class="progress-line" id="prog"></div>
<script>
  const CHAPTERS = {chapters_json};
  const TOTAL_DUR = CHAPTERS.length ? CHAPTERS[CHAPTERS.length - 1].end : 60;
  window.updateFrame = function(t) {{
    const pct = Math.min(100, Math.max(0, (t / TOTAL_DUR) * 100));
    document.getElementById('prog').style.width = pct + '%';
    let active = CHAPTERS[0];
    let idx = 0;
    for (let i = 0; i < CHAPTERS.length; i++) {{
      if (t >= CHAPTERS[i].start && t <= CHAPTERS[i].end) {{ active = CHAPTERS[i]; idx = i; break; }}
    }}
    if (!active) return;
    document.getElementById('ch-num').textContent = 'SECTION 0' + (idx + 1) + ' • {layout_name.upper()}';
    document.getElementById('ch-heading').textContent = active.heading;
    document.getElementById('ch-takeaway').textContent = active.takeaway;
    document.getElementById('kpi-val').textContent = active.kpi_value;
    document.getElementById('kpi-desc').textContent = active.kpi_label;
    const localProg = Math.min(1, Math.max(0.15, (t - active.start) / Math.max(1, active.end - active.start)));
    document.getElementById('bar-1').style.width = Math.round(localProg * 92) + '%';
    document.getElementById('bar-2').style.width = Math.round((1 - localProg * 0.6) * 75) + '%';
    const words = active.narration.split(' ');
    const wordIdx = Math.min(words.length - 1, Math.floor(localProg * words.length));
    document.getElementById('live-caption').textContent = words.slice(Math.max(0, wordIdx - 5), Math.max(0, wordIdx - 5) + 12).join(' ');
  }};
</script>
</body>
</html>"""
