"""
登录接口：/auth/login、/auth/logout、/auth/me。

管理员：ADMIN_USER + ADMIN_PASSWORD_HASH（格式见 apps.auth.mima）。
会员：MySQL members 表。登录失败按 IP + 账号做简单限速（Redis 计数，15 分钟内 10 次）。
"""
import time

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from redis import asyncio as aioredis
from starlette.concurrency import run_in_threadpool

from apps.auth import session
from apps.auth.mima import yanzheng_mima
from apps.ops.jishu import ji
from utils.logs import logger
from utils.redis_tools import get_redis

app = APIRouter(prefix="/auth")

SHIBAI_SHANGXIAN = 10
SHIBAI_CHUANGKOU = 900


class DengluQingqiu(BaseModel):
    username: str
    password: str


def _rip(request: Request) -> str:
    return request.headers.get("x-real-ip") or (request.client.host if request.client else "unknown")


async def _jian_shi_bai(redis: aioredis.Redis, jian: str) -> int:
    try:
        return int(await redis.get(jian) or 0)
    except Exception:
        return 0


async def _ji_shi_bai(redis: aioredis.Redis, jian: str) -> None:
    try:
        await redis.incr(jian)
        await redis.expire(jian, SHIBAI_CHUANGKOU)
    except Exception:
        logger.exception("login fail counter failed")


@app.post("/login")
async def login(body: DengluQingqiu, request: Request, response: Response, redis=Depends(get_redis)):
    yonghu = body.username.strip()
    jian = f"auth_fail:{_rip(request)}:{yonghu}"
    if await _jian_shi_bai(redis, jian) >= SHIBAI_SHANGXIAN:
        await ji("login_blocked")
        return {"status": "limited", "message": "登录失败次数过多，请 15 分钟后再试"}

    shibai = {"status": "Failed", "message": "账号或密码不正确"}
    admin_user, admin_hash = session.admin_zhanghao()
    role, member_id = None, None
    if admin_user and admin_hash and yonghu == admin_user and yanzheng_mima(body.password, admin_hash):
        role = "admin"
    else:
        try:
            from utils.mysql_tools import du_yige, init_jianku
            if not init_jianku():
                return {"status": "Failed", "message": "登录服务暂不可用，请稍后再试"}
            huiyuan = du_yige("SELECT id, username, password_hash, enabled, expires_at FROM members WHERE username = %s", (yonghu,))
        except Exception:
            logger.exception("member login lookup failed")
            return {"status": "Failed", "message": "登录服务暂不可用，请稍后再试"}
        if huiyuan and huiyuan["enabled"] and yanzheng_mima(body.password, huiyuan["password_hash"]):
            if huiyuan["expires_at"] is not None and huiyuan["expires_at"] < session.xianzai():
                return {"status": "Failed", "message": "会员已到期，请联系管理员"}
            role, member_id = "member", huiyuan["id"]

    if not role:
        await _ji_shi_bai(redis, jian)
        await ji("login_fail")
        return shibai

    await run_in_threadpool(session.zhu_xiaolian)
    token = await run_in_threadpool(session.kai_hui, role, yonghu, member_id)
    session.shezhi_cookie(response, token, session.session_ttl_seconds())
    await ji("login")
    return {"status": "success", "role": role, "username": yonghu}


@app.post("/logout")
async def logout(request: Request, response: Response):
    token = session.qu_token(request)
    if token:
        try:
            from utils.mysql_tools import xie
            await run_in_threadpool(xie, "DELETE FROM sessions WHERE token_hash = %s", (session.sha256_token(token),))
        except Exception:
            logger.exception("logout delete failed")
    session.qing_chu_cookie(response)
    return {"status": "success"}


@app.get("/me")
async def me(request: Request):
    dangqian = await run_in_threadpool(session.qu_dangqian, request)
    if not dangqian:
        return {"status": "guest", "role": None, "username": None}
    return {"status": "success", "role": dangqian["role"], "username": dangqian["username"],
            "display_name": dangqian.get("display_name", ""),
            "unlimited": dangqian["role"] in ("admin", "member")}
