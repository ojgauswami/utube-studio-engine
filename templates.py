import html
import json
import re


LAYOUTS = {
    "architecture_flowchart",
    "split_comparison",
    "case_study_timeline",
    "data_curve_graph",
    "step_blueprint",
    "kinetic_hook",
    "timeline_progression",
    "data_callout",
    "closing_punchline",
}


def build_motion_html(
    data, chapters_timed, theme, layout_name, channel_label, words=None,
    chapter_layouts=None, style_name="", broll_url=None,
):
    if layout_name not in LAYOUTS:
        raise ValueError(f"Unsupported layout: {layout_name}")

    bg = theme["bg"]
    accent = theme["accent"]
    text = theme["text"]
    chapters_json = json.dumps(chapters_timed).replace("<", "\\u003c")
    title_safe = html.escape(data["title"])
    channel_safe = html.escape(channel_label)
    words_json = json.dumps(words or []).replace("<", "\\u003c")
    chapter_layouts_json = json.dumps(chapter_layouts or []).replace("<", "\\u003c")
    style_safe = html.escape(style_name)
    broll_element = (
        f'<video id="broll" class="broll" muted playsinline preload="auto" src="{html.escape(broll_url, quote=True)}"></video>'
        if broll_url else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ width:1920px; height:1080px; overflow:hidden; background:{bg}; color:{text}; font-family:Inter,-apple-system,sans-serif; }}
  .grid {{ position:absolute; inset:0; opacity:.8; background-image:linear-gradient(rgba(255,255,255,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.04) 1px,transparent 1px); background-size:64px 64px; }}
  .topbar {{ position:absolute; left:72px; right:72px; top:44px; height:78px; display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid rgba(255,255,255,.12); }}
  .brand {{ color:{accent}; font-size:22px; font-weight:800; letter-spacing:2px; }}
  .layout {{ font-size:18px; opacity:.65; letter-spacing:1.5px; text-transform:uppercase; }}
  .stage {{ position:absolute; left:72px; right:72px; top:150px; bottom:180px; display:grid; grid-template-columns:1.08fr .92fr; gap:56px; align-items:center; }}
  .chapter {{ color:{accent}; font-size:22px; font-weight:800; letter-spacing:3px; }}
  .heading {{ margin-top:18px; font-size:62px; line-height:1.12; font-weight:850; }}
  .takeaway {{ margin-top:28px; max-width:820px; padding-left:24px; border-left:4px solid {accent}; font-size:30px; line-height:1.5; opacity:.88; }}
  .visual {{ height:600px; border:1px solid rgba(255,255,255,.12); border-radius:28px; background:rgba(255,255,255,.025); box-shadow:0 24px 80px rgba(0,0,0,.45); position:relative; overflow:hidden; }}
  .kpi {{ position:absolute; left:48px; right:48px; top:74px; text-align:center; }}
  .kpi-value {{ color:{accent}; font-size:112px; font-weight:900; }}
  .kpi-label {{ font-size:28px; opacity:.85; }}
  .caption {{ position:absolute; left:140px; right:140px; bottom:52px; min-height:92px; display:flex; align-items:center; justify-content:center; text-align:center; border-radius:18px; background:rgba(0,0,0,.72); border:1px solid rgba(255,255,255,.14); padding:20px 36px; font-size:32px; font-weight:700; }}
  .progress {{ position:absolute; left:0; bottom:0; height:8px; background:{accent}; width:0%; }}
  .layout-architecture_flowchart .node {{ position:absolute; width:280px; height:96px; left:80px; border:2px solid {accent}; border-radius:18px; display:flex; align-items:center; justify-content:center; text-align:center; font-weight:800; }}
  .layout-architecture_flowchart .node-a {{ top:220px; }} .layout-architecture_flowchart .node-b {{ right:80px; top:220px; }} .layout-architecture_flowchart .node-c {{ left:50%; bottom:70px; transform:translateX(-50%); }}
  .layout-split_comparison .left,.layout-split_comparison .right {{ position:absolute; top:210px; bottom:70px; width:42%; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; font-size:34px; font-weight:800; }}
  .layout-split_comparison .left {{ left:5%; border-right:2px solid {accent}; }} .layout-split_comparison .right {{ right:5%; }}
  .layout-case_study_timeline .line {{ position:absolute; left:90px; right:90px; top:350px; height:4px; background:{accent}; }}
  .layout-case_study_timeline .point {{ position:absolute; top:306px; width:88px; height:88px; border-radius:50%; background:{accent}; color:{bg}; display:flex; align-items:center; justify-content:center; font-weight:900; }}
  .layout-data_curve_graph .bar {{ position:absolute; bottom:70px; width:15%; border-radius:18px 18px 0 0; background:{accent}; opacity:.82; }}
  .layout-step_blueprint .step {{ position:absolute; width:42%; height:110px; left:29%; border:2px solid {accent}; border-radius:18px; display:flex; align-items:center; justify-content:center; font-size:30px; font-weight:800; }}
  .layout-step_blueprint .step-1 {{ top:210px; }} .layout-step_blueprint .step-2 {{ top:350px; }} .layout-step_blueprint .step-3 {{ top:490px; }}
  .visual {{ background-image:radial-gradient(circle at 50% 35%,{accent}18,transparent 58%); }}
  .node,.point,.bar,.step {{ will-change:transform,opacity; }}
  .caption {{ text-shadow:0 2px 12px rgba(0,0,0,.8); }}
  .progress {{ overflow:hidden; }}
  .broll {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; opacity:.2; filter:saturate(.7) contrast(1.08); }}
  .grid,.topbar,.stage,.caption,.progress {{ z-index:1; }}
  .layout-kinetic_hook .hook-title {{ position:absolute; inset:150px 70px; display:grid; place-items:center; text-align:center; font-size:88px; line-height:1.04; font-weight:950; color:{accent}; text-shadow:0 10px 40px #000; }}
  .layout-kinetic_hook .hook-rule {{ position:absolute; left:18%; right:18%; top:50%; height:5px; background:{accent}; box-shadow:0 0 30px {accent}; }}
  .layout-timeline_progression .timeline {{ position:absolute; left:10%; right:10%; top:50%; height:6px; background:linear-gradient(90deg,{accent}30,{accent}); }}
  .layout-timeline_progression .point {{ position:absolute; top:calc(50% - 48px); width:130px; height:88px; border-radius:18px; background:{accent}; color:{bg}; display:grid; place-items:center; font-size:22px; font-weight:900; }}
  .layout-timeline_progression .timeline-runner {{ position:absolute; left:0; top:-11px; width:28px; height:28px; border-radius:50%; background:{accent}; box-shadow:0 0 24px {accent}; }}
  .layout-data_callout .kpi-value {{ font-size:152px; text-shadow:0 0 42px {accent}70; }}
  .layout-data_callout .kpi {{ top:150px; }}
  .layout-data_callout .kpi-value.insight {{ font-size:44px; line-height:1.2; }}
  .layout-closing_punchline .closing {{ position:absolute; inset:150px 70px; display:grid; place-items:center; text-align:center; font-size:72px; line-height:1.08; font-weight:900; }}
  .layout-closing_punchline .closing::after {{ content:""; position:absolute; left:25%; right:25%; bottom:22%; height:6px; background:{accent}; box-shadow:0 0 30px {accent}; }}
  .layout-split_comparison .left,.layout-split_comparison .right {{ background:linear-gradient(180deg,{accent}12,transparent); border-radius:18px; }}
  .layout-architecture_flowchart .node {{ background:linear-gradient(145deg,{accent}20,transparent); box-shadow:0 10px 38px #0008; }}
</style>
</head>
<body>
  {broll_element}
  <div class="grid"></div>
  <div class="topbar"><div class="brand">{channel_safe}</div><div class="layout">{style_safe or title_safe[:68]}</div></div>
  <div class="stage">
    <div><div class="chapter" id="chapter">SECTION 01</div><div class="heading" id="heading">{title_safe}</div><div class="takeaway" id="takeaway">Loading visual breakdown...</div></div>
    <div class="visual layout-{layout_name}" id="visual">
      <div id="layoutContent"></div>
    </div>
  </div>
  <div class="caption" id="caption">{title_safe}</div><div class="progress" id="progress"></div>
<script>
  const CHAPTERS = {chapters_json};
  const WORDS = {words_json};
  const CHAPTER_LAYOUTS = {chapter_layouts_json};
  const LAYOUTS = ["kinetic_hook","split_comparison","architecture_flowchart","timeline_progression","data_callout","closing_punchline"];
  const TOTAL_DUR = CHAPTERS.length ? CHAPTERS[CHAPTERS.length-1].end : 60;
  const escapeHtml = value => String(value ?? "").replace(/[&<>"']/g, char => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[char]));
  const compact = (value, limit=7) => String(value ?? "").split(/\\s+/).slice(0,limit).join(" ");
  function layoutContent(active, index, visualLayout) {{
    const heading=escapeHtml(active.heading);
    const takeaway=escapeHtml(active.takeaway);
    const shortTakeaway=escapeHtml(compact(active.takeaway,7));
    const previous=escapeHtml(compact(CHAPTERS[Math.max(0,index-1)]?.heading || "Opening idea",4));
    const next=escapeHtml(compact(CHAPTERS[Math.min(CHAPTERS.length-1,index+1)]?.heading || "Closing idea",4));
    if (visualLayout === "kinetic_hook") return `<div class="hook-rule"></div><div class="hook-title">${{heading}}<br><small>${{shortTakeaway}}</small></div>`;
    if (visualLayout === "timeline_progression") return `<div class="timeline"><span class="timeline-runner"></span></div><div class="point" style="left:12%">${{previous}}</div><div class="point" style="left:76%">${{next}}</div>`;
    if (visualLayout === "data_callout") {{
      const metric=active.kpi_value ? escapeHtml(active.kpi_value) : shortTakeaway;
      const label=active.kpi_label ? escapeHtml(active.kpi_label) : "KEY INSIGHT";
      return `<div class="kpi"><div class="kpi-value ${{active.kpi_value ? "" : "insight"}}">${{metric}}</div><div class="kpi-label">${{label}}</div></div>`;
    }}
    if (visualLayout === "closing_punchline") return `<div class="closing">${{takeaway}}</div>`;
    if (visualLayout === "architecture_flowchart") return `<div class="node node-a">${{heading}}</div><div class="node node-b">${{shortTakeaway}}</div><div class="node node-c">${{next}}</div>`;
    if (visualLayout === "split_comparison") return `<div class="left"><small>THE IDEA</small>${{heading}}</div><div class="right"><small>WHY IT MATTERS</small>${{takeaway}}</div>`;
    return `<div class="step step-1">${{previous}}</div><div class="step step-2">${{heading}}</div><div class="step step-3">${{next}}</div>`;
  }}
  window.updateFrame = function(t) {{
    const pct = Math.min(100, Math.max(0, t/TOTAL_DUR*100));
    document.getElementById("progress").style.width=pct+"%";
    let active=CHAPTERS[0], index=0;
    for (let i=0;i<CHAPTERS.length;i++) if (t>=CHAPTERS[i].start && t<=CHAPTERS[i].end) {{ active=CHAPTERS[i]; index=i; break; }}
    if (!active) return;
    const base=CHAPTER_LAYOUTS[index] || LAYOUTS[index%LAYOUTS.length];
    const sceneTick=Math.floor((t-active.start)/4.5);
    const visualLayout=LAYOUTS[(LAYOUTS.indexOf(base)+sceneTick)%LAYOUTS.length];
    const visual=document.getElementById("visual");
    if(visual.dataset.layout!==visualLayout) {{
      visual.dataset.layout=visualLayout;
      visual.className="visual layout-"+visualLayout;
      document.getElementById("layoutContent").innerHTML=layoutContent(active,index,visualLayout);
    }}
    document.getElementById("chapter").textContent="SECTION "+String(index+1).padStart(2,"0")+" • {layout_name.upper()}";
    document.getElementById("heading").textContent=active.heading;
    document.getElementById("takeaway").textContent=active.takeaway;
    const local=Math.min(1,Math.max(0,(t-active.start)/Math.max(1,active.end-active.start)));
    const nodes=document.querySelectorAll("#layoutContent .node,#layoutContent .point,#layoutContent .bar,#layoutContent .step");
    nodes.forEach((node,i)=>{{const phase=(t*.9+i*.7)%(Math.PI*2);const anchor=node.classList.contains("node-c")?"translateX(-50%) ":"";node.style.transform=anchor+"translateY("+Math.sin(phase)*12+"px) scale("+(0.98+Math.cos(phase)*.02)+")";node.style.opacity=.72+Math.sin(phase)*.18;}});
    const runner=document.querySelector("#layoutContent .timeline-runner");
    if(runner) runner.style.left=(local*96)+"%";
    const activeWords=WORDS.filter(word=>word.start>=active.start && word.end<=active.end);
    if(activeWords.length) {{
      let wordIndex=activeWords.findIndex(word=>t>=word.start && t<=word.end);
      if(wordIndex<0) wordIndex=activeWords.findIndex(word=>word.start>t);
      if(wordIndex<0) wordIndex=activeWords.length-1;
      const start=Math.max(0,wordIndex-5);
      document.getElementById("caption").textContent=activeWords.slice(start,start+12).map(word=>word.word).join(" ");
    }} else {{
      const words=active.narration.split(" ");
      const wordIndex=Math.min(words.length-1,Math.floor(local*words.length));
      document.getElementById("caption").textContent=words.slice(Math.max(0,wordIndex-5),Math.max(0,wordIndex-5)+12).join(" ");
    }}
  }};
</script>
</body>
</html>"""


def build_thumbnail_html(hook, channel_label, theme, layout="giant_contrast", stat="01"):
    hook_safe = html.escape(re.sub(r"\s+", " ", hook).strip())
    channel_safe = html.escape(channel_label)
    if layout not in {"giant_contrast", "split_before_after", "versus", "dark_stat"}:
        raise ValueError(f"Unsupported thumbnail layout: {layout}")
    detail = {
        "giant_contrast": '<div class="hook">{hook}</div>',
        "split_before_after": '<div class="split"><span>BEFORE</span><b>→</b><span>AFTER</span></div><div class="hook">{hook}</div>',
        "versus": '<div class="versus"><span>OLD</span><b>VS</b><span>NEW</span></div><div class="hook">{hook}</div>',
        "dark_stat": '<div class="stat">{stat}</div><div class="hook">{hook}</div>',
    }[layout].format(hook=hook_safe, stat=html.escape(str(stat)))
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><style>
*{{box-sizing:border-box}}html,body{{margin:0;width:1280px;height:720px;overflow:hidden}}
body{{font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:{theme["text"]};
background:radial-gradient(ellipse at 82% 25%,{theme["accent"]}30,transparent 38%),linear-gradient(125deg,#070a10,{theme["bg"]} 65%,#080b12)}}
.frame{{position:absolute;inset:30px;border:2px solid {theme["accent"]}55;border-radius:26px}}
.rail{{position:absolute;left:68px;top:82px;width:10px;height:548px;background:{theme["accent"]};border-radius:8px}}
.brand{{position:absolute;left:108px;top:82px;color:{theme["accent"]};font-size:23px;font-weight:800;letter-spacing:4px;text-transform:uppercase}}
.hook{{position:absolute;left:104px;top:190px;width:1010px;font-size:102px;line-height:.98;font-weight:950;letter-spacing:-4px;text-transform:uppercase;text-wrap:balance;text-shadow:0 12px 30px #0009}}
.glow{{position:absolute;right:108px;bottom:78px;width:180px;height:8px;background:{theme["accent"]};box-shadow:0 0 34px {theme["accent"]};border-radius:10px}}
.split,.versus{{position:absolute;top:190px;left:100px;right:100px;display:flex;justify-content:space-around;align-items:center;font-size:42px;font-weight:900;color:{theme["accent"]};letter-spacing:3px}}
.split~.hook,.versus~.hook{{top:365px;font-size:74px}}
.versus b{{font-size:64px;color:{theme["text"]};text-shadow:0 0 20px {theme["accent"]}}}
.stat{{position:absolute;right:98px;top:178px;font-size:150px;line-height:1;font-weight:950;color:{theme["accent"]};text-shadow:0 0 42px {theme["accent"]}70}}
.stat~.hook{{top:380px;font-size:72px}}
</style><body><div class="frame"></div><div class="rail"></div><div class="brand">{channel_safe}</div>{detail}<div class="glow"></div></body></html>"""


def build_banner_html(channel_label, niche, theme):
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><style>
*{{box-sizing:border-box}}html,body{{margin:0;width:2560px;height:1440px;overflow:hidden}}
body{{font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:{theme["text"]};
background:radial-gradient(ellipse at 78% 45%,{theme["accent"]}24,transparent 40%),linear-gradient(125deg,#070a10,{theme["bg"]} 70%,#090d15)}}
.grid{{position:absolute;inset:0;opacity:.35;background-image:linear-gradient(#fff1 1px,transparent 1px),linear-gradient(90deg,#fff1 1px,transparent 1px);background-size:80px 80px}}
.content{{position:absolute;left:220px;top:390px;width:1880px;border-left:14px solid {theme["accent"]};padding-left:70px}}
.label{{font-size:42px;font-weight:800;letter-spacing:12px;color:{theme["accent"]};text-transform:uppercase}}
h1{{font-size:110px;line-height:1.04;margin:38px 0 25px;letter-spacing:-4px}}
p{{font-size:42px;opacity:.78;max-width:1550px}}
</style><body><div class="grid"></div><main class="content"><div class="label">{html.escape(channel_label)}</div><h1>{html.escape(channel_label)}</h1><p>{html.escape(niche)}</p></main></body></html>"""


def build_shorts_html(chapter, theme, channel_label, words=None):
    bg = theme["bg"]
    accent = theme["accent"]
    text = theme["text"]
    heading = html.escape(chapter.get("heading", ""))
    takeaway = html.escape(chapter.get("takeaway", ""))
    kpi_value = html.escape(chapter.get("kpi_value", ""))
    kpi_label = html.escape(chapter.get("kpi_label", ""))
    channel_safe = html.escape(channel_label)
    start_t = float(chapter.get("start", 0.0))
    end_t = float(chapter.get("end", max(start_t + 1.0, 30.0)))
    words_json = json.dumps(words or []).replace("<", "\\u003c")
    kpi_html = (
        f'<div class="kpi"><div class="kpi-val">{kpi_value}</div><div class="kpi-lbl">{kpi_label}</div></div>'
        if kpi_value else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><style>
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ width:1080px; height:1920px; overflow:hidden; background:{bg}; color:{text}; font-family:Inter,-apple-system,sans-serif; }}
  .grid {{ position:absolute; inset:0; opacity:.65; background-image:linear-gradient(rgba(255,255,255,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.04) 1px,transparent 1px); background-size:56px 56px; }}
  .badge {{ position:absolute; top:110px; left:72px; color:{accent}; font-size:28px; font-weight:800; letter-spacing:4px; text-transform:uppercase; }}
  .card {{ position:absolute; left:72px; right:72px; top:220px; padding:52px; border-radius:32px; border:2px solid {accent}44; background:linear-gradient(160deg,{accent}14,rgba(0,0,0,.45)); }}
  .heading {{ font-size:74px; line-height:1.08; font-weight:900; }}
  .takeaway {{ margin-top:34px; padding-left:24px; border-left:5px solid {accent}; font-size:38px; line-height:1.4; opacity:.92; }}
  .kpi {{ margin-top:42px; text-align:center; padding:28px; border-radius:20px; background:rgba(0,0,0,.45); }}
  .kpi-val {{ color:{accent}; font-size:110px; font-weight:950; }}
  .kpi-lbl {{ font-size:28px; opacity:.85; }}
  .caption {{ position:absolute; left:64px; right:64px; bottom:320px; min-height:150px; display:flex; align-items:center; justify-content:center; text-align:center; padding:28px 36px; border-radius:24px; background:rgba(0,0,0,.78); border:2px solid {accent}66; font-size:46px; font-weight:850; line-height:1.25; }}
  .progress {{ position:absolute; left:0; bottom:0; height:12px; background:{accent}; width:0%; }}
</style></head>
<body>
  <div class="grid"></div>
  <div class="badge">{channel_safe} • SHORT</div>
  <div class="card"><div class="heading">{heading}</div><div class="takeaway">{takeaway}</div>{kpi_html}</div>
  <div class="caption" id="caption">{heading}</div>
  <div class="progress" id="progress"></div>
<script>
  const START = {start_t};
  const END = {end_t};
  const WORDS = {words_json};
  window.updateFrame = function(localSec) {{
    const dur = Math.max(1, END - START);
    const t = START + localSec;
    document.getElementById("progress").style.width = Math.min(100, Math.max(0, localSec / dur * 100)) + "%";
    const active = WORDS.filter(w => w.start >= START && w.end <= END);
    if (active.length) {{
      let idx = active.findIndex(w => t >= w.start && t <= w.end);
      if (idx < 0) idx = active.findIndex(w => w.start > t);
      if (idx < 0) idx = active.length - 1;
      const s = Math.max(0, idx - 3);
      document.getElementById("caption").textContent = active.slice(s, s + 7).map(w => w.word).join(" ");
    }}
  }};
</script></body></html>"""
