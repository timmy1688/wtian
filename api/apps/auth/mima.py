"""
密码摘要（PBKDF2-HMAC-SHA256），用于管理员（环境变量）与会员（MySQL）。

格式：pbkdf2_sha256$<迭代次数>$<盐 hex>$<摘要 hex>
生成管理员摘要：python -m apps.auth.mima 你的密码
"""
import hashlib
import hmac
import secrets

DIE_DUI = 120000
LEN_SHA256 = 32


def qu_zaiyao(mima: str, die_dai: int = DIE_DUI) -> str:
    yan = secrets.token_hex(16)
    zhai = hashlib.pbkdf2_hmac("sha256", mima.encode("utf-8"), bytes.fromhex(yan), die_dai, dklen=LEN_SHA256)
    return f"pbkdf2_sha256${die_dai}${yan}${zhai.hex()}"


def yanzheng_mima(mima: str, zaiyao: str) -> bool:
    try:
        suanfa, die_dai, yan, zhi = zaiyao.split("$")
        if suanfa != "pbkdf2_sha256":
            return False
        zhai = hashlib.pbkdf2_hmac("sha256", mima.encode("utf-8"), bytes.fromhex(yan), int(die_dai), dklen=LEN_SHA256)
        return hmac.compare_digest(zhai.hex(), zhi)
    except (ValueError, TypeError):
        return False


def _main():
    import sys
    if len(sys.argv) != 2:
        print("用法：python -m apps.auth.mima <密码>")
        raise SystemExit(1)
    print(qu_zaiyao(sys.argv[1]))


if __name__ == "__main__":
    _main()
