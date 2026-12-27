"""
紫微典籍检索：按紫微命盘确定性地取《紫微斗数全书》十二宫星曜入宫论，另提供星曜、宫位、格局、安星诀查询。
"""
import copy

from dianji.yuanwen.ziwei import ziwei_doushu

ZIWEI_SHANGXIAN = 720
# 关注方向对应的参照宫位（命宫之外）
GUANZHU_GONG = {
    "overall": "迁移", "career": "官禄", "wealth": "财帛",
    "love": "夫妻", "health": "疾厄", "study": "官禄",
}


def fu_miaowang(pan: dict) -> dict:
    """按卷三庙旺表为主星补上庙旺（表未列的支留空，不臆补）。"""
    pan = copy.deepcopy(pan)
    for palace in pan["palaces"]:
        for star in palace["main_stars"]:
            star["miaowang"] = ""
            item = ziwei_doushu.qu_xing(star["name"])
            if not item:
                continue
            for level, branches in item["miaowang"].items():
                if palace["branch"] in branches:
                    star["miaowang"] = level
                    break
    return pan


def ziwei_jiansuo(pan: dict, guanzhu: str = "overall") -> list:
    """
    按紫微命盘选取十二宫入宫论：先命宫主星，再关注方向对应宫位的主星；
    宫位无主星时借对宫主星。超出字数上限时停止追加，首段始终保留。
    :return: [{"chuchu": "紫微斗数全书·命宫·天同", "wen": 原文}]
    """
    xuanzhong, yiyou, zishu = [], set(), 0
    for palace_name in ("命宫", GUANZHU_GONG.get(guanzhu, "迁移")):
        palace = next((p for p in pan["palaces"] if p["name"] == palace_name), None)
        if palace is None:
            continue
        gong = ziwei_doushu.qu_gong(palace_name)
        if not gong:
            continue
        stars = [s["name"] for s in palace["main_stars"]] or palace["borrow"]["stars"]
        for star in stars:
            wen = gong["xiang"].get(star, "")
            shuoming = "入宫论"
            if not wen and palace_name != "命宫":
                # 卷二十二宫论未收全诸星时，以卷一同垣星的问答正文代之
                xing = ziwei_doushu.qu_xing(star)
                wen = (xing or {}).get("wen", "")
                shuoming = "星论"
            if not wen or wen in yiyou:
                continue
            if xuanzhong and zishu + len(wen) > ZIWEI_SHANGXIAN:
                continue
            xuanzhong.append({"chuchu": f"紫微斗数全书·{gong['ming']}·{star}（{shuoming}）", "wen": wen})
            yiyou.add(wen)
            zishu += len(wen)
    return xuanzhong


def zha_xing(ming: str) -> dict:
    """
    按星曜取资料。
    :return: {"chuchu": "紫微斗数全书·紫微", "wen": 问答正文, "miaowang": 庙旺地支, "jue": 同垣诀}
    """
    item = ziwei_doushu.qu_xing(ming)
    if item is None:
        raise KeyError(f"未知星曜：{ming}")
    return {"chuchu": f"紫微斗数全书·{item['ming']}", "wen": item["wen"],
            "miaowang": item["miaowang"], "jue": item["jue"]}


def zha_gong(ming: str) -> dict:
    """
    按宫位取星曜入宫论。
    :return: {"chuchu": "紫微斗数全书·命宫", "xiang": {星名: 文字}}
    """
    item = ziwei_doushu.qu_gong(ming)
    if item is None:
        raise KeyError(f"未知宫位：{ming}")
    return {"chuchu": f"紫微斗数全书·{item['ming']}", "xiang": item["xiang"]}


def zha_geju(miaoshu: str) -> list:
    """按格局名取格局说明：[{"chuchu", "ke", "ming", "shuoming"}]。"""
    return [{"chuchu": f"紫微斗数全书·定{g['ke']}局·{g['ming']}", **g}
            for g in ziwei_doushu.cha_geju(miaoshu)]


def zha_anxing(guanjian: str = "") -> list:
    """按标题关键字取安星诀原文：[{"chuchu", "biaoti", "wen"}]。"""
    return [{"chuchu": f"紫微斗数全书·{d['biaoti'] or '安身命例'}", "biaoti": d["biaoti"], "wen": d["wen"]}
            for d in ziwei_doushu.qu_anxing(guanjian)]
