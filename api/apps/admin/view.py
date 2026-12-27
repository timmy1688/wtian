"""
后台接口（仅管理员）：访问统计、会员管理、广告位管理。

- GET  /admin/stats            每日访问汇总（沿用 /ops 的 huizong 结构，另加会员相关计数）
- GET/POST /admin/members      会员列表 / 新增
- PATCH/DELETE /admin/members/{id}  修改（密码、启用、到期、备注）/ 删除
- GET  /admin/ads              广告位列表（含未启用的槽位配置）
- PUT  /admin/ads/{slot}       保存某个槽位的广告内容
"""
import re
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from apps.ads.guanggao import GUANGGAO_CAOWEI, qu_quanbu
from apps.auth import session
from apps.auth.mima import qu_zaiyao
from apps.ops.huizong import huizong
from apps.ops.jishu import du_qu, shanghai_today
from utils.mysql_tools import du, du_yige, init_jianku, xie

app = APIRouter(prefix="/admin")

YONGHUMING_GESHI = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
JISHU_ZIDUAN = ("member_xiangpi", "login", "login_fail", "login_blocked", "ad_show", "ad_click")


def yao_qiu_admin(request: Request) -> dict:
    dangqian = session.qu_dangqian(request)
    if not dangqian or dangqian["role"] != "admin":
        raise HTTPException(status_code=401, detail="需要管理员登录")
    return dangqian


async def _du(sql, canshu=()):
    return await run_in_threadpool(du, sql, canshu)


async def _du_yige(sql, canshu=()):
    return await run_in_threadpool(du_yige, sql, canshu)


async def _xie(sql, canshu=()):
    return await run_in_threadpool(xie, sql, canshu)


async def _jiu_xu():
    return await run_in_threadpool(init_jianku)


class HuiyuanXinjian(BaseModel):
    username: str
    password: str = Field(min_length=6, max_length=64)
    display_name: str = ""
    expires_at: Optional[str] = None  # "YYYY-MM-DD" 或完整时间
    note: str = ""


class HuiyuanXiugai(BaseModel):
    password: Optional[str] = Field(default=None, min_length=6, max_length=64)
    display_name: Optional[str] = None
    enabled: Optional[bool] = None
    expires_at: Optional[str] = None
    note: Optional[str] = None


class GuanggaoQingqiu(BaseModel):
    title: str = ""
    content: str = ""
    image_url: str = ""
    link_url: str = ""
    enabled: bool = False
    starts_at: Optional[str] = None
    ends_at: Optional[str] = None


def _jieshi_date(wen: Optional[str]) -> Optional[datetime]:
    if wen is None:
        return None
    wen = wen.strip()
    if not wen:
        return None
    try:
        if len(wen) == 10:
            # 只写日期时按当天结束处理
            return datetime.strptime(wen, "%Y-%m-%d") + timedelta(hours=23, minutes=59, seconds=59)
        return datetime.strptime(wen.replace("T", " ")[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise HTTPException(status_code=422, detail="时间格式应为 YYYY-MM-DD 或 YYYY-MM-DD HH:MM")


def _shijian(dt):
    return dt.strftime("%Y-%m-%d %H:%M") if isinstance(dt, datetime) else None


@app.get("/stats")
async def admin_stats(_=Depends(yao_qiu_admin)):
    from utils.redis_tools import get_redis
    r = await get_redis()
    today = shanghai_today()
    store = await du_qu(r, today)
    baogao = huizong(store, today)
    # 会员 / 登录 / 广告计数从 Redis 原始字段补在表格行里
    baogao["members"] = {
        "note": "会员可无限次 AI 解读，不计入每日次数限制。",
        "counts": {name: sum(int(row.get(name, 0) or 0) for row in store.values()) for name in JISHU_ZIDUAN},
        "today": {name: int((store.get(today.isoformat(), {}) or {}).get(name, 0) or 0) for name in JISHU_ZIDUAN},
    }
    # 会员总数（库不可用时为空）
    baogao["members"].update({"total": None, "enabled": None})
    try:
        if await _jiu_xu():
            hangs = await _du("SELECT enabled, expires_at FROM members")
            now = session.xianzai()
            baogao["members"]["total"] = len(hangs)
            baogao["members"]["enabled"] = sum(
                1 for h in hangs if h["enabled"] and (h["expires_at"] is None or h["expires_at"] >= now))
    except Exception:
        pass
    return {"status": "success", **baogao}


@app.get("/members")
async def list_members(_=Depends(yao_qiu_admin)):
    if not await _jiu_xu():
        return {"status": "Failed", "message": "数据库暂不可用"}
    hangs = await _du(
        "SELECT id, username, display_name, enabled, expires_at, note, created_at, updated_at "
        "FROM members ORDER BY id DESC")
    for h in hangs:
        h["enabled"] = bool(h["enabled"])
        for k in ("expires_at", "created_at", "updated_at"):
            h[k] = _shijian(h[k])
    return {"status": "success", "members": hangs}


@app.post("/members")
async def create_member(body: HuiyuanXinjian, _=Depends(yao_qiu_admin)):
    if not YONGHUMING_GESHI.match(body.username):
        return {"status": "Failed", "message": "用户名应为 3-32 位字母、数字或 _ . -"}
    if not await _jiu_xu():
        return {"status": "Failed", "message": "数据库暂不可用"}
    if await _du_yige("SELECT id FROM members WHERE username = %s", (body.username,)):
        return {"status": "Failed", "message": "用户名已存在"}
    now = session.xianzai()
    await _xie(
        "INSERT INTO members (username, password_hash, display_name, enabled, expires_at, note, created_at, updated_at) "
        "VALUES (%s, %s, %s, 1, %s, %s, %s, %s)",
        (body.username, qu_zaiyao(body.password), body.display_name.strip(),
         _jieshi_date(body.expires_at), body.note.strip(), now, now),
    )
    return {"status": "success"}


@app.patch("/members/{mid}")
async def update_member(mid: int, body: HuiyuanXiugai, _=Depends(yao_qiu_admin)):
    if not await _jiu_xu():
        return {"status": "Failed", "message": "数据库暂不可用"}
    if not await _du_yige("SELECT id FROM members WHERE id = %s", (mid,)):
        return {"status": "Failed", "message": "会员不存在"}
    ziduan, zhi = [], []
    if body.password is not None:
        ziduan.append("password_hash = %s")
        zhi.append(qu_zaiyao(body.password))
    if body.display_name is not None:
        ziduan.append("display_name = %s")
        zhi.append(body.display_name.strip())
    if body.enabled is not None:
        ziduan.append("enabled = %s")
        zhi.append(1 if body.enabled else 0)
    if body.expires_at is not None:
        ziduan.append("expires_at = %s")
        zhi.append(_jieshi_date(body.expires_at))
    if body.note is not None:
        ziduan.append("note = %s")
        zhi.append(body.note.strip())
    if not ziduan:
        return {"status": "success"}
    ziduan.append("updated_at = %s")
    zhi.append(session.xianzai())
    zhi.append(mid)
    await _xie(f"UPDATE members SET {', '.join(ziduan)} WHERE id = %s", tuple(zhi))
    return {"status": "success"}


@app.delete("/members/{mid}")
async def delete_member(mid: int, _=Depends(yao_qiu_admin)):
    if not await _jiu_xu():
        return {"status": "Failed", "message": "数据库暂不可用"}
    await _xie("DELETE FROM members WHERE id = %s", (mid,))
    await _xie("DELETE FROM sessions WHERE member_id = %s", (mid,))
    return {"status": "success"}


@app.get("/ads")
async def list_ads(_=Depends(yao_qiu_admin)):
    return {"status": "success", "slots": GUANGGAO_CAOWEI, "ads": await run_in_threadpool(qu_quanbu)}


@app.put("/ads/{slot}")
async def save_ad(slot: str, body: GuanggaoQingqiu, admin=Depends(yao_qiu_admin)):
    if slot not in GUANGGAO_CAOWEI:
        return {"status": "Failed", "message": f"未知广告位：{slot}"}
    if body.link_url and not body.link_url.startswith(("http://", "https://")):
        return {"status": "Failed", "message": "链接需以 http:// 或 https:// 开头"}
    if body.image_url and not body.image_url.startswith(("http://", "https://", "/")):
        return {"status": "Failed", "message": "图片地址不合法"}
    if not await _jiu_xu():
        return {"status": "Failed", "message": "数据库暂不可用"}
    now = session.xianzai()
    await _xie(
        "INSERT INTO ads (slot, title, content, image_url, link_url, enabled, starts_at, ends_at, updated_at, updated_by) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE title=VALUES(title), content=VALUES(content), image_url=VALUES(image_url), "
        "link_url=VALUES(link_url), enabled=VALUES(enabled), starts_at=VALUES(starts_at), ends_at=VALUES(ends_at), "
        "updated_at=VALUES(updated_at), updated_by=VALUES(updated_by)",
        (slot, body.title.strip()[:128], body.content.strip()[:500], body.image_url.strip()[:500],
         body.link_url.strip()[:500], 1 if body.enabled else 0, _jieshi_date(body.starts_at),
         _jieshi_date(body.ends_at), now, admin["username"]),
    )
    return {"status": "success"}
