from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

import yaml
from PIL import Image

from scripts.lib import (
    ROOT,
    ensure_dir,
    load_timeline,
    ordered_scenes,
    scene_image_name,
    scene_meta,
)
from scripts.validate_timeline import validate_timeline

TEMPLATES = ROOT / "assets/templates"
CN_NUMS = {1: "一", 2: "二", 3: "三", 4: "四"}
INK = "#1F1F1F"
MUTED = "#6B6458"
CINNABAR = "#9B3A2F"
RULE = "#D8D2C4"
PLACEHOLDER_RE = re.compile(r"\{\{([A-Z][A-Z0-9_]*)\}\}")
PORTRAIT_PREFIX_RE = re.compile(r"^形象参考[:：]?\s*")
UPLOAD_HINT = "图片需先上传公众号素材库，再将 images/… 替换为素材地址"


def _fill(template: str, values: dict[str, str]) -> str:
    result = template
    for key, value in values.items():
        result = result.replace("{{" + key + "}}", value)
    leftover = PLACEHOLDER_RE.findall(result)
    if leftover:
        raise ValueError("模板中存在未替换占位符：" + "、".join(leftover))
    return result


def _portrait_note(article: dict) -> str:
    note = article.get("portrait_note") or "见 portraits.md"
    return PORTRAIT_PREFIX_RE.sub("", note)


def _image_src(value: str) -> str:
    value = value.strip()
    return value if value.startswith("images/") else f"images/{value}"


def _check_images(data: dict, image_dir: Path) -> None:
    ordered = ordered_scenes(data)
    names = ["00_cover.png"] + [scene_image_name(s, i) for i, s in enumerate(ordered, start=1)]
    for name in names:
        path = image_dir / name
        if not path.exists():
            raise FileNotFoundError(f"缺少图片：{path}")
        with Image.open(path) as image:
            if image.size != (1080, 1440):
                raise ValueError(
                    f"图片尺寸错误：{path} 实际 {image.width}×{image.height}，要求 1080×1440"
                )


def _scene_markdown(scene: dict, index: int) -> str:
    lines = [
        f"### {scene_meta(scene, index)}",
        "",
        f"#### {scene['copy']['heading']}",
        "",
        f"![{scene['title']}](images/{scene_image_name(scene, index)})",
        "",
        scene["copy"]["body"],
        "",
    ]
    for work in scene.get("works") or []:
        quote_lines = work["quote"].splitlines() or [work["quote"]]
        lines.extend(f"> {line}" for line in quote_lines)
        lines.append(">")
        lines.append(f"> ——{work['title']}")
        lines.append("")
    if scene["copy"].get("disclaimer"):
        lines.extend([f"> ※ {scene['copy']['disclaimer']}", ""])
    return "\n".join(lines)


def build_markdown(data: dict) -> str:
    article = data.get("article") or {}
    title = article.get("title") or f"{data['poet']['name']}图记"
    intro = article.get("intro", "")
    ending = article.get("ending", "")
    footer_note = article.get("footer_note") or ""
    ordered = ordered_scenes(data)
    chapters = []
    for chapter in sorted(data["chapters"], key=lambda c: c["id"]):
        scenes = [s for s in ordered if s["chapter"] == chapter["id"]]
        if not scenes:
            continue
        chapters.append(f"## 第{CN_NUMS[chapter['id']]}章 {chapter['title']}\n\n{chapter['summary']}\n")
        for scene in scenes:
            index = ordered.index(scene) + 1
            chapters.append(_scene_markdown(scene, index))
        if chapter.get("breather"):
            chapters.append(f"\n> {chapter['breather']}\n")
    sources = "\n".join(
        f"- {source['id']} {source['title']}（{source.get('type', '来源')}）"
        for source in data["sources"]
    )
    template = (TEMPLATES / "article.md").read_text(encoding="utf-8")
    return _fill(
        template,
        {
            "TITLE": title,
            "COVER": "![封面](images/00_cover.png)",
            "INTRO": intro,
            "CHAPTERS": "\n".join(chapters).strip(),
            "SOURCES": sources,
            "PORTRAITS": _portrait_note(article),
            "ENDING": ending,
            "FOOTER": footer_note,
        },
    )


def _scene_html(scene: dict, index: int, alt: bool) -> str:
    klass = "spread alt" if alt else "spread"
    works = ""
    for work in scene.get("works") or []:
        works += (
            f"<blockquote>{html.escape(work['quote'])}"
            f"<cite>——{html.escape(work['title'])}</cite></blockquote>"
        )
    disclaimer = ""
    if scene["copy"].get("disclaimer"):
        disclaimer = f'<p class="disclaimer">※ {html.escape(scene["copy"]["disclaimer"])}</p>'
    return f"""
<section class="{klass}" id="{html.escape(str(scene['id']))}">
  <figure><img src="images/{scene_image_name(scene, index)}" alt="{html.escape(scene['title'])}"></figure>
  <div class="text">
    <div class="meta-line"><span class="no">{index:02d}</span>{html.escape(scene_meta(scene, index)[2:])}</div>
    <h3>{html.escape(scene['copy']['heading'])}</h3>
    <p>{html.escape(scene['copy']['body'])}</p>
    {works}{disclaimer}
  </div>
</section>
"""


def build_preview_html(data: dict) -> str:
    article = data.get("article") or {}
    title = article.get("title") or f"{data['poet']['name']}图记"
    ordered = ordered_scenes(data)
    name = data["poet"]["name"]
    subtitle = title.split("：", 1)[1] if "：" in title else ""
    heading = html.escape(name) + (
        f'<span class="sub">{html.escape(subtitle)}</span>' if subtitle else ""
    )
    content = [
        '<figure class="cover"><img src="images/00_cover.png" alt="封面"></figure>',
        '<header class="top">',
        f'<div><div class="kicker">诗人生平图记</div><h1>{heading}</h1>'
        f'<div class="meta">{data["poet"]["birth_year"]}—{data["poet"]["death_year"]} · '
        f'{html.escape(data["poet"]["birth_place"]["ancient"])}</div></div>',
        f'<div class="issue">共 {len(ordered) + 1} 幅 · {len(data["chapters"])} 章</div>',
        "</header>",
        f'<p class="intro">{html.escape(article.get("intro", ""))}</p>',
    ]
    for chapter in sorted(data["chapters"], key=lambda c: c["id"]):
        scenes = [s for s in ordered if s["chapter"] == chapter["id"]]
        if not scenes:
            continue
        content.append(
            f'<section class="chapter"><div class="no">第{CN_NUMS[chapter["id"]]}章</div>'
            f'<h2>{html.escape(chapter["title"])}</h2>'
            f'<p>{html.escape(chapter["summary"])}</p></section>'
        )
        if chapter.get("image"):
            opener = _image_src(chapter["image"])
        else:
            first = scenes[0]
            opener = f"images/{scene_image_name(first, ordered.index(first) + 1)}"
        content.append(
            f'<figure class="chapter-hero"><img src="{opener}" '
            f'alt="{html.escape(chapter["title"] + "章节图")}"></figure>'
        )
        for scene in scenes:
            index = ordered.index(scene) + 1
            content.append(_scene_html(scene, index, alt=index % 2 == 0))
        if chapter.get("breather"):
            content.append(
                f'<section class="breather"><p>{html.escape(chapter["breather"])}</p></section>'
            )
    closing = [f'<p>{html.escape(article.get("ending", ""))}</p>']
    if article.get("footer_note"):
        closing.append(f'<p class="footer-note">{html.escape(article["footer_note"])}</p>')
    closing.append(f'<p class="portrait">形象参考：{html.escape(_portrait_note(article))}</p>')
    content.append(f'<section class="closing">{"".join(closing)}</section>')
    sources = "".join(f"<li>{html.escape(s['id'])} {html.escape(s['title'])}</li>" for s in data["sources"])
    content.append(f'<footer class="footer"><div>参考来源</div><ul>{sources}</ul></footer>')
    template = (TEMPLATES / "preview.html").read_text(encoding="utf-8")
    return _fill(template, {"TITLE": html.escape(title), "CONTENT": "\n".join(content)})


def _wechat_scene(scene: dict, index: int) -> str:
    quote = ""
    for work in scene.get("works") or []:
        quote += (
            f'<blockquote style="margin:18px 0 0;padding:0 0 0 14px;border-left:2px solid {INK};'
            f'font-size:17px;line-height:1.85;">{html.escape(work["quote"])}'
            f'<span style="display:block;margin-top:8px;text-align:right;font-size:12.5px;color:{MUTED};">'
            f'——{html.escape(work["title"])}</span></blockquote>'
        )
    disclaimer = ""
    if scene["copy"].get("disclaimer"):
        disclaimer = (
            f'<p style="margin:10px 0 0;font-size:12.5px;color:{MUTED};">'
            f'※ {html.escape(scene["copy"]["disclaimer"])}</p>'
        )
    return f"""
<p style="margin:0 0 8px;font-size:12.5px;letter-spacing:.1em;color:{MUTED};">
  <span style="color:{CINNABAR};">{index:02d}</span>{html.escape(scene_meta(scene, index)[2:])}
</p>
<h3 style="margin:0 0 14px;font-family:'Huiwen','Songti SC',serif;font-size:22px;font-weight:400;">
  {html.escape(scene['copy']['heading'])}
</h3>
<img src="images/{scene_image_name(scene, index)}" alt="{html.escape(scene['title'])}"
     style="display:block;width:100%;height:auto;border:1px solid rgba(31,31,31,.12);">
<div style="border-top:1px solid {RULE};padding-top:14px;margin-top:16px;">
<p style="margin:0;font-size:17px;line-height:1.9;text-align:justify;">
  {html.escape(scene['copy']['body'])}
</p>
{quote}{disclaimer}
</div>
"""


def build_wechat_html(data: dict) -> str:
    article = data.get("article") or {}
    title = article.get("title") or f"{data['poet']['name']}图记"
    ordered = ordered_scenes(data)
    content = [
        '<img src="images/00_cover.png" alt="封面" style="display:block;width:100%;height:auto;margin:0 0 24px;">',
        f'<h1 style="margin:0 0 18px;font-family:\'Huiwen\',\'Songti SC\',serif;font-size:30px;'
        f'font-weight:400;letter-spacing:.06em;">{html.escape(title)}</h1>',
        f'<p style="margin:0 0 24px;font-size:15px;line-height:1.9;color:{MUTED};">'
        f'{html.escape(article.get("intro", ""))}</p>',
        f'<p style="margin:0 0 28px;padding:8px 10px;border:1px dashed {RULE};'
        f'font-size:12px;line-height:1.8;color:{MUTED};">{UPLOAD_HINT}</p>',
    ]
    for chapter in sorted(data["chapters"], key=lambda c: c["id"]):
        scenes = [s for s in ordered if s["chapter"] == chapter["id"]]
        if not scenes:
            continue
        content.append(
            f'<p style="margin:36px 0 6px;font-size:12px;letter-spacing:.2em;color:{CINNABAR};">'
            f'第{CN_NUMS[chapter["id"]]}章</p>'
            f'<h2 style="margin:0 0 10px;font-family:\'Huiwen\',\'Songti SC\',serif;'
            f'font-size:30px;font-weight:400;letter-spacing:.04em;">{html.escape(chapter["title"])}</h2>'
            f'<p style="margin:0 0 18px;font-size:14px;line-height:1.8;color:{MUTED};">'
            f'{html.escape(chapter["summary"])}</p>'
            f'<div style="border-top:1px solid {RULE};margin:16px 0 20px;"></div>'
        )
        for scene in scenes:
            content.append(_wechat_scene(scene, ordered.index(scene) + 1))
        if chapter.get("breather"):
            content.append(
                f'<p style="margin:40px 24px;padding:28px 0;border-top:1px solid {RULE};'
                f'border-bottom:1px solid {RULE};text-align:center;font-family:\'Huiwen\',\'Songti SC\',serif;'
                f'font-size:26px;line-height:1.7;">{html.escape(chapter["breather"])}</p>'
            )
    content.append(
        f'<p style="margin:36px 0 0;font-size:15px;line-height:1.9;">'
        f'{html.escape(article.get("ending", ""))}</p>'
    )
    if article.get("footer_note"):
        content.append(
            f'<p style="margin:16px 0 0;font-size:12.5px;line-height:1.9;color:{MUTED};">'
            f'{html.escape(article["footer_note"])}</p>'
        )
    content.append(
        f'<p style="margin:24px 0 0;padding-top:18px;border-top:1px solid {RULE};'
        f'font-size:12.5px;line-height:1.9;color:{MUTED};">'
        f'<span style="color:{CINNABAR};">参考来源</span>：'
        f'{"；".join(html.escape(s["title"]) for s in data["sources"])}<br>'
        f'形象参考：{html.escape(_portrait_note(article))}</p>'
    )
    template = (TEMPLATES / "wechat.html").read_text(encoding="utf-8")
    return _fill(template, {"TITLE": html.escape(title), "CONTENT": "\n".join(content)})


def _card_scene(scene: dict, index: int, chapter_title: str) -> str:
    quote = ""
    for work in scene.get("works") or []:
        quote += (
            f'<blockquote>{html.escape(work["quote"])}'
            f'<cite>——{html.escape(work["title"])}</cite></blockquote>'
        )
    disclaimer = ""
    if scene["copy"].get("disclaimer"):
        disclaimer = f'<p class="disclaimer">※ {html.escape(scene["copy"]["disclaimer"])}</p>'
    return f"""
<section class="card">
  <div class="chapter-line">第{CN_NUMS[scene["chapter"]]}章 · {html.escape(chapter_title)}</div>
  <div class="meta-line"><span class="no">{index:02d}</span>{html.escape(scene_meta(scene, index)[2:])}</div>
  <h2>{html.escape(scene["copy"]["heading"])}</h2>
  <img src="images/{scene_image_name(scene, index)}" alt="{html.escape(scene["title"])}">
  <p class="body">{html.escape(scene["copy"]["body"])}</p>
  {quote}{disclaimer}
</section>
"""


CARDS_CSS = """
  :root { --ink:#1F1F1F; --muted:#6B6458; --cinnabar:#9B3A2F; --rule:#D8D2C4; }
  * { box-sizing:border-box; }
  body { margin:0; background:#FFFFFF; color:var(--ink); font-family:"Songti SC","Source Han Serif SC",serif; }
  .card { width:620px; margin:0 auto 56px; padding:0 0 40px; page-break-after:always; break-after:page; }
  .card:last-child { page-break-after:auto; break-after:auto; }
  .chapter-line { font-size:12px; letter-spacing:.18em; color:var(--cinnabar); margin:0 0 8px; }
  .meta-line { font-size:13px; letter-spacing:.08em; color:var(--muted); }
  .meta-line .no { color:var(--cinnabar); margin-right:12px; }
  .card h1 { margin:0 0 18px; font-family:"Huiwen","Songti SC",serif; font-size:40px; font-weight:400; letter-spacing:.08em; }
  .card h2 { margin:8px 0 16px; font-family:"Huiwen","Songti SC",serif; font-size:26px; font-weight:400; letter-spacing:.06em; }
  .card img { display:block; width:82%; margin:0 auto; aspect-ratio:3/4; object-fit:cover; border:1px solid rgba(31,31,31,.14); }
  .card .body { margin:20px 0 0; font-size:17px; line-height:1.95; text-align:justify; }
  blockquote { margin:20px 0 0; padding:2px 0 2px 14px; border-left:2px solid var(--ink); font-size:17px; line-height:1.9; }
  blockquote cite { display:block; margin-top:8px; text-align:right; font-size:13px; color:var(--muted); font-style:normal; }
  .disclaimer { margin:12px 0 0; font-size:13px; color:var(--muted); }
  .intro { font-size:17px; line-height:1.95; text-align:justify; }
  .footer-note { margin-top:20px; padding-top:14px; border-top:1px solid var(--rule); font-size:13px; line-height:1.9; color:var(--muted); }
  @page { size:A4 portrait; margin:14mm; }
"""


def build_cards_html(data: dict) -> str:
    article = data.get("article") or {}
    title = article.get("title") or f"{data['poet']['name']}图记"
    ordered = ordered_scenes(data)
    chapters = {c["id"]: c for c in data["chapters"]}
    cards = [
        '<section class="card">'
        f'<img src="images/00_cover.png" alt="封面">'
        f'<h1>{html.escape(title)}</h1>'
        f'<p class="intro">{html.escape(article.get("intro", ""))}</p>'
        "</section>"
    ]
    for chapter in sorted(data["chapters"], key=lambda c: c["id"]):
        scenes = [s for s in ordered if s["chapter"] == chapter["id"]]
        for scene in scenes:
            index = ordered.index(scene) + 1
            cards.append(_card_scene(scene, index, chapter["title"]))
    ending_parts = [f'<p class="intro">{html.escape(article.get("ending", ""))}</p>']
    if article.get("footer_note"):
        ending_parts.append(f'<p class="footer-note">{html.escape(article["footer_note"])}</p>')
    sources = "；".join(html.escape(s["title"]) for s in data["sources"])
    ending_parts.append(f'<p class="footer-note">参考来源：{sources}<br>形象参考：{html.escape(_portrait_note(article))}</p>')
    cards.append('<section class="card">' + "".join(ending_parts) + "</section>")
    return (
        "<!doctype html>\n<html lang=\"zh-CN\">\n<head><meta charset=\"utf-8\">"
        f"<title>{html.escape(title)}</title><style>{CARDS_CSS}</style></head>\n"
        f"<body>{''.join(cards)}</body>\n</html>\n"
    )


def compose(data: dict, image_dir: Path, out_dir: Path) -> dict[str, Path]:
    errors = validate_timeline(data)
    if errors:
        raise ValueError("timeline 校验失败：" + "；".join(errors))
    image_dir = Path(image_dir)
    out_dir = Path(out_dir)
    actual_images = image_dir.resolve()
    expected_images = (out_dir / "images").resolve()
    if actual_images != expected_images:
        raise ValueError(
            f"--images 必须等于 --out/images：--images={actual_images}，"
            f"--out/images={expected_images}"
        )
    _check_images(data, image_dir)
    out_dir = ensure_dir(out_dir)
    paths = {
        "article": out_dir / "article.md",
        "preview": out_dir / "preview.html",
        "wechat": out_dir / "wechat.html",
        "cards": out_dir / "cards.html",
    }
    paths["article"].write_text(build_markdown(data), encoding="utf-8")
    paths["preview"].write_text(build_preview_html(data), encoding="utf-8")
    paths["wechat"].write_text(build_wechat_html(data), encoding="utf-8")
    paths["cards"].write_text(build_cards_html(data), encoding="utf-8")
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="合成图文稿与预览页")
    parser.add_argument("timeline")
    parser.add_argument("--images", required=True, help="图片目录，必须是 <out>/images")
    parser.add_argument("--out", required=True, help="输出目录")
    args = parser.parse_args(argv)

    try:
        data = load_timeline(args.timeline)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(f"ERROR: {exc}")
        return 2
    try:
        paths = compose(data, Path(args.images), Path(args.out))
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    for name, path in paths.items():
        print(f"{name}: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
