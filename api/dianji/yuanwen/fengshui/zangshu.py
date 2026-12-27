"""
《葬书》阴宅原文：十段正文（内篇一至四、外篇一至四、杂篇上下）与主题索引。
数据由 dianji.zhengli.fengshui.zangshu 整理，正文已删去宿命断语（以「……」标示）。
"""
from functools import lru_cache
from typing import Optional

from dianji import du_json


@lru_cache(maxsize=1)
def du_zangshu() -> dict:
    return du_json("fengshui/zangshu.json")


def pian_mingdan() -> list:
    """十段篇名，按原书顺序。"""
    return [p["pianming"] for p in du_zangshu()["pian"].values()]


def cha_pian(bianhao: str) -> Optional[dict]:
    """
    取某一段正文。bianhao 如 "内篇一"、"外篇四"、"杂篇上"。
    :return: {"chuchu": "葬书·内篇一", "wen": 正文, "shanguo": 是否删过断语}
    """
    pian = du_zangshu()["pian"].get(bianhao)
    if not pian:
        return None
    return {"chuchu": f"葬书·{pian['pianming']}", "wen": pian["wen"], "shanguo": pian["shanguo"]}


def zhuti_mulu() -> list:
    """主题目录：[{"jian": 检索键, "biaoti": 标题}]。"""
    return [{"jian": z["jian"], "biaoti": z["biaoti"]} for z in du_zangshu()["zhuti"]]


def cha_zhuti(jian: str) -> Optional[dict]:
    """
    按主题取文：把该主题涉及的各段从定位开头起，截到下一个主题定位点或段末。
    :return: {"jian", "biaoti", "duan": [{"chuchu": "葬书·内篇二", "wen": 段落}]}
    """
    shuju = du_zangshu()
    zhuti = next((z for z in shuju["zhuti"] if z["jian"] == jian), None)
    if not zhuti:
        return None
    pianzi = {z["pian"] for z in shuju["zhuti"] for z in z["duan"]}
    duan = []
    for weizhi in zhuti["duan"]:
        bianhao, kaitou = weizhi["pian"], weizhi["kaitou"]
        wen = shuju["pian"][bianhao]["wen"]
        qi = wen.find(kaitou)
        if qi < 0:
            continue
        # 同段中下一个主题的定位开头即为终点
        zhongdian = len(wen)
        for other in shuju["zhuti"]:
            for ow in other["duan"]:
                if ow["pian"] == bianhao:
                    oi = wen.find(ow["kaitou"], qi + len(kaitou))
                    if oi > qi:
                        zhongdian = min(zhongdian, oi)
        duan.append({"chuchu": f"葬书·{shuju['pian'][bianhao]['pianming']}", "wen": wen[qi:zhongdian], "weizhi": qi})
    return {"jian": jian, "biaoti": zhuti["biaoti"], "duan": duan}
