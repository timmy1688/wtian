"""
紫微斗数全书：星曜（诸星问答 + 卷三庙旺与同垣诀）、十二宫论、格局、安星诀的确定性检索。
只做资料查找，不做紫微排盘。
"""
from functools import lru_cache
from typing import Optional

from dianji import du_json

# 检索别名 → 数据星名
XING_BIEMING = {
    "紫微星": "紫微", "天机星": "天机", "太阳星": "太阳", "武曲星": "武曲", "天同星": "天同",
    "廉贞星": "廉贞", "天府星": "天府", "太阴星": "太阴", "贪狼星": "贪狼", "巨门星": "巨门",
    "天相星": "天相", "天梁星": "天梁", "七杀星": "七杀", "破军星": "破军", "文昌星": "文昌",
    "文曲星": "文曲", "左辅星": "左辅", "右弼星": "右弼", "天魁": "天魁天钺", "天钺": "天魁天钺",
    "魁钺": "天魁天钺", "禄存星": "禄存", "天马星": "天马", "化禄星": "化禄", "化权星": "化权",
    "化科星": "化科", "化忌星": "化忌", "擎羊星": "擎羊", "羊刃": "擎羊", "陀罗星": "陀罗",
    "火星": "火星", "火": "火星", "铃星": "铃星", "铃": "铃星", "地空": "天空地劫", "天空": "天空地劫",
    "地劫": "天空地劫", "天刑星": "天刑", "天姚星": "天姚", "天哭": "天哭天虚", "天虚": "天哭天虚",
}
# 宫位别名 → 数据宫名
GONG_BIEMING = {
    "命": "命宫", "命宫": "命宫", "兄弟宫": "兄弟", "夫妻": "妻妾", "夫妻宫": "妻妾", "妻妾宫": "妻妾",
    "子女宫": "子女", "财帛宫": "财帛", "疾厄宫": "疾厄", "迁移宫": "迁移",
    "交友": "奴仆", "交友宫": "奴仆", "奴仆宫": "奴仆", "仆役": "奴仆", "仆役宫": "奴仆",
    "官禄宫": "官禄", "事业宫": "官禄", "田宅宫": "田宅", "福德宫": "福德", "父母宫": "父母",
}
GONG_SHUNXU = ["命宫", "兄弟", "妻妾", "子女", "财帛", "疾厄", "迁移", "奴仆", "官禄", "田宅", "福德", "父母"]


@lru_cache(maxsize=1)
def du_ziwei_doushu() -> dict:
    return du_json("ziwei/ziwei_doushu.json")


def xing_mulu() -> list:
    return list(du_ziwei_doushu()["xingyao"])


def gong_mulu() -> list:
    return list(du_ziwei_doushu()["gong"])


def geju_mulu() -> list:
    return [g["ming"] for g in du_ziwei_doushu()["geju"]]


def qu_xing(ming: str) -> Optional[dict]:
    """
    取某星的资料。
    :return: {"ming": 星名, "wen": 诸星问答正文（可能为空）, "miaowang": {庙/旺/陷/...: [地支]}, "jue": [同垣诀]}
    """
    shuju = du_ziwei_doushu()["xingyao"]
    ming = XING_BIEMING.get(ming, ming)
    if ming not in shuju:
        ming = ming[:-1] if ming.endswith("星") and ming[:-1] in shuju else ming
    item = shuju.get(ming)
    if not item:
        return None
    return {
        "ming": ming,
        "wen": item.get("wen", ""),
        "miaowang": item.get("miaowang", {}),
        "jue": item.get("jue", []),
    }


def qu_gong(ming: str) -> Optional[dict]:
    """
    取某宫的星曜入宫论。
    :return: {"ming": "命宫", "xiang": {星名: 文字}}
    """
    shuju = du_ziwei_doushu()["gong"]
    ming = GONG_BIEMING.get(ming, ming)
    item = shuju.get(ming)
    if not item:
        return None
    return {"ming": item["ming"], "xiang": item["xiang"]}


def cha_geju(miaoshu: str) -> list:
    """按格局名查找（可给全名或其中一段）。返回 [{"ke", "ming", "shuoming"}]。"""
    return [g for g in du_ziwei_doushu()["geju"] if miaoshu in g["ming"] or g["ming"] in miaoshu]


def qu_anxing(guanjian: str = "") -> list:
    """按标题关键字取安星诀段落（空串返回全部）。"""
    return [d for d in du_ziwei_doushu()["anxing"] if guanjian in d["biaoti"]]
