"""
MySQL 连接（后台数据：会员、登录会话、广告位）。使用 PyMySQL，连接参数取自环境变量：
MYSQL_HOST / MYSQL_PORT / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DB。

访问量小，每次操作开一个短连接；连接失败时由调用方决定怎么处理。线上和开发都用同一套环境变量。
"""
import os
import time

import pymysql
from pymysql.cursors import DictCursor

from utils.logs import logger

# 启动建表只做一次；失败（数据库尚未就绪）时，下次调用再试
_yi_chuangkou = {"ready": False}


def mysql_peizhi() -> dict:
    return {
        "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("MYSQL_PORT", "3306")),
        "user": os.environ.get("MYSQL_USER", "wtian"),
        "password": os.environ.get("MYSQL_PASSWORD", ""),
        "database": os.environ.get("MYSQL_DB", "wtian"),
    }


def lianjie() -> pymysql.connections.Connection:
    peizhi = mysql_peizhi()
    return pymysql.connect(
        host=peizhi["host"], port=peizhi["port"], user=peizhi["user"], password=peizhi["password"],
        database=peizhi["database"], charset="utf8mb4", cursorclass=DictCursor, autocommit=True,
        connect_timeout=5, read_timeout=10, write_timeout=10,
    )


def du(sql: str, canshu=()) -> list:
    with lianjie() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, canshu)
            return list(cur.fetchall())


def du_yige(sql: str, canshu=()):
    hang = du(sql, canshu)
    return hang[0] if hang else None


def xie(sql: str, canshu=()) -> int:
    """执行写语句，返回受影响行数（UPDATE/DELETE 用）或 lastrowid（INSERT 用）。"""
    with lianjie() as conn:
        with conn.cursor() as cur:
            n = cur.execute(sql, canshu)
            return cur.lastrowid if cur.lastrowid else n


# 会员、登录会话、广告位三张表；字段都是后台运营数据，不会写入生辰、问题、卦爻
JIANKU_SQL = [
    """CREATE TABLE IF NOT EXISTS members (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(64) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        display_name VARCHAR(64) NOT NULL DEFAULT '',
        enabled TINYINT NOT NULL DEFAULT 1,
        expires_at DATETIME NULL,
        note VARCHAR(255) NOT NULL DEFAULT '',
        created_at DATETIME NOT NULL,
        updated_at DATETIME NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS sessions (
        token_hash CHAR(64) PRIMARY KEY,
        role VARCHAR(16) NOT NULL,
        username VARCHAR(64) NOT NULL,
        member_id INT NULL,
        created_at DATETIME NOT NULL,
        expires_at DATETIME NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
    """CREATE TABLE IF NOT EXISTS ads (
        slot VARCHAR(64) PRIMARY KEY,
        title VARCHAR(128) NOT NULL DEFAULT '',
        content VARCHAR(500) NOT NULL DEFAULT '',
        image_url VARCHAR(500) NOT NULL DEFAULT '',
        link_url VARCHAR(500) NOT NULL DEFAULT '',
        enabled TINYINT NOT NULL DEFAULT 0,
        starts_at DATETIME NULL,
        ends_at DATETIME NULL,
        impressions BIGINT NOT NULL DEFAULT 0,
        clicks BIGINT NOT NULL DEFAULT 0,
        updated_at DATETIME NOT NULL,
        updated_by VARCHAR(64) NOT NULL DEFAULT ''
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci""",
]


def init_jianku(shichang: int = 3) -> bool:
    """建表（幂等）。数据库暂时连不上时重试几次，仍失败则记录日志，下次请求再试。"""
    if _yi_chuangkou["ready"]:
        return True
    for i in range(shichang):
        try:
            with lianjie() as conn:
                with conn.cursor() as cur:
                    for sql in JIANKU_SQL:
                        cur.execute(sql)
            _yi_chuangkou["ready"] = True
            return True
        except Exception as exc:  # 数据库未就绪时不阻断排盘接口
            logger.warning(f"mysql init failed attempt={i + 1}: {exc}")
            time.sleep(1)
    return False
