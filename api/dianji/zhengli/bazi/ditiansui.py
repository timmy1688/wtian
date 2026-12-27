"""
整理《滴天髓》数据 → dianji/shuju/bazi/ditiansui.json（离线维护用）。

底本：维基文库《滴天髓》（陈素庵辑要本，原文 + 旧注，共四十二篇）。
处理：繁转简、修正录入错字；原文含宿命断语（寿夭、疾病、克夫克妻、贫贱、僧道等）的整条不收，
旧注按分句摘取，遇到断语词或超过字数上限即止。

    pip install opencc-python-reimplemented   # 仅整理书籍时需要
    cd api && python -m dianji.zhengli bazi.ditiansui [--huancun /tmp/classics_cache]
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

from dianji.zhengli.gongju import JINYONG_CI, XUKE, guifan, qu_biaoji, xie_shuju, zhaiqu, zhua_wikitext

PIANSHU = 42
TIANGAN = "甲乙丙丁戊己庚辛壬癸"
ZHU_SHANGXIAN = 200


def goujian(huancun: Path) -> tuple:
    """每篇取「原文 + 旧注」。返回 (篇数据, oldid 列表)。"""
    pian, banben = {}, []
    for xuhao in range(1, PIANSHU + 1):
        bianhao = f"{xuhao:02d}"
        wikitext, oldid = zhua_wikitext(f"滴天髓/{bianhao}", huancun)
        banben.append(oldid)
        pianming = re.search(r"\{\{Novel\|滴天髓\|([^|]+)", wikitext)
        zhengwen = wikitext.split("<onlyinclude>", 1)[-1].split("</onlyinclude>", 1)[0]
        yuanshi = []
        for hang in zhengwen.splitlines():
            if "{{+|" in hang:
                yuanshi.append({"yuanwen": guifan(qu_biaoji(hang)), "zhu": []})
            elif hang.startswith(":") and yuanshi:
                zhu = guifan(qu_biaoji(hang.lstrip(":")))
                if zhu:
                    yuanshi[-1]["zhu"].append(zhu)
        tiao = []
        for item in yuanshi:
            yuanwen = item["yuanwen"]
            if not yuanwen or any(ci in yuanwen for ci in JINYONG_CI):
                continue
            zhu, jieduan = zhaiqu("".join(item["zhu"]), ZHU_SHANGXIAN)
            tiao.append({"yuanwen": yuanwen, "zhu": zhu, "jieduan": jieduan})
        pian[bianhao] = {"pianming": guifan(pianming.group(1)) if pianming else bianhao, "tiao": tiao}
    return pian, banben


def jiancha(pian: dict) -> list:
    wenti = []
    if len(pian) != PIANSHU:
        wenti.append(f"篇数 {len(pian)} != {PIANSHU}")
    tiangan = {t["yuanwen"][0] for t in pian.get("02", {}).get("tiao", [])
               if t["yuanwen"] and t["yuanwen"][0] in TIANGAN}
    if tiangan != set(TIANGAN):
        wenti.append(f"天干论未覆盖十干：{sorted(set(TIANGAN) - tiangan)}")
    return wenti


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--huancun", default="/tmp/classics_cache")
    huancun = Path(parser.parse_args(argv).huancun)
    huancun.mkdir(parents=True, exist_ok=True)

    pian, banben = goujian(huancun)
    wenti = jiancha(pian)
    if wenti:
        print("整理失败:", *wenti, sep="\n  ")
        return 1

    xie_shuju("bazi/ditiansui.json", {
        "yuanxinxi": {
            "shuming": "滴天髓", "bieming": [], "menlei": "bazi", "banben": "陈素庵辑要本（原文与旧注）",
            "laiyuan": "https://zh.wikisource.org/wiki/滴天髓", "oldid": banben,
            "xuke": XUKE, "goujian_riqi": date.today().isoformat(), "goujianqi": "dianji.zhengli.bazi.ditiansui",
            "guolv_ci": JINYONG_CI,
        },
        "pian": pian,
    })
    tiaoshu = sum(len(p["tiao"]) for p in pian.values())
    print(f"写入 ditiansui.json：{len(pian)} 篇 {tiaoshu} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
