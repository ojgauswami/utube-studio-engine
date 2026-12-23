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
    chapter_layouts=None, style_name="", broll_url=None, chapter_brolls=None,
):
    if layout_name not in LAYOUTS:
        raise ValueError(f"Unsupported layout: {layout_name}")

    bg = theme["bg"]
    accent = theme["accent"]
    text = theme["text"]
    is_tech = "TECH" in channel_label.upper() or "AI" in channel_label.upper()
    chapters_json = json.dumps(chapters_timed).replace("<", "\\u003c")
    title_safe = html.escape(data["title"])
    channel_safe = html.escape(channel_label)
    words_json = json.dumps(words or []).replace("<", "\\u003c")
    chapter_layouts_json = json.dumps(chapter_layouts or []).replace("<", "\\u003c")
    chapter_brolls_json = json.dumps(chapter_brolls or []).replace("<", "\\u003c")
    style_safe = html.escape(style_name)
    broll_element = (
        f'<video id="broll" class="broll" muted playsinline preload="auto" src="{html.escape(broll_url, quote=True)}"></video>'
        if broll_url else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.12.5/dist/gsap.min.js" defer></script>
<style>
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ width:1920px; height:1080px; overflow:hidden; background:{bg}; color:{text}; font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }}
  .backdrop-img {{ position:absolute; inset:-4%; width:108%; height:108%; object-fit:cover; opacity:.26; filter:saturate(.8) contrast(1.12) blur(1px); transform-origin:center center; transition:opacity .4s ease; }}
  .vignette {{ position:absolute; inset:0; background:radial-gradient(circle at 68% 42%, {accent}18, transparent 48%), linear-gradient(180deg, rgba(0,0,0,.35) 0%, rgba(0,0,0,.62) 100%); z-index:0; }}
  .grid {{ position:absolute; inset:0; opacity:.55; background-image:linear-gradient(rgba(255,255,255,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.035) 1px,transparent 1px); background-size:64px 64px; z-index:1; }}
  .topbar {{ position:absolute; left:72px; right:72px; top:38px; height:72px; display:flex; align-items:center; justify-content:space-between; border-bottom:1px solid rgba(255,255,255,.14); z-index:2; }}
  .brand {{ display:flex; align-items:center; gap:14px; color:{accent}; font-size:21px; font-weight:800; letter-spacing:2.5px; text-transform:uppercase; }}
  .brand-dot {{ width:12px; height:12px; border-radius:50%; background:{accent}; box-shadow:0 0 18px {accent}; }}
  .layout {{ font-size:17px; opacity:.72; letter-spacing:2px; text-transform:uppercase; padding:8px 16px; border:1px solid rgba(255,255,255,.14); border-radius:999px; background:rgba(0,0,0,.35); }}
  .stage {{ position:absolute; left:72px; right:72px; top:138px; bottom:176px; display:grid; grid-template-columns:1.05fr .95fr; gap:52px; align-items:center; z-index:2; }}
  .chapter {{ display:inline-block; color:{accent}; font-size:19px; font-weight:800; letter-spacing:3px; padding:6px 14px; border-radius:8px; background:{accent}18; border:1px solid {accent}44; }}
  .heading {{ margin-top:20px; font-size:clamp(38px, 3.1vw, 58px); line-height:1.1; font-weight:900; letter-spacing:-1.5px; text-shadow:0 8px 30px rgba(0,0,0,.6); }}
  .takeaway {{ margin-top:26px; max-width:820px; padding:18px 24px; border-left:5px solid {accent}; background:linear-gradient(90deg, rgba(255,255,255,.06), transparent); border-radius:0 14px 14px 0; font-size:clamp(22px, 1.5vw, 29px); line-height:1.45; opacity:.94; }}
  .visual {{ height:610px; border:1px solid rgba(255,255,255,.16); border-radius:28px; background:radial-gradient(circle at 50% 35%,{accent}22,rgba(0,0,0,.55) 68%); box-shadow:0 28px 90px rgba(0,0,0,.62), inset 0 1px 0 rgba(255,255,255,.12); position:relative; overflow:hidden; }}
  .visual-tag {{ position:absolute; top:20px; right:24px; font-family:{"'JetBrains Mono', monospace" if is_tech else "inherit"}; font-size:14px; letter-spacing:2px; color:{accent}; opacity:.75; text-transform:uppercase; }}
  .kpi {{ position:absolute; left:48px; right:48px; top:120px; text-align:center; }}
  .kpi-value {{ color:{accent}; font-size:146px; line-height:1; font-weight:950; text-shadow:0 0 46px {accent}75; }}
  .kpi-value.insight {{ font-size:44px; line-height:1.25; }}
  .kpi-label {{ margin-top:18px; font-size:26px; letter-spacing:3px; opacity:.88; text-transform:uppercase; }}
  .caption {{ position:absolute; left:140px; right:140px; bottom:44px; min-height:94px; display:flex; flex-wrap:wrap; gap:8px; align-items:center; justify-content:center; text-align:center; border-radius:20px; background:rgba(8,10,16,.84); border:1px solid {accent}44; box-shadow:0 16px 44px rgba(0,0,0,.65); padding:18px 34px; font-size:33px; font-weight:800; z-index:3; }}
  .caption .word {{ transition:color .08s ease, transform .08s ease; opacity:.82; }}
  .caption .word.active {{ color:{accent}; opacity:1; transform:scale(1.06); text-shadow:0 0 20px {accent}66; }}
  .progress {{ position:absolute; left:0; bottom:0; height:8px; background:linear-gradient(90deg,{accent},{text}); width:0%; z-index:4; box-shadow:0 0 18px {accent}; }}
  .broll {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; opacity:.22; filter:saturate(.75) contrast(1.1); }}
  .svg-layer {{ position:absolute; inset:0; width:100%; height:100%; pointer-events:none; }}
  .layout-architecture_flowchart #layoutContent {{ display:grid; grid-template-columns:1fr 1fr; grid-template-rows:1fr 1fr; gap:24px; padding:56px 36px 36px; }}
  .layout-architecture_flowchart .node {{ position:relative; width:100%; height:100%; max-height:220px; padding:18px; border:2px solid {accent}; border-radius:18px; background:linear-gradient(145deg,{accent}24,rgba(0,0,0,.65)); box-shadow:0 14px 40px rgba(0,0,0,.55); display:flex; align-items:center; justify-content:center; text-align:center; font-size:clamp(18px, 1.15vw, 22px); line-height:1.25; font-weight:800; }}
  .layout-architecture_flowchart .node-c {{ grid-column:1 / span 2; justify-self:center; width:70%; }}
  .layout-split_comparison #layoutContent {{ display:grid; grid-template-columns:1fr 1fr; gap:24px; padding:56px 32px 36px; }}
  .layout-split_comparison .left,.layout-split_comparison .right {{ position:relative; width:100%; height:100%; padding:24px; border-radius:22px; background:linear-gradient(180deg,{accent}1a,rgba(0,0,0,.45)); border:1px solid {accent}44; display:flex; flex-direction:column; gap:14px; align-items:center; justify-content:center; text-align:center; font-size:26px; line-height:1.3; font-weight:800; overflow:hidden; }}
  .layout-split_comparison .right {{ border-color:rgba(255,255,255,.22); }}
  .layout-split_comparison small {{ font-size:14px; letter-spacing:3px; color:{accent}; }}
  .layout-kinetic_hook .hook-title {{ position:absolute; inset:64px 44px; display:grid; place-items:center; text-align:center; font-size:64px; line-height:1.08; font-weight:950; color:{accent}; text-shadow:0 12px 44px #000; overflow:hidden; }}
  .layout-kinetic_hook .hook-title small {{ display:block; margin-top:18px; font-size:26px; color:{text}; opacity:.88; font-weight:700; }}
  .layout-kinetic_hook .hook-rule {{ position:absolute; left:16%; right:16%; top:50%; height:4px; background:{accent}; opacity:.35; box-shadow:0 0 28px {accent}; }}
  .layout-timeline_progression .timeline {{ position:absolute; left:10%; right:10%; top:50%; height:6px; background:linear-gradient(90deg,{accent}30,{accent}); border-radius:4px; }}
  .layout-timeline_progression .point {{ position:absolute; top:calc(50% - 52px); width:200px; min-height:96px; max-height:130px; padding:12px; border-radius:20px; background:{accent}; color:{bg}; display:grid; place-items:center; text-align:center; font-size:20px; line-height:1.2; font-weight:900; box-shadow:0 14px 36px rgba(0,0,0,.5); overflow:hidden; }}
  .layout-timeline_progression .timeline-runner {{ position:absolute; left:0; top:-11px; width:28px; height:28px; border-radius:50%; background:{text}; border:4px solid {accent}; box-shadow:0 0 26px {accent}; }}
  .layout-closing_punchline .closing {{ position:absolute; inset:64px 48px; display:grid; place-items:center; text-align:center; font-size:48px; line-height:1.18; font-weight:900; overflow:hidden; }}
  .layout-closing_punchline .closing::after {{ content:""; position:absolute; left:24%; right:24%; bottom:12%; height:6px; background:{accent}; box-shadow:0 0 34px {accent}; border-radius:6px; }}
  #layoutContent {{ position:absolute; inset:0; }}
  .layout-step_blueprint #layoutContent,.layout-case_study_timeline #layoutContent,.layout-data_curve_graph #layoutContent {{ display:flex; flex-direction:column; justify-content:center; gap:22px; padding:56px 56px 36px; }}
  .step {{ position:relative; width:100%; min-height:96px; max-height:136px; padding:14px 22px; border:2px solid {accent}; border-radius:18px; background:rgba(0,0,0,.52); display:flex; align-items:center; justify-content:center; text-align:center; font-size:24px; line-height:1.25; font-weight:800; overflow:hidden; }}
  .step-2 {{ background:{accent}20; }}
</style>
</head>
<body>
  <svg id="svgAmbient" class="svg-ambient" viewBox="0 0 1920 1080" style="position:absolute;inset:0;width:100%;height:100%;opacity:0.35;z-index:0;pointer-events:none;"></svg>
  {broll_element}
  <img id="chapterBackdrop" class="backdrop-img" style="display:none" alt="">
  <div class="vignette"></div>
  <div class="grid"></div>
  <div class="topbar"><div class="brand"><span class="brand-dot"></span>{channel_safe}</div><div class="layout">{style_safe or title_safe[:68]}</div></div>
  <div class="stage">
    <div><div class="chapter" id="chapter">SECTION 01</div><div class="heading" id="heading">{title_safe}</div><div class="takeaway" id="takeaway">Loading visual breakdown...</div></div>
    <div class="visual layout-{layout_name}" id="visual">
      <div class="visual-tag" id="visualTag">{"SYS // DIAGRAM" if is_tech else "CASE // INSIGHT"}</div>
      <div id="layoutContent"></div>
    </div>
  </div>
  <div class="caption" id="caption">{title_safe}</div><div class="progress" id="progress"></div>
<script>
  const CHAPTERS = {chapters_json};
  const WORDS = {words_json};
  const CHAPTER_LAYOUTS = {chapter_layouts_json};
  const CHAPTER_BROLLS = {chapter_brolls_json};
  const IS_TECH = {"true" if is_tech else "false"};
  function ensureAmbient(t) {{
    const svg = document.getElementById("svgAmbient");
    if (!svg) return;
    if (!svg.dataset.init) {{
      svg.dataset.init = "1";
      let shapes = "";
      for (let i = 0; i < 14; i++) {{
        const cx = 140 + ((i * 293) % 1640);
        const cy = 120 + ((i * 197) % 840);
        const r = 18 + (i % 5) * 14;
        shapes += IS_TECH
          ? `<rect class="amb" data-i="${{i}}" x="${{cx}}" y="${{cy}}" width="${{r}}" height="${{r}}" rx="4" fill="none" stroke="{accent}" stroke-width="1.5" opacity="0.45"/>`
          : `<circle class="amb" data-i="${{i}}" cx="${{cx}}" cy="${{cy}}" r="${{r}}" fill="none" stroke="{accent}" stroke-width="1.5" opacity="0.4"/>`;
      }}
      svg.innerHTML = shapes;
    }}
    svg.querySelectorAll(".amb").forEach((el, idx) => {{
      const dx = Math.sin(t * 0.6 + idx) * 18;
      const dy = Math.cos(t * 0.5 + idx * 0.7) * 14;
      const rot = (t * 14 + idx * 25) % 360;
      el.setAttribute("transform", `translate(${{dx.toFixed(1)}} ${{dy.toFixed(1)}}) rotate(${{rot.toFixed(1)}} 960 540)`);
    }});
  }}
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
    if (visualLayout === "kinetic_hook") return `<div class="hook-rule"></div><div class="hook-title">${{heading}}<small>${{shortTakeaway}}</small></div>`;
    if (visualLayout === "timeline_progression") return `<div class="timeline"><span class="timeline-runner"></span></div><div class="point" style="left:9%">${{previous}}</div><div class="point" style="right:9%">${{next}}</div>`;
    if (visualLayout === "data_callout") {{
      const metric=active.kpi_value ? escapeHtml(active.kpi_value) : shortTakeaway;
      const label=active.kpi_label ? escapeHtml(active.kpi_label) : "KEY INSIGHT";
      return `<div class="kpi"><div class="kpi-value ${{active.kpi_value ? "" : "insight"}}">${{metric}}</div><div class="kpi-label">${{label}}</div></div>`;
    }}
    if (visualLayout === "closing_punchline") return `<div class="closing">${{takeaway}}</div>`;
    if (visualLayout === "architecture_flowchart") return `<svg class="svg-layer" viewBox="0 0 800 610"><path d="M210 192 L590 192 M210 245 L400 440 M590 245 L400 440" stroke="{accent}" stroke-width="3" stroke-dasharray="10 8" fill="none" opacity="0.55"/></svg><div class="node node-a">${{heading}}</div><div class="node node-b">${{shortTakeaway}}</div><div class="node node-c">${{next}}</div>`;
    if (visualLayout === "split_comparison") return `<div class="left"><small>THE IDEA</small>${{heading}}</div><div class="right"><small>WHY IT MATTERS</small>${{takeaway}}</div>`;
    return `<div class="step step-1">${{previous}}</div><div class="step step-2">${{heading}}</div><div class="step step-3">${{next}}</div>`;
  }}
  window.updateFrame = function(t) {{
    ensureAmbient(t);
    const pct = Math.min(100, Math.max(0, t/TOTAL_DUR*100));
    document.getElementById("progress").style.width=pct+"%";
    let active=CHAPTERS[0], index=0;
    for (let i=0;i<CHAPTERS.length;i++) if (t>=CHAPTERS[i].start && t<=CHAPTERS[i].end) {{ active=CHAPTERS[i]; index=i; break; }}
    if (!active) return;
    const base=CHAPTER_LAYOUTS[index] || LAYOUTS[index%LAYOUTS.length];
    const sceneTick=Math.floor((t-active.start)/4.5);
    const visualLayout=LAYOUTS[(LAYOUTS.indexOf(base)+sceneTick)%LAYOUTS.length];
    const visual=document.getElementById("visual");
    if(visual.dataset.layout!==visualLayout || visual.dataset.chapter!==String(index)) {{
      visual.dataset.layout=visualLayout;
      visual.dataset.chapter=String(index);
      visual.className="visual layout-"+visualLayout;
      document.getElementById("layoutContent").innerHTML=layoutContent(active,index,visualLayout);
      document.getElementById("visualTag").textContent=visualLayout.replace(/_/g," ").toUpperCase();
      if (window.gsap) {{
        window.gsap.fromTo("#layoutContent > *", {{y:16, opacity:0.2}}, {{y:0, opacity:1, duration:0.35, stagger:0.06, ease:"power2.out"}});
      }}
    }}
    const bgImg=document.getElementById("chapterBackdrop");
    const chapterBroll=CHAPTER_BROLLS[index];
    if (chapterBroll && bgImg) {{
      if (bgImg.dataset.src !== chapterBroll) {{
        bgImg.dataset.src = chapterBroll;
        bgImg.src = chapterBroll;
        bgImg.style.display = "block";
      }}
      const local=Math.min(1,Math.max(0,(t-active.start)/Math.max(1,active.end-active.start)));
      const zoom=1.0 + local*0.10;
      const panX=(index%2===0 ? -1 : 1) * local * 18;
      bgImg.style.transform=`scale(${{zoom.toFixed(4)}}) translateX(${{panX.toFixed(1)}}px)`;
    }}
    document.getElementById("chapter").textContent="SECTION "+String(index+1).padStart(2,"0")+" • {layout_name.upper()}";
    document.getElementById("heading").textContent=active.heading;
    document.getElementById("takeaway").textContent=active.takeaway;
    const local=Math.min(1,Math.max(0,(t-active.start)/Math.max(1,active.end-active.start)));
    const nodes=document.querySelectorAll("#layoutContent .node,#layoutContent .point,#layoutContent .step");
    nodes.forEach((node,i)=>{{const phase=(t*1.1+i*.8)%(Math.PI*2);node.style.transform="translateY("+Math.sin(phase)*4+"px)";}});
    const runner=document.querySelector("#layoutContent .timeline-runner");
    if(runner) runner.style.left=(local*96)+"%";
    const activeWords=WORDS.filter(word=>word.start>=active.start && word.end<=active.end);
    const captionEl=document.getElementById("caption");
    if(activeWords.length) {{
      let wordIndex=activeWords.findIndex(word=>t>=word.start && t<=word.end);
      if(wordIndex<0) wordIndex=activeWords.findIndex(word=>word.start>t);
      if(wordIndex<0) wordIndex=activeWords.length-1;
      const start=Math.max(0,wordIndex-4);
      const slice=activeWords.slice(start,start+10);
      captionEl.innerHTML=slice.map((word,idx)=>`<span class="word ${{(start+idx)===wordIndex ? "active" : ""}}">${{escapeHtml(word.word)}}</span>`).join(" ");
    }} else {{
      const words=active.narration.split(" ");
      const wordIndex=Math.min(words.length-1,Math.floor(local*words.length));
      const start=Math.max(0,wordIndex-4);
      const slice=words.slice(start,start+10);
      captionEl.innerHTML=slice.map((word,idx)=>`<span class="word ${{(start+idx)===wordIndex ? "active" : ""}}">${{escapeHtml(word)}}</span>`).join(" ");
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
  .vignette {{ position:absolute; inset:0; background:radial-gradient(circle at 50% 35%, {accent}22, transparent 58%); }}
  .grid {{ position:absolute; inset:0; opacity:.55; background-image:linear-gradient(rgba(255,255,255,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.04) 1px,transparent 1px); background-size:56px 56px; }}
  .badge {{ position:absolute; top:110px; left:72px; color:{accent}; font-size:26px; font-weight:800; letter-spacing:4px; text-transform:uppercase; padding:10px 20px; border:1px solid {accent}55; border-radius:999px; background:rgba(0,0,0,.4); }}
  .card {{ position:absolute; left:72px; right:72px; top:220px; padding:52px; border-radius:32px; border:2px solid {accent}55; background:linear-gradient(160deg,{accent}18,rgba(0,0,0,.55)); box-shadow:0 24px 80px rgba(0,0,0,.6); }}
  .heading {{ font-size:74px; line-height:1.08; font-weight:950; letter-spacing:-1.5px; }}
  .takeaway {{ margin-top:34px; padding-left:24px; border-left:5px solid {accent}; font-size:38px; line-height:1.4; opacity:.94; }}
  .kpi {{ margin-top:42px; text-align:center; padding:28px; border-radius:20px; background:rgba(0,0,0,.5); border:1px solid {accent}44; }}
  .kpi-val {{ color:{accent}; font-size:110px; font-weight:950; }}
  .kpi-lbl {{ font-size:28px; opacity:.85; }}
  .caption {{ position:absolute; left:64px; right:64px; bottom:320px; min-height:150px; display:flex; flex-wrap:wrap; gap:10px; align-items:center; justify-content:center; text-align:center; padding:28px 36px; border-radius:24px; background:rgba(8,10,16,.84); border:2px solid {accent}66; font-size:48px; font-weight:900; line-height:1.25; }}
  .caption .word.active {{ color:{accent}; transform:scale(1.08); text-shadow:0 0 20px {accent}77; }}
  .progress {{ position:absolute; left:0; bottom:0; height:12px; background:linear-gradient(90deg,{accent},{text}); width:0%; }}
</style></head>
<body>
  <div class="vignette"></div>
  <div class="grid"></div>
  <div class="badge">{channel_safe} • SHORT</div>
  <div class="card"><div class="heading">{heading}</div><div class="takeaway">{takeaway}</div>{kpi_html}</div>
  <div class="caption" id="caption">{heading}</div>
  <div class="progress" id="progress"></div>
<script>
  const START = {start_t};
  const END = {end_t};
  const WORDS = {words_json};
  const escapeHtml = v => String(v ?? "").replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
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
      const slice = active.slice(s, s + 7);
      document.getElementById("caption").innerHTML = slice.map((w, i) => `<span class="word ${{(s+i)===idx ? "active" : ""}}">${{escapeHtml(w.word)}}</span>`).join(" ");
    }}
  }};
</script></body></html>"""
