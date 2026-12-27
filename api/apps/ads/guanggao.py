"""
广告位配置与读写。广告位固定为四个槽位，存在 MySQL ads 表里，后台可改内容、启停与起止时间。

公开接口只返回启用中、且在起止时间内的广告；展示和点击分别记一次数（MySQL 累计 + Redis 当日计数）。
不涉及任何用户信息。
"""
from datetime import datetime
from typing import Optional

from apps.auth.session import xianzai
from utils.logs import logger
from utils.mysql_tools import du, du_yige, init_jianku, xie

# 槽位 -> 位置说明。与前端 AdSlot 组件的 slot 对应
GUANGGAO_CAOWEI = {
    "home_top": {"ming": "首页顶部", "shuoming": "首页标题下方横幅", "weizhi": "home"},
    "bazi_result": {"ming": "八字结果页", "shuoming": "八字解读上方", "weizhi": "bazi"},
    "gua_result": {"ming": "六爻结果页", "shuoming": "六爻解读上方", "weizhi": "gua"},
    "reading_bottom": {"ming": "解读结果底部", "shuoming": "八字/六爻解读完成后底部", "weizhi": "reading"},
}


def _hang_zhuanhuan(hang: dict) -> dict:
    """数据库行转成接口/后台用的结构。"""
    return {
        "slot": hang["slot"],
        "title": hang.get("title") or "",
        "content": hang.get("content") or "",
        "image_url": hang.get("image_url") or "",
        "link_url": hang.get("link_url") or "",
        "enabled": bool(hang.get("enabled")),
        "starts_at": hang["starts_at"].isoformat(sep=" ", timespec="minutes") if hang.get("starts_at") else None,
        "ends_at": hang["ends_at"].isoformat(sep=" ", timespec="minutes") if hang.get("ends_at") else None,
        "impressions": int(hang.get("impressions") or 0),
        "clicks": int(hang.get("clicks") or 0),
        "updated_at": hang["updated_at"].isoformat(sep=" ", timespec="minutes") if hang.get("updated_at") else None,
        "updated_by": hang.get("updated_by") or "",
    }


def qu_quanbu() -> list:
    """后台用：全部槽位的当前配置（没配置过的槽位也给出空配置）。"""
    try:
        if not init_jianku():
            return []
        hangs = du("SELECT * FROM ads")
    except Exception:
        logger.exception("ads query failed")
        return []
    yiyou = {h["slot"]: _hang_zhuanhuan(h) for h in hangs}
    jieguo = []
    for slot, caowei in GUANGGAO_CAOWEI.items():
        if slot in yiyou:
            item = yiyou[slot]
        else:
            item = {"slot": slot, "title": "", "content": "", "image_url": "", "link_url": "",
                    "enabled": False, "starts_at": None, "ends_at": None,
                    "impressions": 0, "clicks": 0, "updated_at": None, "updated_by": ""}
        item["name"] = caowei["ming"]
        item["where"] = caowei["shuoming"]
        jieguo.append(item)
    return jieguo


def _zai_qi(hang: dict, now: datetime) -> bool:
    if not hang.get("enabled"):
        return False
    if not (hang.get("title") or hang.get("content") or hang.get("image_url")):
        return False
    if hang.get("starts_at") and hang["starts_at"] > now:
        return False
    if hang.get("ends_at") and hang["ends_at"] < now:
        return False
    return True


def qu_gongkai(slot: str) -> Optional[dict]:
    """公开用：返回当前展示的广告并记一次展示；没有则不返回。"""
    if slot not in GUANGGAO_CAOWEI:
        return None
    try:
        if not init_jianku():
            return None
        hang = du_yige("SELECT * FROM ads WHERE slot = %s", (slot,))
    except Exception:
        logger.exception("ad lookup failed slot=%s", slot)
        return None
    if not hang:
        return None
    now = xianzai()
    if not _zai_qi(hang, now):
        return None
    try:
        xie("UPDATE ads SET impressions = impressions + 1 WHERE slot = %s", (slot,))
    except Exception:
        logger.exception("ad impression update failed slot=%s", slot)
    return {k: v for k, v in _hang_zhuanhuan(hang).items()
            if k in ("slot", "title", "content", "image_url", "link_url")}


def ji_dianji(slot: str) -> bool:
    if slot not in GUANGGAO_CAOWEI:
        return False
    try:
        xie("UPDATE ads SET clicks = clicks + 1 WHERE slot = %s", (slot,))
        return True
    except Exception:
        logger.exception("ad click update failed slot=%s", slot)
        return False
