"""Build a standalone WorkBuddy release without editing the installed skill."""
import json
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "todo-video-editor"
SOURCE = ROOT / "skills" / NAME
LIMIT = 3_000_000
UNPACKED_LIMIT = 3_000_000
FILE_LIMIT = 500
META = """display_name: "土豆视频编辑"
display_name_en: "Tudou Video Editor"
author: "土豆"
description_zh: "用自然语言创作和剪辑视频，浏览动画案例、设计分镜、制作配音并在 OpenFilm 预览成片。"
description_en: "Create and edit videos with OpenFilm. Explore animation references, plan shots, add narration and preview the result."
examples_zh:
  - "给普通观众做一支竖屏科普动画，讲一条消息怎样跨越大洋。"
  - "打开最近的视频项目，检查镜头衔接和字幕。"
examples_en:
  - "Plan a vertical animation about how a message crosses an ocean."
  - "Review the cuts and captions in my latest project."
"""

USAGE_NOTICE = """## 使用条件与授权说明（使用前必读）

- **服务提供方**：本地视频制作依赖 OpenFilm（MIT）；在线图片、视频、配音、音乐、音效、语音转写等媒体生成由 Todo Studio（`https://api.chutuhao.com`，提供方：土豆 / chutuhao.com）提供，并非 OpenFilm 官方服务。
- **用途**：仅用于按用户指令生成当前视频项目所需的媒体素材与音色列表，不读取无关个人文件，不截取对话内容。
- **授权方式**：首次使用在线媒体服务时，由用户本人在浏览器完成设备授权确认；凭据仅保存在本机 `~/.openfilm/providers.json`，不随本技能包分发，也不上传。用户可删除本机对应凭据或联系服务提供方撤销授权。已授权范围内的凭据到期续期在本机完成，不代替用户发起新的授权。
- **费用与额度**：案例检索、分镜设计、本地预览与渲染不联网、不消耗额度；在线媒体生成可能消耗账号额度或产生费用，由用户账号承担。涉及付费或额度的操作前会予以说明，并须在用户确认范围内执行。本技能包不含任何账号、密钥或预付额度。
- **主要限制**：需本机安装 OpenFilm CLI、Node.js 22.18+、Python 3.10+ 与 ffmpeg；首次环境修复会下载 Node、FFmpeg 与绘图浏览器（约 100 MB）。本市场版案例库提供静态封面与设计说明，不含单案例 demo 源码与连续帧预览。
"""

README = """# 土豆视频编辑（todo-video-editor）

用自然语言策划、制作、剪辑和预览动画短片：基于 OpenFilm 原生规范，提供分镜与视觉风格设计、132 个视觉参考案例、本地预览与渲染，以及可选的在线媒体生成能力。

## 使用条件与授权说明（使用前必读）

- **服务提供方**：本地视频制作依赖 OpenFilm（MIT）；在线图片、视频、配音、音乐、音效、语音转写等媒体生成由 Todo Studio（`https://api.chutuhao.com`，提供方：土豆 / chutuhao.com）提供，并非 OpenFilm 官方服务。
- **用途**：仅用于按用户指令生成当前视频项目所需的媒体素材与音色列表，不读取无关个人文件，不截取对话内容。
- **授权方式**：首次使用在线媒体服务时，由用户本人在浏览器完成设备授权确认；凭据仅保存在本机 `~/.openfilm/providers.json`，不随本技能包分发，也不上传。用户可删除本机对应凭据或联系服务提供方撤销授权。已授权范围内的凭据到期续期在本机完成，不代替用户发起新的授权。
- **费用与额度**：案例检索、分镜设计、本地预览与渲染不联网、不消耗额度；在线媒体生成可能消耗账号额度或产生费用，由用户账号承担。涉及付费或额度的操作前会予以说明，并须在用户确认范围内执行。本技能包不含任何账号、密钥或预付额度。
- **主要限制**：需本机安装 OpenFilm CLI、Node.js 22.18+、Python 3.10+ 与 ffmpeg；首次环境修复会下载 Node、FFmpeg 与绘图浏览器（约 100 MB）。本市场版案例库提供静态封面与设计说明，不含单案例 demo 源码与连续帧预览。

## 使用方式

安装后在对话中说明视频主题、受众与时长即可开始；也可以先问「帮助」查看示例，或让技能打开已有项目。详细工作流见 `SKILL.md`，运行环境见 `references/runtime.md`。

## 版本与更新

本包由 WorkBuddy 技能市场管理更新，不通过本地安装器自行覆盖。

## 许可

本技能脚本与文档采用 MIT License（见 `LICENSE`）；OpenFilm、explainer-video 及第三方素材的许可与署名见 `NOTICE.md`。
"""


def read(p):
    return p.read_text(encoding="utf-8")


def write(p, text):
    p.write_text(text, encoding="utf-8", newline="\n")


def replace(text, old, new):
    if old not in text:
        raise ValueError(f"Source changed, check WorkBuddy build rule: {old[:50]}")
    return text.replace(old, new)


def section(text, start, end, content):
    a = text.index(start)
    b = text.index(end, a)
    return text[:a] + content + "\n\n" + text[b:]


def stage(dest):
    # Allowlist: flat two-level layout only (root/<dir>/<file>).
    for pattern in ("SKILL.md", "NOTICE.md", "openfilm.json", "scripts/*.py",
                    "scripts/*.mjs", "references/*.md", "animation-library/*.mjs",
                    "visual-cases/LICENSE*.txt", "visual-cases/facets.json"):
        for src in SOURCE.glob(pattern):
            target = dest / src.relative_to(SOURCE)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
    shutil.copyfile(ROOT / "LICENSE", dest / "LICENSE")
    v = dest / "visual-cases"
    original = SOURCE / "visual-cases"
    # The bundled Explainer runtime (1.5 MB unpacked) only serves full demo
    # sources, which the market build does not ship. Drop it to stay under the
    # 3 MB unpacked budget.
    (dest / "scripts/prepare-case.mjs").unlink()

    preview_meta = {}
    data = json.loads(read(original / "INDEX.json"))
    data["usage"] = "按 detailPath 阅读案例说明。市场版提供静态封面与设计说明。"
    for item in data["cases"]:
        cid = item["id"]
        if not re.fullmatch("[a-z0-9_-]+", cid):
            raise ValueError(cid)
        for key in ("demoPath", "codePath"):
            item.pop(key, None)
        item["detailPath"] = f"visual-cases/case-{cid}.md"
        if item.get("metaPath"):
            item["metaPath"] = f"visual-cases/case-{cid}.json"
        item["openfilmFit"] = "参考视觉设计，按本机 OpenFilm 原生规范自主实现。"
        shutil.copyfile(original / "cases" / cid / "STYLE.md", v / f"case-{cid}.md")
        shutil.copyfile(original / "cases" / cid / "style.json", v / f"case-{cid}.json")
        info = json.loads(read(original / "previews" / (cid + ".json")))
        cover = bool(info.get("cover"))
        if cover:
            if item.get("thirdPartyAssets"):
                raise ValueError("Review preview rights: " + cid)
            shutil.copyfile(original / "previews" / (cid+".webp"), v / f"preview-{cid}.webp")
        preview_meta[cid] = {"cover": cover}
    write(v / "previews.json", json.dumps(preview_meta, ensure_ascii=False, separators=(",", ":")))
    write(v / "INDEX.json", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    gallery = runpy.run_path(str(original / "build_gallery.py"))
    gallery["build_data"].__globals__.update(INDEX=v/"INDEX.json", PREVIEWS=v)
    gdata = gallery["build_data"]()
    for row in gdata["cases"]:
        row["preview"] = preview_meta.get(row["id"], {}).get("cover", False)
        row["sheet"] = False
        row["code"] = ""
    html = gallery["render"](gdata)
    html = replace(html, '<br>源码：${c.code||"—"}', '<br>市场版提供静态封面与设计说明')
    html = (html.replace("previews/${c.id}", "preview-${c.id}")
                .replace("预览图取自 previews/", "预览图取自当前目录"))
    write(v / "index.html", html.replace("视觉参考案例库 · 本地浏览","土豆视频编辑 · 视觉参考案例库"))
    adapt_scripts(dest)
    adapt_docs(dest)


def adapt_scripts(dest):
    # The full distribution retains source copying and index rebuild support.
    p = dest / "scripts/search_cases.py"
    text = section(read(p), "def build():", "def search(", "")
    text = section(text, '    parser.add_argument("--build"', '    args = parser.parse_args()', '')
    text = section(text, '    if args.build:', '    if args.terms:', '')
    text = replace(text, "elif not args.build:", "else:")
    text = replace(text,
        '        folder = VISUAL / "previews"\n'
        '        info = folder / (name+".json")\n'
        '        meta = json.loads(info.read_text(encoding="utf-8")) if info.exists() else {}\n'
        '        base = VISUAL / "cases" / name\n'
        '        entry = {"id": name, "name": row["name"], "description": row["description"], "clues": matches,\n'
        '                 "style": str(base/"STYLE.md"), "code": str(base/"demo/index.html")}\n'
        '        for key, ext in (("cover", ".webp"), ("sheet", ".sheet.webp")):\n'
        '            path = folder / (name+ext)',
        '        meta_file = VISUAL / "previews.json"\n'
        '        meta = json.loads(meta_file.read_text(encoding="utf-8")).get(name, {}) if meta_file.is_file() else {}\n'
        '        entry = {"id": name, "name": row["name"], "description": row["description"], "clues": matches,\n'
        '                 "style": str(VISUAL / f"case-{name}.md")}\n'
        '        for key, ext in (("cover", ".webp"), ("sheet", ".sheet.webp")):\n'
        '            path = VISUAL / f"preview-{name}{ext}"')
    write(p, text.replace('score, "sheet" in entry', 'score, "cover" in entry'))
    p = dest / "scripts/service.py"
    text = read(p)
    old = '''    if no_login:
        print("fix: login skipped (--no-login)")
    else:
        snap = settings_snapshot()
        # A stored key can still be rejected by the service; verify it before
        # skipping login, otherwise an expired key leaves the skill unusable.
        key_usable = (snap["platform_plain"] and not snap["platform_expired"]
                      and check_platform_key()[0])
        if key_usable:
            print("fix: platform key already usable")
        else:
            print("fix: platform key missing/sealed/expired/rejected; recovering credentials")
            rc = cmd_login(force=True)
            if rc != 0:
                print("fix: login was not completed")'''
    new = '''    # Market build: runtime repair never initiates account authorization.
    # Online media sign-in is always confirmed by the user via `service.py login`.
    print("fix: sign-in is not automatic; run `python scripts/service.py login` if online media is needed")'''
    text = replace(text, old, new)
    write(p, text)


def adapt_docs(dest):
    p = dest / "SKILL.md"
    text = replace(read(p), "name: "+NAME+"\n", "name: "+NAME+"\n"+META)
    text = text.replace("# Todo Video Editor", "# 土豆视频编辑").replace("图度配音","配音")
    text = text.replace("图度 Studio Gateway","Todo Studio Gateway").replace("图度设备授权","设备授权")
    text = text.replace("复用Todo Studio Gateway", "复用 Todo Studio Gateway")
    text = replace(text,"选用案例时优先复用成熟实现，必要时运行 `node scripts/prepare-case.mjs 案例ID 项目目录 9:16`（横屏用 16:9）。",
        "市场版保留案例说明与静态封面，不含案例源码、连续帧和 Explainer 运行时。根据参考画面按本机 OpenFilm 原生规范原创实现。")
    text = section(text, "- 每个新会话首次实际使用", "- 用户刚安装或更新", "- 此版本由 WorkBuddy 技能市场管理更新。需要更新时请使用市场入口，勿用完整版安装器覆盖。")
    text = replace(text, "# 土豆视频编辑\n\n## 1. 核心职责与边界",
        "# 土豆视频编辑\n\n"+USAGE_NOTICE+"\n## 1. 核心职责与边界")
    text = replace(text,
        "- 登录直接使用设备授权；不要求配置地址、key、provider 或写死模型。",
        "- 登录由用户本人通过设备授权在浏览器确认；不要求配置地址、key、provider 或写死模型，不自动代为授权。")
    text = replace(text,
        "（1）设备授权登录页（仅 `cmd_login` 的 `webbrowser.open`）",
        "（1）用户主动执行 `service.py login` 时的设备授权登录页（仅 `cmd_login` 的 `webbrowser.open`）")
    p_runtime = dest / "references/runtime.md"
    write(p_runtime, section(read(p_runtime), "### 更新 skill 本体", "### 检查状态", "### 更新技能\n\n请通过 WorkBuddy 技能市场管理此版本。"))
    write(p, text)
    write(p_runtime, re.sub(r"^python scripts/service\.py update.*\n", "", read(p_runtime), flags=re.M))
    rt = read(p_runtime)
    rt = replace(rt,
        "**不要让用户输入 API 地址、key 或选服务商。** 如果账号没登录，只做一次登录：",
        "**不需要用户手动配置 API 地址、key 或服务商。** 首次使用在线媒体服务时，由用户本人执行一次登录：")
    rt = replace(rt,
        "- platform key 缺失、过期或被桌面端封存：自动拉起直连 api.chutuhao.com 的设备登录，等待用户在浏览器授权",
        "- platform key 缺失、过期或被桌面端封存：不自动发起登录；提示用户按需运行 `python scripts/service.py login`，由用户本人在浏览器完成 Todo Studio 设备授权确认")
    rt = replace(rt,
        "`doctor --fix` 在检测到 key 缺失、过期、被封存或被服务端拒绝时会自动走同一恢复流程；只有 refresh token 也失效才需要用户在浏览器完成授权，skill 会自动等待结果（最长 5 分钟）",
        "`doctor --fix` 只修复本机运行时，不发起账号授权；当在线服务凭据缺失、过期、被封存或被服务端拒绝时，需由用户运行 `service.py login` 在浏览器完成授权确认（最长等待 5 分钟），不代替用户授权")
    rt = replace(rt,
        "3. 只有 refresh token 也失效时，才走设备授权：",
        "3. 只有已保存的续期凭据同样失效时，才提示用户重新走设备授权：")
    rt = replace(rt,
        "# 跳过本地校验，强制重新换取 key（仍先尝试 refresh token，必要时才要求浏览器授权）：",
        "# 跳过本地校验，强制重新换取 key（仍先尝试本地续期凭据，必要时提示用户重新在浏览器授权）：")
    rt = replace(rt,
        "日常查询/生成遇到 401/403 时，`studio` 会自动用已保存的 refresh token 换 key 并重试一次",
        "日常查询/生成遇到 401/403 时，`studio` 会在已授权范围内用本地续期凭据换 key 并重试一次")
    write(p_runtime, rt)
    write(dest / "README.md", README)
    p = dest / "NOTICE.md"
    notice = read(p).replace("图度线上素材服务", "线上素材服务").replace("由 todo / 图度提供", "市场展示名为土豆视频编辑")
    notice = replace(notice, "登录凭据写入 OpenFilm 的 `providers.json`。",
        "登录凭据仅保存在本机 OpenFilm 的 `providers.json`，不随包分发，也不上传。")
    notice = notice.replace("visual-cases/previews 的代表图", "visual-cases/ 中的 `preview-*` 代表图")
    write(p, notice)
    p = dest / "references/media.md"
    write(p, read(p).replace("# 图度 Gateway", "# Gateway"))
    p = dest / "openfilm.json"
    write(p, read(p).replace("Todo 视频编辑","土豆视频编辑").replace("Todo Video Editor","Tudou Video Editor").replace("图度 Gateway","媒体 Gateway"))
    p = dest / "references/visual-cases.md"
    text = read(p).split("## 扩展案例库")[0]
    text = section(text, "- `cases/<slug>/demo/index.html`", "## 本地浏览页", "- 市场版提供静态封面与案例设计说明。没有预览时按文字说明评估。")
    text = text.replace("核实语境和源码","核实案例说明")
    text = text.replace("详情与源码路径","详情路径")
    text = section(text,"- 用看图工具实际查看","- 需要实现运动时", "- 查看候选 cover 封面，明确标为参考图。静帧无法证明运动质量。第三方素材案例只显示说明。")
    text = text.replace("查看 cover 与 sheet，必要时按 style 和 code 路径核对机制","查看可用的 cover 和 style 设计说明，技术线索仅供检索")
    text = section(text,"## 技术检索与迁移","## 许可证与素材",
        "## 技术检索与迁移\n\n依据案例说明选择可迁移的机制，结合动画计算模块和实际试片验证。市场版没有单案例源码与 Explainer 运行时，按本机 OpenFilm 原生规范自主实现，不引用缺失路径，不自动获取外部脚本。\n")
    text = (text.replace("`cases/<slug>/STYLE.md`", "`case-<slug>.md`")
                .replace("`cases/<slug>/style.json`", "`case-<slug>.json`")
                .replace("图片走 `previews/`", "图片走同目录 `preview-*.webp`"))
    write(p, text)

def validate(folder):
    text = read(folder/"SKILL.md")
    header = text.split("---", 2)[1]
    for key in ("name","display_name","display_name_en","description","description_zh",
                "description_en","author","version"):
        if not re.search("^"+key+r": +\S",header,re.M):
            raise ValueError("Missing field: "+key)
    for rel in re.findall(r"\]\(((?:references|scripts)/[^)]+)\)", text):
        if not (folder/rel).is_file():
            raise ValueError(rel)
    v = folder/"visual-cases"
    index = json.loads(read(v/"INDEX.json"))
    gallery = read(v/"index.html")
    if len(index["cases"]) != index["count"] or "源码：" in gallery:
        raise ValueError("Broken gallery")
    preview_meta = json.loads(read(v/"previews.json"))
    if len(preview_meta) != index["count"] or (v/"previews").exists():
        raise ValueError("Preview metadata not consolidated")
    covers = list(v.glob("preview-*.webp"))
    if len(covers) != sum(1 for m in preview_meta.values() if m.get("cover")):
        raise ValueError("Cover count mismatch")
    if "previews/${c.id}" in gallery or (folder/"explainer").exists() or (folder/"scripts/prepare-case.mjs").exists():
        raise ValueError("Stale nested path or oversized runtime in package")
    for row in index["cases"]:
        if row["id"] not in gallery or not (folder/row["detailPath"]).is_file():
            raise ValueError(row["id"])
        if row.get("metaPath") and not (folder/row["metaPath"]).is_file():
            raise ValueError(row["id"])
    rows=json.loads(subprocess.check_output([sys.executable,"-X","utf8","-B",
        "scripts/search_cases.py","科普","跨洋通信","海底光缆"],cwd=folder))
    if not rows or rows[0]["id"]!="3d-globe-network" or not Path(rows[0]["cover"]).is_file():
        raise ValueError("Search failed")
    if any("code" in r or "sheet" in r for r in rows):
        raise ValueError("Missing media advertised")


def validate_compliance(folder, version):
    """Skill-market structure plus developer-agreement 2.1.2 / 2.3.2 / 2.8.1 checks."""
    skill = read(folder/"SKILL.md")
    header = skill.split("---", 2)[1]
    for key in ("name", "display_name", "display_name_en", "description", "description_zh",
                "description_en", "author", "version"):
        if not re.search("^"+key+r": +\S", header, re.M):
            raise ValueError("Missing frontmatter field: "+key)
    if f'version: "{version}"' not in header:
        raise ValueError("Frontmatter version mismatch")
    notice = "## 使用条件与授权说明（使用前必读）"
    readme = folder/"README.md"
    if not readme.is_file():
        raise ValueError("Missing README.md")
    for label, content in (("SKILL.md", skill), ("README.md", read(readme))):
        if notice not in content:
            raise ValueError("Missing usage notice in "+label)
        for token in ("服务提供方", "用途", "授权方式", "费用与额度", "主要限制", "api.chutuhao.com"):
            if token not in content:
                raise ValueError(f"Missing {token} in {label}")
    secret = re.compile(r"sk-[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
    for file in folder.rglob("*"):
        if file.is_file() and file.suffix.lower() in {".md", ".py", ".mjs", ".js", ".json", ".html", ".txt"}:
            if secret.search(read(file)):
                raise ValueError("Possible secret in "+str(file.relative_to(folder)))
    for banned in (".codebuddy-plugin/plugin.json", ".mcp.json"):
        if (folder/banned).is_file():
            raise ValueError("Expert-only config in skill package: "+banned)
    runtime = read(folder/"references/runtime.md")
    for phrase in ("自动拉起直连 api.chutuhao.com 的设备登录",
                   "只有 refresh token 也失效才需要用户在浏览器完成授权"):
        if phrase in runtime:
            raise ValueError("Unconfirmed auto sign-in wording remains: "+phrase)
    service = read(folder/"scripts/service.py")
    if "rc = cmd_login(force=True)" in service:
        raise ValueError("Market build must not auto sign in from doctor --fix")


def main():
    version = json.loads(read(ROOT/"package.json"))["version"]
    out = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"dist"
    out.mkdir(parents=True,exist_ok=True)
    final = out / f"{NAME}-workbuddy-{version}.zip"
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/NAME
        stage(folder)
        archive=Path(tmp)/"market.zip"
        with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for file in sorted(folder.rglob("*")):
                if not file.is_file():
                    continue
                info=zipfile.ZipInfo(file.relative_to(folder.parent).as_posix())
                info.external_attr=0o100644 << 16
                z.writestr(info,file.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
        size=archive.stat().st_size
        if size>=LIMIT:
            raise ValueError(f"{size} bytes, exceeds WorkBuddy upload budget")
        with zipfile.ZipFile(archive) as z:
            if z.testzip():
                raise ValueError("Invalid ZIP")
            unpacked_size = sum(i.file_size for i in z.infolist())
            if unpacked_size > UNPACKED_LIMIT:
                raise ValueError(f"{unpacked_size} bytes unpacked, exceeds limit {UNPACKED_LIMIT}")
            z.extractall(Path(tmp)/"unpacked")
            names=z.namelist()
        if len(names) > FILE_LIMIT:
            raise ValueError(f"{len(names)} files, exceeds WorkBuddy file limit {FILE_LIMIT}")
        deep = [n for n in names if len(n.rstrip("/").split("/")) > 3]
        if deep:
            raise ValueError(f"{len(deep)} entries exceed two-level layout, e.g. {deep[0]}")
        unpacked = Path(tmp)/"unpacked"/NAME
        validate(unpacked)
        validate_compliance(unpacked, version)
        shutil.copyfile(archive,final)
        print(f"{final}: {size:,} bytes zip / {unpacked_size:,} bytes unpacked, {len(names)} files, {sum(n.endswith('.webp') for n in names)} covers, compliance OK")


if __name__=="__main__":
    main()
