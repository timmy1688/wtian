"""
整理《穷通宝鉴》数据 → dianji/shuju/bazi/qiongtong_baojian.json（离线维护用）。

底本：维基文库《穷通宝鉴》录入本（十干 × 十二月调候）。
处理：繁转简、修正录入错字；按「三春/三夏/三秋/三冬某干」分节，取季节总论首段与各月首段（调候要旨）；
遇到含宿命断语或科甲、富贵一类功名断语的分句即止，只留调候用神。

    cd api && python -m dianji.zhengli bazi.qiongtong [--huancun /tmp/classics_cache]
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

from dianji.zhengli.gongju import JINYONG_CI, XUKE, guifan, qu_biaoji, xie_shuju, zhaiqu, zhua_wikitext

TIANGAN = "甲乙丙丁戊己庚辛壬癸"
JIJIE_YUEFEN = {"春": (1, 2, 3), "夏": (4, 5, 6), "秋": (7, 8, 9), "冬": (10, 11, 12)}
# Longest labels first so 「十一二月」 is not read as 「十一月」
YUEFEN_BIAOJI = [
    ("十一二月", (11, 12)), ("正二月", (1, 2)), ("五六月", (5, 6)), ("七八月", (7, 8)),
    ("十一月", (11,)), ("十二月", (12,)), ("十月", (10,)), ("正月", (1,)), ("二月", (2,)),
    ("三月", (3,)), ("四月", (4,)), ("五月", (5,)), ("六月", (6,)), ("七月", (7,)), ("八月", (8,)), ("九月", (9,)),
]
# 穷通宝鉴只取调候纲首；评断科名、富贵的分句从这里起止
DUANYU_CI = [
    "科甲", "登科", "及第", "富", "贵", "常人", "平人", "秀才", "生员", "贡", "功名", "一榜", "金榜", "黄榜",
    "衣衿", "白丁", "儒林", "风水", "庸", "劳苦", "困苦", "清寒", "妻", "子早",
    "玉堂", "金马", "黄阁", "翰苑", "显达", "名臣", "黉门", "皂隶", "雁塔", "腰金", "桃洞", "桃浪", "采芹",
    "食饩", "游庠", "一品", "为官", "云程", "青云", "上命", "上格", "平常", "成名", "立业", "名显", "异途",
]
JIJIE_SHANGXIAN = 150
YUEFEN_SHANGXIAN = 150
JIEDUAN_ZUISHAO = 15


def yuefen_biaoji(duan: str):
    for biaoji, yuefen in YUEFEN_BIAOJI:
        if duan.startswith(biaoji):
            return biaoji, yuefen
    return None, ()


def goujian(huancun: Path) -> tuple:
    """返回 (数据, oldid)。"""
    wikitext, oldid = zhua_wikitext("穷通宝鉴", huancun)
    wikitext = qu_biaoji(wikitext)
    # Bold month markers often sit mid-paragraph after a removed table; give each its own paragraph
    wikitext = re.sub(r"'''([^']{1,8})'''", lambda m: f"\n\n{m.group(1)}", wikitext)
    wikitext = wikitext.replace("'''", "")
    biaoti_hang = list(re.finditer(r"^(=+)\s*(.+?)\s*=+\s*$", wikitext, re.M))
    jiezhi_ci = JINYONG_CI + DUANYU_CI

    jieguo = {}
    for xuhao, hang in enumerate(biaoti_hang):
        biaoti = hang.group(2)
        pipei = re.fullmatch(r"三([春夏秋冬])([甲乙丙丁戊己庚辛壬癸])[木火土金水]", biaoti)
        if not pipei:
            continue
        jijie, gan = pipei.groups()
        wuxing = biaoti[-1]
        jiewei = biaoti_hang[xuhao + 1].start() if xuhao + 1 < len(biaoti_hang) else len(wikitext)
        duanluo = [guifan(d) for d in wikitext[hang.end():jiewei].split("\n\n")]
        duanluo = [d for d in duanluo if d]

        rigan = jieguo.setdefault(gan, {"jijie": {}, "yuefen": {}})
        zhuyao_yue = set()
        zonglun = None
        for duan in duanluo:
            biaoji, yuefen = yuefen_biaoji(duan)
            if not biaoji:
                if zonglun is None and not zhuyao_yue:
                    wen, jieduan = zhaiqu(duan, JIJIE_SHANGXIAN, jiezhi_ci)
                    if not jieduan or len(wen) >= JIEDUAN_ZUISHAO:
                        zonglun = {"biaoti": biaoti, "wen": wen, "jieduan": jieduan}
                continue
            # 「正月丙火……」 is the month's own section; 「正月用壬……」 is a passing remark in the season intro
            zhuyao = re.match(rf"{biaoji}(之)?{gan}", duan) is not None
            wen, jieduan = zhaiqu(duan, YUEFEN_SHANGXIAN, jiezhi_ci)
            if jieduan and len(wen) < JIEDUAN_ZUISHAO:
                continue
            for yue in yuefen:
                jian = str(yue)
                if jian in rigan["yuefen"] and (yue in zhuyao_yue or not zhuyao):
                    continue
                rigan["yuefen"][jian] = {"biaoti": f"{biaoji}{gan}{wuxing}", "wen": wen, "jieduan": jieduan}
                if zhuyao:
                    zhuyao_yue.add(yue)
        if zonglun:
            rigan["jijie"][jijie] = zonglun
    return jieguo, oldid


def jiancha(qiongtong: dict) -> list:
    wenti = []
    for gan in TIANGAN:
        rigan = qiongtong.get(gan)
        if not rigan:
            wenti.append(f"缺 {gan} 干")
            continue
        for jijie, yuefen in JIJIE_YUEFEN.items():
            if not rigan["jijie"].get(jijie) and not any(str(y) in rigan["yuefen"] for y in yuefen):
                wenti.append(f"{gan} {jijie} 既无季节总论也无月度段")
    return wenti


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--huancun", default="/tmp/classics_cache")
    huancun = Path(parser.parse_args(argv).huancun)
    huancun.mkdir(parents=True, exist_ok=True)

    qiongtong, banben = goujian(huancun)
    wenti = jiancha(qiongtong)
    if wenti:
        print("整理失败:", *wenti, sep="\n  ")
        return 1

    xie_shuju("bazi/qiongtong_baojian.json", {
        "yuanxinxi": {
            "shuming": "穷通宝鉴", "bieming": [], "menlei": "bazi", "banben": "维基文库录入本",
            "laiyuan": "https://zh.wikisource.org/wiki/穷通宝鉴", "oldid": [banben],
            "xuke": XUKE, "goujian_riqi": date.today().isoformat(), "goujianqi": "dianji.zhengli.bazi.qiongtong",
            "guolv_ci": JINYONG_CI + DUANYU_CI,
        },
        "rigan": qiongtong,
    })
    yueshu = sum(len(v["yuefen"]) for v in qiongtong.values())
    jishu = sum(len(v["jijie"]) for v in qiongtong.values())
    print(f"写入 qiongtong_baojian.json：{jishu} 条季节总论 + {yueshu} 条月令段")
    return 0


if __name__ == "__main__":
    sys.exit(main())
