#!/usr/bin/env python3
"""Generate a self-contained local gallery (index.html) for the visual case library.

The gallery embeds a slim case index (no fetch, works over file://) and points
at previews/<id>.webp and previews/<id>.sheet.webp with relative paths, so it
opens by double-clicking the file with no server and no network. Re-run this
after INDEX.json or previews change.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
INDEX = HERE / "INDEX.json"
PREVIEWS = HERE / "previews"
OUT = HERE / "index.html"

KEYS = ("id", "name", "nameEn", "description", "station", "videoTypes",
        "visualStyle", "animation", "supports", "techniques")


def build_data():
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    cases = []
    for case in index.get("cases", []):
        item = {key: case.get(key) for key in KEYS}
        item["preview"] = (PREVIEWS / f"{case['id']}.webp").is_file()
        item["sheet"] = (PREVIEWS / f"{case['id']}.sheet.webp").is_file()
        item["detail"] = case.get("detailPath", "")
        item["code"] = case.get("codePath", "")
        cases.append(item)
    stations = []
    seen = set()
    for case in cases:
        station = case.get("station") or "其他"
        if station not in seen:
            seen.add(station)
            stations.append(station)
    return {"cases": cases, "stations": stations,
            "count": len(cases),
            "source": index.get("source", ""),
            "license": index.get("sourceLicense", "MIT")}


def render(data):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return TEMPLATE.replace("__DATA__", payload)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>视觉参考案例库 · 本地浏览</title>
<style>
  :root { --bg:#f7f7f5; --card:#fff; --ink:#1d1d1f; --muted:#6b6b70;
          --line:#e5e5e2; --accent:#c8553d; --chip:#efefec; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",
         "PingFang SC","Microsoft YaHei",sans-serif; background:var(--bg);
         color:var(--ink); }
  header { padding:24px 28px 16px; border-bottom:1px solid var(--line); background:var(--card); }
  h1 { font-size:20px; font-weight:600; margin:0 0 4px; }
  .sub { color:var(--muted); font-size:13px; }
  .toolbar { display:flex; gap:12px; align-items:center; flex-wrap:wrap; margin-top:14px; }
  input[type=search] { flex:1; min-width:220px; padding:9px 12px; border:1px solid var(--line);
    border-radius:8px; font-size:14px; background:#fff; }
  select { padding:9px 10px; border:1px solid var(--line); border-radius:8px; font-size:13px; background:#fff; }
  .layout { display:flex; align-items:flex-start; gap:24px; padding:24px 28px; }
  aside { width:210px; flex:none; }
  aside h2 { font-size:12px; color:var(--muted); font-weight:600; margin:0 0 10px; letter-spacing:.04em; }
  .cat { display:flex; justify-content:space-between; align-items:center; padding:9px 12px;
    border-radius:8px; cursor:pointer; font-size:13px; margin-bottom:3px; }
  .cat:hover { background:var(--chip); }
  .cat.active { background:var(--ink); color:#fff; }
  .cat b { font-size:11px; font-weight:500; opacity:.7; }
  main { flex:1; min-width:0; }
  .count { font-size:13px; color:var(--muted); margin-bottom:14px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(240px,1fr)); gap:16px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:12px;
    overflow:hidden; cursor:pointer; transition:transform .12s,box-shadow .12s; }
  .card:hover { transform:translateY(-2px); box-shadow:0 6px 18px rgba(0,0,0,.08); }
  .thumb { width:100%; aspect-ratio:16/9; object-fit:cover; display:block; background:#ddd; }
  .noimg { width:100%; aspect-ratio:16/9; display:flex; align-items:center; justify-content:center;
    background:repeating-linear-gradient(45deg,#f0f0ee,#f0f0ee 10px,#e8e8e5 10px,#e8e8e5 20px);
    color:var(--muted); font-size:12px; text-align:center; padding:12px; }
  .body { padding:12px 14px 14px; }
  .name { font-size:14px; font-weight:600; margin:0 0 6px; line-height:1.35; }
  .desc { font-size:12px; color:var(--muted); line-height:1.5; margin:0 0 8px;
    display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
  .tags { display:flex; gap:6px; flex-wrap:wrap; }
  .tag { font-size:11px; background:var(--chip); border-radius:20px; padding:3px 9px; color:var(--muted); }
  .mask { position:fixed; inset:0; background:rgba(0,0,0,.72); display:none;
    align-items:center; justify-content:center; padding:28px; z-index:10; }
  .mask.show { display:flex; }
  .modal { background:var(--card); border-radius:14px; max-width:920px; width:100%;
    max-height:92vh; overflow:auto; padding:22px 24px; }
  .modal .top { display:flex; justify-content:space-between; align-items:flex-start; gap:16px; }
  .modal h3 { margin:0; font-size:18px; font-weight:600; }
  .close { border:none; background:var(--chip); border-radius:8px; width:32px; height:32px;
    cursor:pointer; font-size:18px; line-height:1; color:var(--ink); flex:none; }
  .modal img { width:100%; border-radius:10px; margin:16px 0 8px; display:block; }
  .ratio { display:flex; gap:8px; margin:8px 0 14px; }
  .ratio button { border:1px solid var(--line); background:#fff; border-radius:7px;
    padding:5px 12px; font-size:12px; cursor:pointer; }
  .ratio button.active { background:var(--ink); color:#fff; }
  .meta { font-size:13px; line-height:1.7; }
  .meta dt { color:var(--muted); font-size:12px; margin-top:12px; }
  .meta dd { margin:2px 0 0; }
  .paths { margin-top:18px; padding:12px; background:var(--chip); border-radius:8px;
    font:12px/1.7 ui-monospace,Menlo,Consolas,monospace; word-break:break-all; }
  .usage { margin-top:16px; padding:12px 14px; background:#fff8f4; border:1px solid #f0d6c8; border-radius:10px; }
  .usage-h { font-size:12px; font-weight:600; color:var(--accent); margin-bottom:8px; }
  .usage input { width:100%; padding:8px 10px; border:1px solid var(--line); border-radius:7px;
    font-size:13px; margin-bottom:8px; }
  .usage-prompt { font:12px/1.7 ui-monospace,Menlo,Consolas,monospace; background:#fff;
    border:1px solid var(--line); border-radius:7px; padding:10px; word-break:break-all; margin-bottom:8px; }
  .copybtn { border:none; background:var(--accent); color:#fff; border-radius:7px;
    padding:7px 14px; font-size:12px; cursor:pointer; }
  footer { padding:20px 28px 40px; color:var(--muted); font-size:12px; line-height:1.7; }
</style>
</head>
<body>
<header>
  <h1>视觉参考案例库 · 本地浏览</h1>
  <div class="sub">点击任意卡片查看实时预览与详情。<span id="hdrCount"></span> · 来源 <span id="hdrSrc"></span>（<span id="hdrLic"></span>）</div>
  <div class="toolbar">
    <input type="search" id="q" placeholder="搜索名称、描述、风格、技术…">
    <select id="ratio"><option value="all">全部比例</option><option value="16:9">16:9</option><option value="9:16">9:16</option></select>
  </div>
</header>
<div class="layout">
  <aside><h2>风格分类</h2><div id="cats"></div></aside>
  <main><div class="count" id="count"></div><div class="grid" id="grid"></div></main>
</div>
<div class="mask" id="mask"><div class="modal" id="modal"></div></div>
<footer id="foot"></footer>
<script>
const DATA = __DATA__;
const state = { cat: "全部风格", q: "", ratio: "all", modalId: null, modalRatio: "16:9" };
const $ = s => document.querySelector(s);
$("#hdrCount").textContent = DATA.count + " 个案例";
$("#hdrSrc").textContent = DATA.source;
$("#hdrLic").textContent = DATA.license;
$("#foot").innerHTML = "本页为 todo-video-editor 内置案例库的本地浏览视图，数据取自 INDEX.json，预览图取自 previews/，无需联网。" +
  " 案例来源 " + DATA.source + "，采用 " + DATA.license + " 许可，版权归原作者；第三方素材署名见各案例 STYLE.md 与 INDEX.json。";

function renderCats() {
  const counts = {};
  DATA.cases.forEach(c => { const s = c.station || "其他"; counts[s] = (counts[s]||0)+1; });
  const all = ["全部风格", ...DATA.stations];
  $("#cats").innerHTML = all.map(s =>
    `<div class="cat ${s===state.cat?'active':''}" data-cat="${s}"><span>${s}</span><b>${s==='全部风格'?DATA.count:(counts[s]||0)}</b></div>`
  ).join("");
  document.querySelectorAll(".cat").forEach(el => el.onclick = () => { state.cat = el.dataset.cat; renderCats(); renderGrid(); });
}
function filtered() {
  return DATA.cases.filter(c => {
    if (state.cat !== "全部风格" && (c.station||"其他") !== state.cat) return false;
    if (state.ratio !== "all" && !(c.supports||[]).includes(state.ratio)) return false;
    if (state.q) {
      const hay = [c.name,c.nameEn,c.description,c.visualStyle,c.animation,(c.techniques||[]).join(" "),(c.videoTypes||[]).join(" ")].join(" ").toLowerCase();
      if (!hay.includes(state.q.toLowerCase())) return false;
    }
    return true;
  });
}
function renderGrid() {
  const items = filtered();
  $("#count").textContent = `显示 ${items.length} / ${DATA.count} 个案例`;
  $("#grid").innerHTML = items.map(c => {
    const img = c.preview ? `<img class="thumb" src="previews/${c.id}.webp" alt="${c.name}" loading="lazy">`
      : `<div class="noimg">该案例含第三方素材<br>未分发预览图</div>`;
    const tags = (c.techniques||[]).slice(0,3).map(t=>`<span class="tag">${t}</span>`).join("");
    return `<div class="card" data-id="${c.id}">${img}<div class="body"><div class="name">${c.name}</div><div class="desc">${c.description||""}</div><div class="tags">${tags}</div></div></div>`;
  }).join("");
  document.querySelectorAll(".card").forEach(el => el.onclick = () => openModal(el.dataset.id));
}
function promptText(c, topic) {
  const ratio = state.modalRatio || (c.supports||[])[0] || "16:9";
  return `用 explainer-video 的 ${c.id}（${c.name}）风格做一支 ${ratio} 视频，主题：${topic}`;
}
function refreshPrompt(c) {
  const topic = ($("#topic").value||"").trim() || "（在此填写你的视频主题）";
  $("#promptText").textContent = promptText(c, topic);
}
function copyPrompt() {
  const text = $("#promptText").textContent;
  const btn = $("#copyPrompt");
  const done = () => { btn.textContent="已复制"; setTimeout(()=>btn.textContent="复制提示词",1500); };
  const fallback = () => {
    const ta = document.createElement("textarea");
    ta.value = text; ta.style.position="fixed"; ta.style.opacity="0";
    document.body.appendChild(ta); ta.select();
    try { document.execCommand("copy"); } catch(e) {}
    document.body.removeChild(ta);
    done();
  };
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(done).catch(fallback);
  } else { fallback(); }
}
function openModal(id) {
  const c = DATA.cases.find(x=>x.id===id); if(!c) return;
  state.modalId = id;
  state.modalRatio = (c.supports||[])[0] || "16:9";
  const pic = c.sheet ? `previews/${c.id}.sheet.webp` : (c.preview ? `previews/${c.id}.webp` : null);
  const img = pic ? `<img id="bigpic" src="${pic}" alt="${c.name}">` : `<div class="noimg">该案例含第三方素材，未分发预览图</div>`;
  const ratios = (c.supports||[]).map(r=>`<button data-r="${r}">${r}</button>`).join("");
  $("#modal").innerHTML = `<div class="top"><h3>${c.name} <span style="color:var(--muted);font-size:13px;font-weight:400">${c.nameEn||""}</span></h3><button class="close" onclick="closeModal()">×</button></div>` +
    `<div class="ratio">${ratios}</div>` + img +
    `<dl class="meta"><dt>描述</dt><dd>${c.description||""}</dd>` +
    `<dt>视觉风格</dt><dd>${c.visualStyle||"—"}</dd>` +
    `<dt>动画表现</dt><dd>${c.animation||"—"}</dd>` +
    `<dt>适用场景</dt><dd>${(c.videoTypes||[]).join(" · ")||"—"}</dd>` +
    `<dt>技术</dt><dd>${(c.techniques||[]).join(" · ")||"—"}</dd></dl>` +
    `<div class="paths">详情：${c.detail||"—"}<br>源码：${c.code||"—"}</div>` +
    `<div class="usage"><div class="usage-h">用法 · 复制提示词发给 WorkBuddy</div>` +
    `<input id="topic" type="text" placeholder="输入你的视频主题，例如：十亿美元能叠出多少块百万美元立方体？">` +
    `<div class="usage-prompt" id="promptText"></div>` +
    `<button class="copybtn" id="copyPrompt">复制提示词</button></div>`;
  $("#mask").classList.add("show");
  document.querySelectorAll(".ratio button").forEach(b => b.onclick = () => {
    state.modalRatio = b.dataset.r;
    document.querySelectorAll(".ratio button").forEach(x=>x.classList.remove("active"));
    b.classList.add("active");
    refreshPrompt(c);
  });
  $("#topic").oninput = () => refreshPrompt(c);
  $("#copyPrompt").onclick = copyPrompt;
  refreshPrompt(c);
}
function closeModal(){ $("#mask").classList.remove("show"); }
$("#q").oninput = e => { state.q = e.target.value.trim(); renderGrid(); };
$("#ratio").onchange = e => { state.ratio = e.target.value; renderGrid(); };
$("#mask").onclick = e => { if(e.target.id==="mask") closeModal(); };
document.onkeydown = e => { if(e.key==="Escape") closeModal(); };
renderCats(); renderGrid();
</script>
</body>
</html>
"""


def main():
    OUT.write_text(render(build_data()), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
