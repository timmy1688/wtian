"""
《宅经》阳宅原文：卷上按主题分条，卷下按二十四山分两段（前段「天门阳首」起、后段「乾天门」起）并各附外院总说。
数据由 dianji.zhengli.fengshui.zhaijing 整理，正文已删去宿命断语（以「……」标示），删空的山条不收。
"""
from functools import lru_cache
from typing import Optional

from dianji import du_json

ERSHISI_SHAN = ["壬", "子", "癸", "丑", "艮", "寅", "甲", "卯", "乙", "辰", "巽", "巳",
                "丙", "午", "丁", "未", "坤", "申", "庚", "酉", "辛", "戌", "乾", "亥"]
# 常见别称 → 检索键
BIEMING = {"鬼门": "艮", "风门": "巽", "人门": "坤", "天门": "乾", "天福": "巳"}


@lru_cache(maxsize=1)
def du_zhaijing() -> dict:
    return du_json("fengshui/zhaijing.json")


def shang_mulu() -> list:
    """卷上主题目录：[{"jian", "biaoti"}]。"""
    return [{"jian": t["jian"], "biaoti": t["biaoti"]} for t in du_zhaijing()["juan_shang"]["tiao"]]


def cha_shang(jian: str) -> Optional[dict]:
    """
    卷上按主题取文。
    :return: {"chuchu": "宅经·卷上·五虚五实", "wen": 正文, "shanguo": 是否删过断语}
    """
    for t in du_zhaijing()["juan_shang"]["tiao"]:
        if t["jian"] == jian:
            return {"chuchu": f"宅经·卷上·{t['biaoti']}", "wen": t["wen"], "shanguo": t["shanguo"]}
    return None


def cha_shan(shan: str, duan: int = 1) -> Optional[dict]:
    """
    卷下某山条目。duan=1 为前段（天门阳首起），duan=2 为后段（乾天门起）。
    :return: {"shan": 山名, "duan": 段号, "chuchu": "宅经·卷下·前段·辰", "wen": 条目；原文全为断语时为空串}
    """
    duan = 2 if duan == 2 else 1
    shuju = du_zhaijing()["juan_xia"][f"duan{duan}"]
    if shan not in shuju["shan"]:
        shan = BIEMING.get(shan, shan)
    if shan not in shuju["shan"]:
        return None
    return {"shan": shan, "duan": duan, "chuchu": f"宅经·卷下·{shuju['biaoti']}·{shan}", "wen": shuju["shan"][shan]}


def cha_waiyuan(duan: int = 1) -> Optional[dict]:
    """卷下段末外院总说。"""
    duan = 2 if duan == 2 else 1
    shuju = du_zhaijing()["juan_xia"][f"duan{duan}"]
    return {"chuchu": f"宅经·卷下·{shuju['biaoti']}·外院", "wen": shuju["waiyuan"]}


def cha_xulun() -> Optional[dict]:
    """卷下卷首总说（土气冲方、十二月方）。"""
    return {"chuchu": "宅经·卷下·卷首", "wen": du_zhaijing()["juan_xia"]["xulun"]}
