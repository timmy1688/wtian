"""
典籍层（dianji）：古籍原文数据与检索，分三层。

    shuju/<门类>/<书>.json         整理好的纯数据（带 yuanxinxi：书名、版本、来源 oldid、许可、过滤词、sha256）
    yuanwen/<门类>/<书>.py         运行时按书读取数据（只读 JSON，不联网、不依赖 opencc）
    jiansuo/<门类>.py              检索入口：按命盘特征 / 主题 / 星曜等确定性取原文
    zhengli/<门类>/<书>.py         离线整理脚本：维基文库原文 → data（只在维护数据时运行）

门类：yijing 易经、bazi 八字、fengshui 风水、ziwei 紫微。
    cd api && python -m dianji.zhengli [书目...] [--huancun DIR]
"""
import json
from pathlib import Path

SHUJU = Path(__file__).resolve().parent / "shuju"

MENLEI_MING = {"yijing": "易经", "bazi": "八字", "fengshui": "风水", "ziwei": "紫微"}


def du_json(wenjianming: str) -> dict:
    """读取 dianji/shuju 下的数据文件，如 "bazi/ditiansui.json"。"""
    with (SHUJU / wenjianming).open(encoding="utf-8") as fh:
        return json.load(fh)


def lou_catalog() -> list:
    """书架目录：各门类数据集的元信息摘要，供知识库页面展示。"""
    mulu = []
    for menlei in ("yijing", "bazi", "fengshui", "ziwei"):
        for wenjian in sorted((SHUJU / menlei).glob("*.json")):
            yuanxinxi = du_json(f"{menlei}/{wenjian.name}").get("yuanxinxi", {})
            mulu.append({"menlei": menlei, "menlei_ming": MENLEI_MING[menlei],
                         "id": wenjian.stem, "yuanxinxi": yuanxinxi})
    return mulu
