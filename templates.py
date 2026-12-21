import html
import json
import re


LAYOUTS = {
    "architecture_flowchart",
    "split_comparison",
    "case_study_timeline",
    "data_curve_graph",
    "step_blueprint",
}


def build_motion_html(data, chapters_timed, theme, layout_name, channel_label, words=None):
    if layout_name not in LAYOUTS:
        raise ValueError(f"Unsupported layout: {layout_name}")

    bg = theme["bg"]
    accent = theme["accent"]
    text = theme["text"]
    chapters_json = json.dumps(chapters_timed).replace("<", "\\u003c")
    title_safe = html.escape(data["title"])
    channel_safe = html.escape(channel_label)
    words_json = json.dumps(words or []).replace("<", "\\u003c")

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
  .node,.point,.bar,.step {{ transition:transform .1s linear,opacity .1s linear; }}
  .caption {{ text-shadow:0 2px 12px rgba(0,0,0,.8); }}
</style>
</head>
<body>
  <div class="grid"></div>
  <div class="topbar"><div class="brand">{channel_safe}</div><div class="layout">{title_safe[:68]}</div></div>
  <div class="stage">
    <div><div class="chapter" id="chapter">SECTION 01</div><div class="heading" id="heading">{title_safe}</div><div class="takeaway" id="takeaway">Loading visual breakdown...</div></div>
    <div class="visual layout-{layout_name}" id="visual">
      <div class="kpi"><div class="kpi-value" id="kpiValue">01</div><div class="kpi-label" id="kpiLabel">Key System Insight</div></div>
      <div id="layoutContent"></div>
    </div>
  </div>
  <div class="caption" id="caption">{title_safe}</div><div class="progress" id="progress"></div>
<script>
  const CHAPTERS = {chapters_json};
  const WORDS = {words_json};
  const TOTAL_DUR = CHAPTERS.length ? CHAPTERS[CHAPTERS.length-1].end : 60;
  const LAYOUT = "{layout_name}";
  function layoutContent(active, index) {{
    if (LAYOUT === "architecture_flowchart") return '<div class="node node-a">INPUT</div><div class="node node-b">SYSTEM</div><div class="node node-c">OUTPUT</div>';
    if (LAYOUT === "split_comparison") return '<div class="left">BEFORE</div><div class="right">AFTER</div>';
    if (LAYOUT === "case_study_timeline") return '<div class="line"></div><div class="point" style="left:12%">01</div><div class="point" style="left:44%">02</div><div class="point" style="left:76%">03</div>';
    if (LAYOUT === "data_curve_graph") return '<div class="bar" style="left:12%;height:24%"></div><div class="bar" style="left:32%;height:42%"></div><div class="bar" style="left:52%;height:58%"></div><div class="bar" style="left:72%;height:76%"></div>';
    return '<div class="step step-1">STEP 1</div><div class="step step-2">STEP 2</div><div class="step step-3">STEP 3</div>';
  }}
  window.updateFrame = function(t) {{
    const pct = Math.min(100, Math.max(0, t/TOTAL_DUR*100));
    document.getElementById("progress").style.width=pct+"%";
    let active=CHAPTERS[0], index=0;
    for (let i=0;i<CHAPTERS.length;i++) if (t>=CHAPTERS[i].start && t<=CHAPTERS[i].end) {{ active=CHAPTERS[i]; index=i; break; }}
    if (!active) return;
    document.getElementById("chapter").textContent="SECTION "+String(index+1).padStart(2,"0")+" • {layout_name.upper()}";
    document.getElementById("heading").textContent=active.heading;
    document.getElementById("takeaway").textContent=active.takeaway;
    document.getElementById("kpiValue").textContent=active.kpi_value;
    document.getElementById("kpiLabel").textContent=active.kpi_label;
    document.getElementById("layoutContent").innerHTML=layoutContent(active,index);
    const local=Math.min(1,Math.max(0,(t-active.start)/Math.max(1,active.end-active.start)));
    const nodes=document.querySelectorAll("#layoutContent .node,#layoutContent .point,#layoutContent .bar,#layoutContent .step");
    nodes.forEach((node,i)=>{{const phase=(t*.9+i*.7)%(Math.PI*2);const anchor=node.classList.contains("node-c")?"translateX(-50%) ":"";node.style.transform=anchor+"translateY("+Math.sin(phase)*12+"px) scale("+(0.98+Math.cos(phase)*.02)+")";node.style.opacity=.72+Math.sin(phase)*.18;}});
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


def build_thumbnail_html(hook, channel_label, theme):
    hook_safe = html.escape(re.sub(r"\s+", " ", hook).strip())
    channel_safe = html.escape(channel_label)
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
</style><body><div class="frame"></div><div class="rail"></div><div class="brand">{channel_safe}</div><div class="hook">{hook_safe}</div><div class="glow"></div></body></html>"""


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
