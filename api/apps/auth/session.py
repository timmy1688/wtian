"""
登录会话：HttpOnly Cookie 中的随机令牌，库里只存令牌的 SHA-256。

角色：admin（管理员，账号与摘要密码在环境变量 ADMIN_USER / ADMIN_PASSWORD_HASH）
      member（会员，账号密码在 MySQL members 表，可设启用与到期时间）。
会话有效期 SESSION_TTL_DAYS 天（默认 7），过期即失效。
"""
import hashlib
import os
import secrets
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Request

from utils.logs import logger
from utils.mysql_tools import du_yige, init_jianku, lianjie, xie

HUIMING = "wtian_session"
DEFAULT_TTL_DAYS = 7


def xianzai() -> datetime:
    """北京时间当前时间（naive），写库用。"""
    return datetime.utcnow() + timedelta(hours=8)


def sha256_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def session_ttl_seconds() -> int:
    try:
        return max(1, int(os.environ.get("SESSION_TTL_DAYS", DEFAULT_TTL_DAYS))) * 86400
    except ValueError:
        return DEFAULT_TTL_DAYS * 86400


def _cookie_secure() -> bool:
    return os.environ.get("COOKIE_SECURE", "1") != "0"


def kai_hui(role: str, username: str, member_id: Optional[int] = None) -> str:
    """新建会话，返回令牌（库里只存摘要）。"""
    init_jianku()
    token = secrets.token_urlsafe(32)
    now = xianzai()
    with lianjie() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO sessions (token_hash, role, username, member_id, created_at, expires_at) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (sha256_token(token), role, username, member_id, now, now + timedelta(seconds=session_ttl_seconds())),
            )
            # 顺手清掉过期会话
            cur.execute("DELETE FROM sessions WHERE expires_at < %s", (now,))
    return token


def shezhi_cookie(response, token: str, max_age: int) -> None:
    response.set_cookie(
        key=HUIMING, value=token, max_age=max_age, path="/",
        httponly=True, secure=_cookie_secure(), samesite="lax",
    )


def qing_chu_cookie(response) -> None:
    response.delete_cookie(key=HUIMING, path="/")


def qu_token(request: Request) -> Optional[str]:
    return request.cookies.get(HUIMING)


def qu_dangqian(request: Request) -> Optional[dict]:
    """
    从 Cookie 解析当前会话。返回 {"role": "admin"|"member", "username": str, "member_id": int|None}；
    未登录、会话过期或会员被停用/过期都返回 None。
    """
    token = qu_token(request)
    if not token:
        return None
    try:
        if not init_jianku():
            return None
        hang = du_yige(
            "SELECT role, username, member_id, expires_at FROM sessions WHERE token_hash = %s",
            (sha256_token(token),),
        )
    except Exception:
        logger.exception("session lookup failed")
        return None
    if not hang or hang["expires_at"] < xianzai():
        return None
    if hang["role"] == "member":
        try:
            huiyuan = du_yige(
                "SELECT id, username, display_name, enabled, expires_at FROM members WHERE id = %s",
                (hang["member_id"],),
            )
        except Exception:
            return None
        if not huiyuan or not huiyuan["enabled"]:
            return None
        if huiyuan["expires_at"] is not None and huiyuan["expires_at"] < xianzai():
            return None
        return {"role": "member", "username": huiyuan["username"], "member_id": huiyuan["id"],
                "display_name": huiyuan["display_name"]}
    return {"role": "admin", "username": hang["username"], "member_id": None}


def zhu_xiaolian() -> None:
    """登录前清掉死会话（表小，直接删）。"""
    try:
        xie("DELETE FROM sessions WHERE expires_at < %s", (xianzai(),))
    except Exception:
        logger.exception("session purge failed")


def admin_zhanghao() -> tuple:
    return os.environ.get("ADMIN_USER", ""), os.environ.get("ADMIN_PASSWORD_HASH", "")
