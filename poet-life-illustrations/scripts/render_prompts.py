from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from string import Template
from typing import Any

import yaml

from scripts.lib import (
    ROOT,
    ensure_dir,
    load_timeline,
    ordered_scenes,
    scene_image_name,
    stage_for_year,
)
from scripts.validate_timeline import HAND_PROP_TOKENS, validate_timeline

IDENTITY_LABELS = {
    "commoner": "平民",
    "scholar": "文人",
    "official": "官员",
    "exile": "贬谪之臣",
    "recluse": "隐士",
}

STYLE_PATH = ROOT / "references/style.yaml"
ERA_DIR = ROOT / "references/eras"
PROMPT_TEMPLATE = ROOT / "assets/templates/prompt.md"
COVER_TEMPLATE = ROOT / "assets/templates/cover-prompt.md"


def load_style_and_era(data: dict[str, Any]) -> tuple[dict, dict]:
    style = yaml.safe_load(STYLE_PATH.read_text(encoding="utf-8"))
    era_ref = data["era"]["ref"]
    era_path = ERA_DIR / f"{era_ref}.yaml"
    if not era_path.exists():
        raise FileNotFoundError(f"朝代卡不存在：{era_path}")
    era = yaml.safe_load(era_path.read_text(encoding="utf-8"))
    return style, era


def _accessories_text(stage: dict[str, Any]) -> str:
    accessories = stage.get("accessories", "")
    if isinstance(accessories, list):
        accessories = "、".join(str(v) for v in accessories)
    for token in HAND_PROP_TOKENS:
        accessories = accessories.replace(token, "")
    return "、".join(part for part in accessories.split("、") if part.strip())


def build_character_block(
    poet: dict,
    character: dict,
    stage: dict,
    age: int,
    style: dict | None = None,
) -> str:
    gender = "男性" if poet["gender"] == "male" else "女性"
    if int(age) <= 2:
        return "\n".join(
            [
                f"人物：{poet['name']}，{poet['dynasty']}{gender}，{age}岁婴幼儿。",
                "形象：襁褓或幼童，由大人抱持或包裹，不刻画五官细节，不套用成人骨相与须发。",
                f"服饰：素色襁褓与小衣，按{poet['dynasty']}民间做法。",
                "脸部保持柔和写意，不做特写，不做肖像级皮肤细节。",
            ]
        )
    face = character["face"]
    lines = [
        f"人物：{poet['name']}，{poet['dynasty']}{gender}，{age}岁。",
        f"骨相与五官：{face['shape']}；{face['eyes']}；{face['nose']}；{face['mouth']}；{face['hairline']}；{face['marks']}。",
        f"须发：{stage['beard']}；{stage['hair']}。",
        f"年龄变化：{stage['face']}。",
        f"本图所穿（常服，优先于身份服饰）：{stage['robe']}。",
    ]
    accessories = _accessories_text(stage)
    if accessories:
        lines.append(f"足部/配件：{accessories}。")
    constants = "、".join(character.get("constants") or [])
    if constants:
        lines.append(f"必须保留：{constants}。")
    temperament = (character.get("temperament") or "").strip()
    if temperament:
        lines.append(f"气韵：{temperament}。")
        aura = ((style or {}).get("aura") or "").strip()
        if aura:
            lines.append(aura)
    palette = (character.get("palette") or "").strip()
    if palette:
        lines.append(f"色调：{palette}。")
        tone = ((style or {}).get("tone_override") or "").strip()
        if tone:
            lines.append(tone)
    lines.append("脸部保持柔和写意，不做特写，不做肖像级皮肤细节。")
    lines.append(
        "五官不做美化：面容清癯平凡，不俊美、不精致、下颌线不锋利，"
        "不得画成偶像脸、美颜脸或古装剧男主脸。"
    )
    lines.append(
        "不美化不等于画成木讷、愁苦、萎顿之态：神情须有生气，眼神不可空虚呆滞；"
        "气韵由姿态、衣袂与留白写出，与脸的妍丑无关。"
    )
    return "\n".join(lines)


def build_era_block(era: dict, gender: str, identity: str) -> str:
    outfits = era.get(gender, {})
    outfit = outfits.get(identity) or outfits.get("scholar") or next(iter(outfits.values()), "")
    return "\n".join(
        [
            f"朝代：{era['label']}；身份：{IDENTITY_LABELS.get(identity, identity)}。",
            f"身份服饰（仅朝会、公务场合）：{outfit}。",
            f"建筑：{era['architecture']}。",
            f"室内（若画面在室内）：{era['interior']}。",
            f"器物（仅作背景，不手持）：{era['objects']}。",
        ]
    )


SCALE_RULES = {
    "far": (
        "尺度：远景人物只作全身小影，头顶到脚下（含衣摆）约占画面高度的四分之一，"
        "不超过三分之一；山水、江面与留白占四分之三以上；不得画半身、胸像或面部特写。"
    ),
    "mid": (
        "尺度：中景人物约占画面高度的三分之一到二分之一，画到膝上或全身；"
        "不画头肩特写，面部远小于画面高度的十分之一。"
    ),
    "close": (
        "尺度：半身或近景，只用于室内、对坐或器物特写一类场景；"
        "人物画到腰上或胸上，仍需留出环境，不做脸部大特写。"
    ),
}


def scene_scale_rule(composition: str, scale: str | None = None) -> str:
    """按景别给人物尺度，避免远景被画成半身特写。

    显式写了 scene.scale（far / mid / close）时以它为准；否则从构图文案里猜。
    """
    if scale in SCALE_RULES:
        return SCALE_RULES[scale]
    if "远景" in composition:
        return SCALE_RULES["far"]
    if "中景" in composition:
        return SCALE_RULES["mid"]
    return ""


def build_scene_block(scene: dict[str, Any], props: list[str] | None = None) -> str:
    if props is None:
        props = scene.get("props") or []
    if props:
        props_text = "道具：" + "、".join(props) + "；按此持物或穿戴，不额外增加。"
    elif int(scene.get("age") or 0) <= 2:
        props_text = "道具：画面不出现手持道具；幼儿由大人抱持或包裹。"
    else:
        props_text = "道具：空手，双手自然垂放，不持任何器物。"
    events = "；".join(scene.get("events") or [])
    companion_list = scene.get("companions") or []
    if companion_list:
        companions = (
            "、".join(companion_list)
            + "；配角面貌、年龄、衣色彼此不同，不得与主角同脸"
        )
    else:
        companions = "无；画面中只出现主角一人，不得自行增加人物"
    works = "；".join(w["title"] for w in scene.get("works") or []) or "无"
    place = scene["place"]
    if isinstance(place, list):
        place = place[0]
    lines = [
        f"场景：{events}。",
        f"地点：{place['ancient']}。",
        f"同行：{companions}。",
        props_text,
        f"关联作品：{works}；画面内不出现任何文字。",
        f"构图：{scene['composition']}。",
    ]
    scale = scene_scale_rule(
        str(scene.get("composition") or ""), scene.get("scale")
    )
    if scale:
        lines.append(scale)
    lines.append(f"氛围：{scene['mood']}。")
    return "\n".join(lines)


def build_negative(style: dict, era: dict, props: list[str]) -> str:
    items = [part.strip() for part in style["negative_common"].split(",") if part.strip()]
    items.extend(era.get("taboo") or [])
    items.extend(["no text", "no calligraphy", "no seal", "no signature", "no watermark"])
    if not props:
        items.extend(["staff", "walking stick", "cane"])
    return ", ".join(dict.fromkeys(items))


# --- 精简提示词：逐张塞进对话时用这一版 -------------------------------------
# 完整版约 2400 字符/张，18 张光提示词就要烧掉一大半预算。风格与朝代表述交给
# 参考图承担，只保留会改画面的硬约束，实测约 800 字符能出同等效果。

COMPACT_STYLE = (
    "中国水墨线描淡彩、平面白描，与参考图同画法同一人：宣纸底，墨线勾形，颜色平涂；"
    "面部与衣纹不上明暗、不画阴影与高光、不画体积与投影；纸纹可见。"
)

COMPACT_NEGATIVE = (
    "负面：text, calligraphy, seal, watermark, photo-realistic, 3D render, cinematic lighting, "
    "volumetric light, oil painting, realistic skin texture, dramatic shadow, westernized facial "
    "features, idol face, 明清乌纱帽、补服、左衽、白布包头、现代物品"
)

COMPACT_SCALE = {
    "far": (
        "【尺度，不满足即废图】人物只是全图一个小点：头顶到脚底约占画面高度四分之一，宁小勿大；"
        "山水、江面与留白占四分之三以上；人不得宽于画面十分之一；禁止半身、胸像、面部特写。"
    ),
    "mid": (
        "【尺度，不满足即废图】人物头顶到脚底约占画面高度三分之一至二分之一，画到膝上或全身；"
        "用画面里的实物当标尺（廊柱、屋檐、门框、船舷），人不得超过标尺一半；禁止头肩与面部特写。"
    ),
    "close": "【尺度】半身近景，只用于室内或对坐；仍需留环境，不做脸部大特写。",
}

# 逐张返工过的坑，按关键词自动挂上，避免每次都靠人肉补负面清单
FIXUP_RULES = [
    (
        ("屋", "院", "室", "廊", "舍", "宅", "堂", "馆", "阁"),
        "室内外一律低坐：席、矮榻、矮案；禁止椅子、高桌、圆凳；头饰限唐制软脚幞头（巾脚下垂），"
        "不得画成明式网巾、乌纱帽或白布包头。",
    ),
    (
        ("船", "舟", "帆", "渡"),
        "必须有船：整船完整浮于水面、船篷低矮可辨，人物在船舱内，不得站在水里，不得悬空或只画半条。",
    ),
    (
        ("风", "雨", "吹", "飞"),
        "全图风向与雨向一致：茅草、竹枝、衣摆、巾脚朝同一方向动，不许各飘各的。",
    ),
    (
        ("纸", "卷", "赋", "榜", "诗", "书"),
        "画面内纸面一律空白，不得出现任何字迹、符纹或印刷线条。",
    ),
    (
        ("驴", "马", "骑"),
        "牲口须一眼可辨是驴或马，与人物比例相当，不得画成牛、骆驼。",
    ),
]


def _short(text: str, limit: int) -> str:
    """截到限长：优先停在括注之前，否则停在最后一个逗号，不留半句。"""
    text = (text or "").strip().rstrip("。")
    if len(text) <= limit:
        return text
    head = text.split("（")[0].split("(")[0].rstrip("、，；： ")
    if head and len(head) <= limit:
        return head
    cut = text[:limit]
    if "，" in cut:
        cut = cut[: cut.rfind("，")]
    return cut.rstrip("、（(；;：: ")


def fixups_for(*texts: str) -> str:
    blob = "".join(t or "" for t in texts)
    return "\n".join(rule for keys, rule in FIXUP_RULES if any(k in blob for k in keys))


def scene_scale_compact(scene: dict) -> str:
    key = scene.get("scale")
    if key not in COMPACT_SCALE:
        composition = str(scene.get("composition") or "")
        key = "far" if "远景" in composition else "mid" if "中景" in composition else "close"
    return COMPACT_SCALE[key]


def build_character_compact(
    poet: dict, character: dict, stage: dict, age: int
) -> str:
    gender = "男性" if poet["gender"] == "male" else "女性"
    if int(age) <= 2:
        return (
            f"人物：{poet['name']}，{poet['dynasty']}{gender}，{age}岁婴幼儿；"
            "素布襁褓包裹只露小脸，不刻画五官，不套用成人骨相与须发。"
        )
    face = character["face"]
    return "\n".join(
        [
            f"人物：{poet['name']}，{poet['dynasty']}{gender}，{age}岁。脸必须与参考图同一人："
            f"{_short(face['shape'], 32)}、{_short(face['eyes'], 30)}、{_short(face['nose'], 18)}；"
            "不得换脸、不得美化、不得画老、不得画成古装剧男主。",
            f"须发：{_short(stage['beard'], 28)}；{_short(stage['hair'], 28)}。",
            f"衣：{_short(stage['robe'], 40)}；{_short(_accessories_text(stage), 14)}。",
            f"气韵：{_short(character.get('temperament') or '', 56)}；神情有生气，不呆滞不作苦相。",
            f"色调：{_short(character.get('palette') or '', 44)}；不用鲜亮色、金色逆光与体积光。",
        ]
    )


def build_scene_compact(scene: dict) -> str:
    props = scene.get("props") or []
    if props:
        props_text = "道具：" + "、".join(props)
    elif int(scene.get("age") or 0) <= 2:
        props_text = "不出现手持道具"
    else:
        props_text = "空手"
    events = "；".join(scene.get("events") or [])
    companion_list = scene.get("companions") or []
    companions = (
        "、".join(companion_list) + "；配角与主角不同脸"
        if companion_list
        else "只出现主角一人"
    )
    place = scene["place"]
    if isinstance(place, list):
        place = place[0]
    return "\n".join(
        [
            f"场景：{events}。地点：{place['ancient']}。",
            f"同行：{companions}；{props_text}。",
            f"构图：{scene['composition']}。",
            f"氛围：{scene['mood']}。",
        ]
    )


def render_scene_prompt_compact(data: dict, scene: dict) -> str:
    stage = stage_for_year(data["character"], scene["year"])
    face_canon = data["character"]["face_canon"]
    refs = [face_canon["front"], stage["reference"]]
    props = "、".join(scene.get("props") or [])
    body = "\n".join(
        [
            COMPACT_STYLE,
            scene_scale_compact(scene),
            build_character_compact(data["poet"], data["character"], stage, scene["age"]),
            build_scene_compact(scene),
            fixups_for(
                str(scene.get("title") or ""),
                " ".join(scene.get("events") or []),
                str(scene.get("composition") or ""),
                props,
            ),
            "竖幅 2:3，底部 14% 只放可裁切的地面或水面，主体下缘不得进入。",
            COMPACT_NEGATIVE,
            f"参考图：{', '.join(refs)}",
        ]
    )
    return body.strip() + "\n"


def render_scene_prompt(
    data: dict, scene: dict, index: int, style: dict, era: dict
) -> str:
    stage = stage_for_year(data["character"], scene["year"])
    face_canon = data["character"]["face_canon"]
    refs = [face_canon["front"], face_canon["three_quarter"], stage["reference"]]
    props = scene.get("props") or []
    template = Template(PROMPT_TEMPLATE.read_text(encoding="utf-8"))
    body = template.substitute(
        style_block=style["narrative"].strip(),
        era_block=build_era_block(era, data["poet"]["gender"], scene["identity"]),
        character_block=build_character_block(
            data["poet"], data["character"], stage, scene["age"], style
        ),
        scene_block=build_scene_block(scene),
        safety_block=style["safety"].strip(),
        negative=build_negative(style, era, props),
    )
    header = f"# {index:02d} {scene['id']} {scene['title']}\n\nReferences: {', '.join(refs)}\n\n"
    return header + body.strip() + "\n"


def render_cover_prompt(data: dict, style: dict, era: dict) -> str:
    cover = data["cover"]
    scene = next(s for s in data["scenes"] if s["id"] == cover["scene_id"])
    stage = stage_for_year(data["character"], scene["year"])
    props = cover.get("props", scene.get("props") or [])
    face_canon = data["character"]["face_canon"]
    cover_ref = stage.get("cover_reference", "")
    refs = [face_canon["front"], face_canon["three_quarter"]]
    if cover_ref:
        refs.append(cover_ref)
    template = Template(COVER_TEMPLATE.read_text(encoding="utf-8"))
    body = template.substitute(
        style_block=style["narrative"].strip(),
        cover_variant=style["cover_variant"].strip(),
        era_block=build_era_block(era, data["poet"]["gender"], scene["identity"]),
        character_block=build_character_block(
            data["poet"], data["character"], stage, scene["age"], style
        ),
        scene_block=build_scene_block(scene, props),
        safety_block=style["safety"].strip(),
        title_area=cover["title_area"],
        negative=build_negative(style, era, props),
    )
    header = f"# cover {cover['title_name']}\n\nReferences: {', '.join(refs)}\n\n"
    return header + body.strip() + "\n"


def build_manifest(data: dict) -> dict[str, Any]:
    scenes = []
    for index, scene in enumerate(ordered_scenes(data), start=1):
        stage = stage_for_year(data["character"], scene["year"])
        refs = [
            data["character"]["face_canon"]["front"],
            data["character"]["face_canon"]["three_quarter"],
            stage["reference"],
        ]
        scenes.append(
            {
                "index": index,
                "id": scene["id"],
                "prompt": f"prompts/narrative/{index:02d}_{scene['id']}.md",
                "output": f"images/{scene_image_name(scene, index)}",
                "references": refs,
            }
        )
    cover = data["cover"]
    cover_scene = next(s for s in data["scenes"] if s["id"] == cover["scene_id"])
    cover_stage = stage_for_year(data["character"], cover_scene["year"])
    cover_refs = [
        data["character"]["face_canon"]["front"],
        data["character"]["face_canon"]["three_quarter"],
    ]
    if cover_stage.get("cover_reference"):
        cover_refs.append(cover_stage["cover_reference"])
    return {
        "scenes": scenes,
        "cover": {
            "prompt": "prompts/cover.md",
            "output": "images/candidates/cover.png",
            "references": cover_refs,
            "title_area": cover["title_area"],
            "props": cover.get("props", cover_scene.get("props") or []),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="渲染每幅 prompt")
    parser.add_argument("timeline")
    parser.add_argument("--out", required=True, help="输出目录")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)

    data = load_timeline(args.timeline)
    errors = validate_timeline(data, strict=args.strict)
    if errors:
        print(f"timeline 校验失败：{len(errors)} 个问题")
        for error in errors:
            print(f"- {error}")
        return 1

    style, era = load_style_and_era(data)
    out = ensure_dir(args.out)
    narrative_dir = ensure_dir(out / "prompts/narrative")

    compact_dir = ensure_dir(out / "prompts/compact")
    full_chars = compact_chars = 0
    index_lines = ["# 精简提示词索引（出图时直接读这一份，不要读 prompts/narrative 全文）", "",
                   "| # | 场次 | 标题 | 景别 | 字符 | 文件 |", "|---|---|---|---|---|---|"]
    for index, scene in enumerate(ordered_scenes(data), start=1):
        full = render_scene_prompt(data, scene, index, style, era)
        (narrative_dir / f"{index:02d}_{scene['id']}.md").write_text(full, encoding="utf-8")
        compact = render_scene_prompt_compact(data, scene)
        (compact_dir / f"{index:02d}_{scene['id']}.txt").write_text(compact, encoding="utf-8")
        full_chars += len(full)
        compact_chars += len(compact)
        scale = scene.get("scale") or "-"
        index_lines.append(
            f"| {index:02d} | {scene['id']} | {scene['title']} | {scale} | {len(compact)} | "
            f"compact/{index:02d}_{scene['id']}.txt |"
        )
    (compact_dir / "_index.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    (out / "prompts/cover.md").write_text(render_cover_prompt(data, style, era), encoding="utf-8")
    manifest = build_manifest(data)
    (out / "prompts/manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    count = len(manifest["scenes"])
    print(f"已生成 {count} 个叙事 prompt + 1 个封面 prompt：{out / 'prompts'}")
    if count:
        print(
            f"完整版平均 {full_chars // count} 字符/张；精简版平均 {compact_chars // count} 字符/张"
            f"（省 {100 - compact_chars * 100 // max(full_chars, 1)}%），索引：{compact_dir / '_index.md'}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
