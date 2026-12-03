from __future__ import annotations

import copy

BODY = (
    "元丰五年秋，苏轼与友人泛舟赤壁之下。江面开阔，风起浪涌，"
    "他想起三国旧事，也想起自己被贬黄州的处境，写下《念奴娇·赤壁怀古》。"
    "此时他已经在此地住了两年多，日子清苦，却仍能与山水相对。"
)
INTRO = (
    "从眉山到汴京，从黄州到儋州，苏轼的一生像一条被风吹远的江船。"
    "他考过科举，进过御史台狱，也在东坡种过地；他写诗，也做饭，"
    "做官，也学着在贬所安家。这篇图记按时间顺序，选取他生命里的几个坐标，"
    "用画面和短句把他重新走一遍。"
)
ENDING = (
    "北归途中，他在常州停下。回望一生，黄州的雨、赤壁的月、儋州的海，"
    "都像旧友一样在身后站着。他留下的不只是诗词，还有一种在逆境里"
    "仍然把日子过下去的办法。如今再读他的诗文，仍能听见那场穿过竹林的风雨声。"
)
FOOTER_NOTE = "未标注场景为史实事件；画面构图与人物姿态为艺术演绎。"
SECOND_WORK = {
    "title": "《定风波·莫听穿林打叶声》",
    "quote": "竹杖芒鞋轻胜马，谁怕？一蓑烟雨任平生。",
    "source": "S4",
}


def make_timeline() -> dict:
    return {
        "version": 1,
        "poet": {
            "name": "苏轼",
            "slug": "su-shi",
            "dynasty": "北宋",
            "gender": "male",
            "birth_year": 1037,
            "death_year": 1101,
            "birth_place": {"ancient": "眉州眉山", "modern": "四川眉山"},
        },
        "sources": [
            {"id": "S1", "title": "《宋史·苏轼传》", "type": "正史"},
            {"id": "S2", "title": "《苏轼年谱》", "type": "年谱"},
            {"id": "S3", "title": "《念奴娇·赤壁怀古》", "type": "作品"},
            {"id": "S4", "title": "《定风波·莫听穿林打叶声》", "type": "作品"},
        ],
        "era": {"ref": "northern-song"},
        "cover": {
            "scene_id": "s12",
            "title_name": "苏轼",
            "title_line": "大江东去，浪淘尽，千古风流人物",
            "title_source": "《念奴娇·赤壁怀古》",
            "title_area": "top-right",
            "props": ["竹杖"],
            "seal": False,
        },
        "article": {
            "title": "苏轼：一蓑烟雨任平生",
            "intro": INTRO,
            "ending": ENDING,
            "footer_note": FOOTER_NOTE,
            "portrait_note": "形象参考《扶杖醉坐图》等后世画像；形象为艺术塑造。",
        },
        "chapters": [
            {"id": 1, "title": "出身与少年", "summary": "眉山少年，读书与家风"},
            {"id": 2, "title": "入世与仕途", "summary": "科举入仕、婚配与初任官职"},
            {"id": 3, "title": "贬谪与远游", "summary": "贬谪黄州、惠州与儋州三地", "breather": "人生如逆旅，我亦是行人。"},
            {"id": 4, "title": "晚年与终章", "summary": "北归常州与身后的余响"},
        ],
        "character": {
            "portrait_confidence": "medium",
            "portrait_refs": [
                {"title": "传世苏轼画像（后世摹绘）", "tier": "B", "note": "清瘦、稀疏短须"}
            ],
            "likeness": {
                "attested": ["清瘦长脸", "稀疏短须", "身形偏瘦"],
                "inferred": ["眼型", "鼻梁高度", "皱纹分布"],
            },
            "face_canon": {
                "front": "character/face/front.png",
                "three_quarter": "character/face/three_quarter.png",
                "profile": "character/face/profile.png",
            },
            "face": {
                "shape": "瘦长脸，高颧骨",
                "eyes": "细长，眼角上挑",
                "nose": "鼻梁直，鼻头略窄",
                "mouth": "唇薄",
                "hairline": "额际较高",
                "beard": "稀疏三绺短须",
                "marks": "右太阳穴附近少量小痣",
            },
            "constants": ["清瘦长脸", "眉骨略高", "身形偏瘦"],
            "stages": [
                {
                    "id": "youth",
                    "year_range": [1037, 1056],
                    "face": "少年清瘦，无皱纹；与 face 块同一骨相",
                    "hair": "束发，无冠",
                    "beard": "无须",
                    "robe": "青灰色交领布袍",
                    "accessories": "布履",
                    "reference": "character/narrative/youth.png",
                },
                {
                    "id": "middle",
                    "year_range": [1057, 1084],
                    "face": "眼角细纹，法令纹初现；骨相不变",
                    "hair": "文人幅巾",
                    "beard": "稀疏短须",
                    "robe": "月白交领长袍",
                    "accessories": "布履",
                    "reference": "character/narrative/middle.png",
                    "cover_reference": "character/cover/middle.png",
                },
                {
                    "id": "late",
                    "year_range": [1085, 1101],
                    "face": "两颊更瘦，法令纹深；骨相不变",
                    "hair": "幅巾",
                    "beard": "花白稀疏短须",
                    "robe": "深褐交领长袍",
                    "accessories": "布履",
                    "reference": "character/narrative/late.png",
                },
            ],
        },
        "scenes": [
            {
                "id": "s01",
                "chapter": 1,
                "year": 1037,
                "era_year": "景祐三年",
                "age": 0,
                "title": "眉山初生",
                "type": "fact",
                "identity": "commoner",
                "events": ["生于眉州眉山苏氏故宅"],
                "place": {"ancient": "眉州眉山", "modern": "四川眉山"},
                "companions": [],
                "props": [],
                "works": [],
                "composition": "远景，庭院与远山，襁褓置于画面下三分之一",
                "mood": "安静、朴拙",
                "motion": "static",
                "evidence": ["S1"],
                "disputed": False,
                "year_approx": False,
                "copy": {"heading": "眉山有子", "body": BODY, "disclaimer": ""},
            },
            {
                "id": "s12",
                "chapter": 3,
                "year": 1082,
                "era_year": "元丰五年",
                "month": 7,
                "age": 45,
                "title": "赤壁怀古",
                "type": "fact",
                "identity": "exile",
                "events": ["贬居黄州，泛舟赤壁，作《念奴娇·赤壁怀古》"],
                "place": {"ancient": "黄州赤壁", "modern": "湖北黄冈"},
                "companions": ["友人"],
                "props": [],
                "works": [
                    {
                        "title": "《念奴娇·赤壁怀古》",
                        "quote": "大江东去，浪淘尽，千古风流人物。",
                        "source": "S3",
                    },
                    dict(SECOND_WORK),
                ],
                "composition": "江面开阔，一叶扁舟，人物小于画面三分之一",
                "mood": "苍茫、开阔",
                "motion": "push_in",
                "evidence": ["S2", "S3"],
                "disputed": False,
                "year_approx": False,
                "copy": {"heading": "大江东去", "body": BODY, "disclaimer": ""},
            },
        ],
    }


def clone(data: dict) -> dict:
    return copy.deepcopy(data)
