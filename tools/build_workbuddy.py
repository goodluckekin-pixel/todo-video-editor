"""Build a standalone WorkBuddy release without editing the installed skill."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from catalog_cache import backend_index  # noqa: E402

NAME = "todo-video-editor"
SOURCE = ROOT / "skills" / NAME
LIMIT = 3_000_000
UNPACKED_LIMIT = 3_000_000
FILE_LIMIT = 500
META = """display_name: "土豆视频编辑"
display_name_en: "Tudou Video Editor"
author: "土豆"
description_zh: "用自然语言创作和剪辑视频，按内容信息形状经授权拉取后端 219 套库内设计语法目录缓存并选定风格，再取得美术指导包使用 Explainer Video、Huashu Motion、Lemo Opuscar 或 mg-styles-15 的原生创作流程，落地分镜、配音与 OpenFilm 预览。"
description_en: "Create and edit videos with OpenFilm. Fetch the authenticated catalog of 219 backend design grammars, obtain an art-direction package, adapt it to your content, plan shots and preview the result."
examples_zh:
  - "给普通观众做一支竖屏科普动画，讲一条消息怎样跨越大洋。"
  - "打开最近的视频项目，检查镜头衔接和字幕。"
examples_en:
  - "Plan a vertical animation about how a message crosses an ocean."
  - "Review the cuts and captions in my latest project."
"""

USAGE_NOTICE = """## 使用条件与授权说明（使用前必读）

- **服务提供方**：本地视频制作依赖 OpenFilm（MIT）；在线图片、视频、配音、音乐、音效、语音转写等媒体生成，以及设计语法目录与美术指导包查询，均由 Todo Studio（`https://api.chutuhao.com`，提供方：土豆 / chutuhao.com）提供，并非 OpenFilm 官方服务。
- **用途**：仅用于按用户指令生成当前视频项目所需的媒体素材与音色列表，以及按已选库内设计语法卡读取创作指南、模板、对应运行时与许可。仅经授权时上传指定镜头 HTML 做基础校验；不读取无关个人文件，不截取对话内容。
- **授权方式**：首次使用在线媒体服务时，由用户本人在浏览器完成设备授权确认；凭据仅保存在本机 `~/.openfilm/providers.json`，不随本技能包分发，也不上传。用户可删除本机对应凭据或联系服务提供方撤销授权。已授权范围内的凭据到期续期在本机完成，不代替用户发起新的授权。美术指导接口（`/api/v1/art-direction/*`）**全部需要授权**，客户端在请求头携带 `Authorization: Bearer <token>`，凭据优先取环境变量 `ART_DIRECTION_TOKEN`，否则读取本机 OpenFilm `providers.json` 的 `keys.platform`；首次调用前会向用户说明上述提供方、用途、费用与限制并征得确认，401/403 时提示用户本人重新运行 `service.py login` 或设置 token，不代为发起新的授权。用户不愿使用时只按 OpenFilm 原生规范自主实现，不声称已复用库内组件。
- **费用与额度**：分镜设计、本地预览与渲染不联网、不消耗额度；美术指导目录、选型、指导包与校验为只读查询，不消耗媒体生成额度；在线媒体生成可能消耗账号额度或产生费用，由用户账号承担。涉及付费或额度的操作前会予以说明，并须在用户确认范围内执行。本技能包不含任何账号、密钥或预付额度。
- **主要限制**：需本机安装 OpenFilm CLI、Node.js 22.18+、Python 3.10+ 与 ffmpeg；首次环境修复会下载 Node、FFmpeg 与绘图浏览器（约 100 MB）。本市场版**不含案例库与设计语法索引文件**，目录 JSON 需经授权调用 `GET /api/v1/art-direction/index` 拉取并缓存到本机 `~/.openfilm/art-direction-index.json`（可由 `ART_DIRECTION_INDEX` 覆盖）；选定 `cardId` 后再经授权获取完整美术指导包。完整示例库存放在 Todo Studio 后端，更新示例库无需重新发布本 Skill；不含截图参考、第三方字体与大位图素材。美术指导服务地址可通过环境变量 `ART_DIRECTION_API` 指向自建后端，返回风格严格限定在后端 219 张库内卡。
"""

README = """# 土豆视频编辑（todo-video-editor）

用自然语言策划、制作、剪辑和预览动画短片：基于 OpenFilm 原生规范，经授权拉取后端 219 张库内设计语法目录缓存、取得美术指导包使用 Explainer Video、Huashu Motion、Lemo Opuscar 或 mg-styles-15 的原生创作流程，提供本地预览与渲染，以及可选的在线媒体生成能力。

## 使用条件与授权说明（使用前必读）

- **服务提供方**：本地视频制作依赖 OpenFilm（MIT）；在线图片、视频、配音、音乐、音效、语音转写等媒体生成，以及设计语法目录与美术指导包查询，均由 Todo Studio（`https://api.chutuhao.com`，提供方：土豆 / chutuhao.com）提供，并非 OpenFilm 官方服务。
- **用途**：仅用于按用户指令生成当前视频项目所需的媒体素材与音色列表，以及按已选库内设计语法卡读取创作指南、模板、对应运行时与许可。仅经授权时上传指定镜头 HTML 做基础校验；不读取无关个人文件，不截取对话内容。
- **授权方式**：首次使用在线媒体服务时，由用户本人在浏览器完成设备授权确认；凭据仅保存在本机 `~/.openfilm/providers.json`，不随本技能包分发，也不上传。用户可删除本机对应凭据或联系服务提供方撤销授权。已授权范围内的凭据到期续期在本机完成，不代替用户发起新的授权。美术指导接口（`/api/v1/art-direction/*`）**全部需要授权**，客户端在请求头携带 `Authorization: Bearer <token>`，凭据优先取环境变量 `ART_DIRECTION_TOKEN`，否则读取本机 OpenFilm `providers.json` 的 `keys.platform`；首次调用前会向用户说明上述提供方、用途、费用与限制并征得确认，401/403 时提示用户本人重新运行 `service.py login` 或设置 token，不代为发起新的授权。用户不愿使用时只按 OpenFilm 原生规范自主实现，不声称已复用库内组件。
- **费用与额度**：分镜设计、本地预览与渲染不联网、不消耗额度；美术指导目录、选型、指导包与校验为只读查询，不消耗媒体生成额度；在线媒体生成可能消耗账号额度或产生费用，由用户账号承担。涉及付费或额度的操作前会予以说明，并须在用户确认范围内执行。本技能包不含任何账号、密钥或预付额度。
- **主要限制**：需本机安装 OpenFilm CLI、Node.js 22.18+、Python 3.10+ 与 ffmpeg；首次环境修复会下载 Node、FFmpeg 与绘图浏览器（约 100 MB）。本市场版**不含案例库与设计语法索引文件**，目录 JSON 需经授权调用 `GET /api/v1/art-direction/index` 拉取并缓存到本机 `~/.openfilm/art-direction-index.json`（可由 `ART_DIRECTION_INDEX` 覆盖）；选定 `cardId` 后再经授权获取完整美术指导包。完整示例库存放在 Todo Studio 后端，更新示例库无需重新发布本 Skill；不含截图参考、第三方字体与大位图素材。美术指导服务地址可通过环境变量 `ART_DIRECTION_API` 指向自建后端，返回风格严格限定在后端 219 张库内卡。

## 使用方式

安装后在对话中说明视频主题、受众与时长即可开始；也可以先问「帮助」查看示例，或让技能打开已有项目。详细工作流见 `SKILL.md`，运行环境见 `references/runtime.md`。

## 版本与更新

本包由 WorkBuddy 技能市场管理更新，不通过本地安装器自行覆盖。

## 许可

本技能脚本与文档采用 MIT License（见 `LICENSE`）；OpenFilm、explainer-video、huashu-motion、lemo-opuscar、mg-styles-15 及第三方素材的许可与署名见 `NOTICE.md`。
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
    # Market build ships only scripts, docs and licenses. The full example
    # library lives on todo-product-studio; the catalog is fetched at runtime
    # via the authenticated /index endpoint and cached on the user's machine.
    for pattern in ("SKILL.md", "NOTICE.md", "openfilm.json", "scripts/*.py",
                    "scripts/*.mjs", "references/*.md", "animation-library/*.mjs"):
        for src in SOURCE.glob(pattern):
            target = dest / src.relative_to(SOURCE)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
    shutil.copyfile(ROOT / "LICENSE", dest / "LICENSE")
    prepare = dest / "scripts/prepare-case.mjs"
    if prepare.exists():
        prepare.unlink()


def adapt_scripts(dest):
    # Market build: runtime repair never initiates account authorization.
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
    write(p, replace(text, old, new))


def adapt_docs(dest):
    p = dest / "SKILL.md"
    text = replace(read(p), "name: "+NAME+"\n", "name: "+NAME+"\n"+META)
    # The four sources are retrieved by prepare from the authenticated backend.
    # They are source identifiers, not local skill dependencies in this package.
    for old, new in (("Explainer Video", "explainer-video"),
                     ("Huashu Motion", "huashu-motion"),
                     ("Lemo Opuscar", "lemo-opuscar")):
        text = text.replace(old, new)
    text = text.replace("原版 Skill", "所选来源的创作指南")
    text = text.replace("# Todo Video Editor", "# 土豆视频编辑").replace("图度配音","配音")
    text = text.replace("图度 Studio Gateway","Todo Studio Gateway").replace("图度设备授权","设备授权")
    text = text.replace("复用Todo Studio Gateway", "复用 Todo Studio Gateway")
    text = section(text, "- 每个新会话首次实际使用", "- 用户刚安装或更新", "- 此版本由 WorkBuddy 技能市场管理更新。需要更新时请使用市场入口，勿用完整版安装器覆盖。")
    text = replace(text, "# 土豆视频编辑\n\n## 1. 核心职责与边界",
        "# 土豆视频编辑\n\n"+USAGE_NOTICE+"\n## 1. 核心职责与边界")
    text = replace(text,
        "- 登录直接使用设备授权；不要求配置地址、key、provider 或写死模型。",
        "- 登录由用户本人通过设备授权在浏览器确认；不要求配置地址、key、provider 或写死模型，不自动代为授权。")
    text = text.replace("## 1. 核心职责与边界", "本包无需安装其他本地技能。选定来源后，prepare 经授权从 Todo Studio 获取对应创作指南、模板和运行时。\n\n## 1. 核心职责与边界", 1)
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
    notice = ("# 授权与引用说明（市场版）\n\n"
              "> 本包只分发客户端脚本、文档与许可，不含任何案例库目录、设计语法索引、截图、字体或关键实现源码；"
              "完整示例库存放在 Todo Studio 后端 `backend/art-direction-library/`。全量目录 JSON 与美术指导包通过 "
              "`scripts/art_direction.py` 经授权访问 `/api/v1/art-direction/*` 按需获取，目录缓存写入本机 "
              "`~/.openfilm/art-direction-index.json`，凭据不随包分发。\n\n"
              + notice.split("\n", 1)[1])
    write(p, notice)
    p = dest / "references/media.md"
    write(p, read(p).replace("# 图度 Gateway", "# Gateway"))
    p = dest / "openfilm.json"
    write(p, read(p).replace("Todo 视频编辑","土豆视频编辑").replace("Todo Video Editor","Tudou Video Editor").replace("图度 Gateway","媒体 Gateway"))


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
    for banned in ("visual-cases", "style-grammars", "mg-styles", "runtime", "explainer", "scripts/prepare-case.mjs"):
        if (folder/banned).exists():
            raise ValueError("Example library or local runtime must not be bundled: "+banned)
    client = read(folder/"scripts/art_direction.py")
    for token in ("Authorization", "Bearer", "ART_DIRECTION_TOKEN", "/index", "package", "validate"):
        if token not in client:
            raise ValueError("Art-direction client missing: "+token)
    search = read(folder/"scripts/search_cases.py")
    for token in ("ART_DIRECTION_INDEX", "art_direction.py index"):
        if token not in search:
            raise ValueError("Catalog cache retrieval missing: "+token)
    if "visual-cases/INDEX.json" in search or "style-grammars/INDEX.json" in search:
        raise ValueError("Bundled-index reference remains in search_cases.py")
    if not (folder/"references/art-direction-service.md").is_file():
        raise ValueError("Art-direction service guide missing")
    cli = subprocess.run([sys.executable,"-X","utf8","-B",
        "scripts/art_direction.py","--help"],cwd=folder,capture_output=True,text=True)
    if cli.returncode != 0 or "index" not in cli.stdout or "package" not in cli.stdout or "validate" not in cli.stdout:
        raise ValueError("Art-direction client CLI failed")

    # Validate offline catalog retrieval against an index-equivalent cache built
    # from the backend library, without writing any library file into the package.
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp) / "art-direction-index.json"
        cache.write_text(json.dumps(backend_index(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        env = dict(os.environ, ART_DIRECTION_INDEX=str(cache))
        def run_search(*args):
            out = subprocess.check_output([sys.executable,"-X","utf8","-B",
                "scripts/search_cases.py",*args],cwd=folder,env=env)
            return json.loads(out)
        rows = run_search("科普","跨洋通信","海底光缆","--limit","5")
        if not rows or rows[0]["id"] != "3d-globe-network":
            raise ValueError("Catalog cache search failed")
        if any("cover" in r or "sheet" in r or "code" in r or "stylePath" in r
               or "_score" in r or "grammar" in r or "description" in r for r in rows):
            raise ValueError("Unexpected local path or internal field in search result")
        huashu = run_search("动态文字","清单")
        if (not huashu or huashu[0]["id"] != "huashu-kinetic-type"
                or "grammar" in huashu[0] or "description" in huashu[0]
                or "sourcePath" not in huashu[0] or "artDirection" not in huashu[0]):
            raise ValueError("Native-source hint search failed")
        scenes = run_search("--scene","口播","--limit","5")
        if not any(r["id"] == "huashu-talking-head" for r in scenes):
            raise ValueError("Scene filter failed")
        styles = run_search("瑞士","网格","排版","--facet","style")
        if not styles or styles[0]["id"] != "lemo-swiss-motion":
            raise ValueError("Style grammar search failed")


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
        for token in ("服务提供方", "用途", "授权方式", "费用与额度", "主要限制",
                      "api.chutuhao.com", "ART_DIRECTION_API", "ART_DIRECTION_TOKEN",
                      "Authorization: Bearer", "ART_DIRECTION_INDEX", "美术指导"):
            if token not in content:
                raise ValueError(f"Missing {token} in {label}")
    secret = re.compile(r"sk-[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
    for file in folder.rglob("*"):
        if file.is_file() and file.suffix.lower() in {".md", ".py", ".mjs", ".js", ".json", ".html", ".txt"}:
            body = read(file)
            if secret.search(body):
                raise ValueError("Possible secret in "+str(file.relative_to(folder)))
            if re.search(r"[A-Za-z]:[\\/]Users[\\/]", body):
                raise ValueError("Absolute local user path in "+str(file.relative_to(folder)))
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
    check_asset_references(folder)


def check_asset_references(folder):
    """Paths written like package files must actually exist in the uploaded package."""
    pattern = re.compile(r"(?<![A-Za-z0-9_./-])((?:[A-Za-z0-9_-]+/)+[A-Za-z0-9_.-]+\.md)")
    for file in sorted(folder.rglob("*.md")):
        body = read(file)
        body = re.sub(r"```.*?```", "", body, flags=re.S)
        body = re.sub(r"`[^`]*`", "", body)
        for target in pattern.findall(body):
            if (file.parent / target).is_file() or (folder / target).is_file():
                continue
            raise ValueError(f"Missing referenced asset {target} in {file.relative_to(folder)}")


def main():
    version = json.loads(read(ROOT/"package.json"))["version"]
    out = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"dist"
    out.mkdir(parents=True,exist_ok=True)
    final = out / f"{NAME}-workbuddy-{version}.zip"
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/NAME
        stage(folder)
        adapt_scripts(folder)
        adapt_docs(folder)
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
        print(f"{final}: {size:,} bytes zip / {unpacked_size:,} bytes unpacked, {len(names)} files, compliance OK")


if __name__=="__main__":
    main()
