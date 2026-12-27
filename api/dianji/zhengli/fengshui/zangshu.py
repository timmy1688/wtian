"""
整理《葬书》数据 → dianji/shuju/fengshui/zangshu.json（离线维护用）。

底本：维基文库《地理眞詮/葬書》（吴澄删定八篇本，有句读，内篇四、外篇四、杂篇上下共十段）；
互校：维基文库《葬書 (四庫全書本)》（原文本无句读）与带刘则章注的《葬書/內篇》《葬書/外篇》《葬書/雜篇》，
   注本以粗体标出的原文用于对读，异文裁定见 JIAOKAN。
处理：繁转简（乾、徵不简化）、异体字统一；只收通行十段正文，不收注文；含宿命断语的小句删去（以「……」标示）；
   按主题建索引（生气、藏风得水、形势、五不葬、龙虎砂水、三吉六凶等）。

    cd api && python -m dianji.zhengli fengshui.zangshu [--huancun /tmp/classics_cache]
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

from dianji.zhengli.gongju import XUKE, shanqu, xie_shuju, zhuanhuan, zhua_wikitext

ZHU_TI = ["地理眞詮/葬書", "葬書 (四庫全書本)", "葬書/內篇", "葬書/外篇", "葬書/雜篇"]
PIAN = ["内篇一", "内篇二", "内篇三", "内篇四", "外篇一", "外篇二", "外篇三", "外篇四", "杂篇上", "杂篇下"]
DI_MING = {p: p for p in ("内篇一", "内篇二", "内篇三", "内篇四", "外篇一", "外篇二", "外篇三", "外篇四", "杂篇上", "杂篇下")}
# 底本里繁转简后仍不常见的异体字（乾、徵另用占位符保护）
YITI = {"畱": "留", "爲": "为", "囘": "回", "羣": "群", "峯": "峰", "衞": "卫", "靑": "青", "頫": "俯",
        "僃": "备", "疉": "叠", "㬪": "叠", "槖": "橐", "皷": "鼓", "虵": "蛇", "垜": "垛",
        "昻": "昂", "崙": "仑", "兩": "两", "剄": "颈", "焠": "淬", "斂": "敛", "蹻": "跷",
        "𫖯": "俯", "巓": "巅", "遶": "绕", "劒": "剑", "歳": "岁", "胷": "胸", "脇": "胁", "釡": "釜",
        "姤": "妒"}

# 异文裁定记录，随数据保存备查
JIAOKAN = [
    "内篇一「气感而应，鬼福及人」：底本 / 四库本作「鬼福及人」，注本粗体作「鬼福及后人」，「后」字从底本（注本多一后字为衍误）",
    "内篇二「藏於坦夷者宜深」：底本作「於」，繁转简统一为「于」；注本「土形气形」误，从底本「土形气行」",
    "内篇三「贵若千乘，富如万金」：底本 / 四库本 / 注本皆有此句，按宿命断语过滤，不收（以「……」标示）",
    "内篇四「乘其所来」：四库注本作「乘者其来」，从《地理眞詮》",
    "内篇四「是以君子夺神功，改天命」：四库注本无此句，注本粗体亦脱，从《地理眞詮》",
    "内篇四「若呼谷中」：四库注本作「若呼吸中」，从《地理眞詮》",
    "外篇三「夫乾如穴粟」：此处「乾」读作燥（干），非卦名；繁转简时保留乾字会与卦名混淆，据文意作「乾」并出校记",
    "外篇四「白虎驯俯」：底本作「驯𫖯」（俯），注本作「驯俯」，从底本",
    "杂篇上「灭国亡家」「兵死刑囚」「女病男囚」「子灭孙死」「凶祸伏逃」等句：底本因袭旧本，按宿命断语过滤，不收",
    "杂篇下「歳时之乖」：底本「歳」为「岁」异体，繁转简后统一为岁",
]

# 宿命断语 / 评断吉凶祸福的小句整句删去
JINYONG = [
    "灭国亡家", "灭亡", "兵死", "法当破死", "朝穴暮哭", "淫妻", "灾舍焚仓", "女病男囚", "子灭孙死",
    "凶祸", "伏逃", "凶危", "虏王灭侯", "败椁", "凶宅", "男囚", "孙死", "生新凶", "消已福",
]
# 只评贵贱、王侯、富贵格局的小句也不收，以免当作断语引用
DUANYU = [
    "王者", "王侯", "可富", "凤贵", "贵寿", "荣贵", "爵禄三公", "开府建国", "胙土分茅", "九棘三槐",
    "永昌且欢", "百事昏乱", "万金", "吉昌", "牛富", "千乘", "吉庆荣贵", "其葬王者", "贵若",
]

# 主题索引：检索键 → (标题, [各段中的定位开头])
ZHUTI = [
    ("shengqi", "生气", [
        ("内篇一", "葬者，乘生气也"),
        ("内篇二", "夫阴阳之气，噫而为风"),
        ("杂篇下", "天光下临，地德上载"),
    ]),
    ("cangfeng", "藏风得水", [
        ("内篇二", "经曰：气乘风则散，界水则止"),
        ("内篇二", "藏于涸燥者宜浅"),
        ("内篇三", "形止气蓄"),
    ]),
    ("xingshi", "形势（千尺为势、百尺为形）", [
        ("内篇三", "地势原脉"),
        ("外篇一", "夫重冈叠阜"),
        ("外篇二", "势如万马"),
        ("杂篇上", "占山之法"),
        ("杂篇下", "夫葬乾者"),
    ]),
    ("wubuzang", "五不葬（童、断、石、过、独）", [
        ("内篇四", "山之不可葬者五"),
    ]),
    ("longhu", "四势：青龙白虎朱雀玄武", [
        ("外篇四", "夫葬以左为青龙"),
        ("外篇四", "夫以支为龙虎者"),
        ("外篇四", "朱雀源于生气"),
    ]),
    ("shuishikou", "水口与过水止龙", [
        ("外篇三", "夫外气所以聚内气"),
        ("外篇四", "朱雀源于生气"),
    ]),
    ("tuxing", "土质与穴土", [
        ("外篇三", "夫土欲细而坚"),
        ("外篇一", "乘金相水"),
    ]),
    ("sanjixiong", "三吉六凶", [
        ("杂篇下", "盖穴有三吉"),
    ]),
    ("sishi", "四势八方", [
        ("杂篇下", "经曰：地有四势"),
    ]),
    ("shunxu", "当择其特与支垅之辨", [
        ("外篇一", "夫重冈叠阜"),
        ("外篇一", "故支葬其巅"),
    ]),
]


def qu_zhengwen(wikitext: str) -> dict:
    parts = re.split(r"==\s*([^=]+?)\s*==", wikitext)
    nz = {n.strip(): re.sub(r"\s+", "", b).strip() for n, b in zip(parts[1::2], parts[2::2])}
    return nz


def guifan_wen(wen: str) -> str:
    wen = wen.replace("乾", "\ue100").replace("徵", "\ue101")
    wen = zhuanhuan.convert(wen)
    wen = wen.replace("\ue100", "乾").replace("\ue101", "徵")
    for k, v in YITI.items():
        wen = wen.replace(k, v)
    wen = wen.replace("於", "于").replace("蔵", "藏").replace("蔵", "藏")
    return wen


def goujian(huancun: Path) -> tuple:
    """返回 (数据字典, oldid 字典)。"""
    wen, oldids = {}, {}
    for t in ZHU_TI:
        wikitext, oldid = zhua_wikitext(t, huancun)
        wen[t] = wikitext
        oldids[t] = oldid
    nz = qu_zhengwen(wen["地理眞詮/葬書"])
    pian = {}
    for bianhao in PIAN:
        yuan = nz.get(bianhao) or nz.get(bianhao.replace("杂", "雜").replace("内", "內"))
        if not yuan:
            raise RuntimeError(f"底本缺 {bianhao} 段")
        yuan = guifan_wen(yuan)
        jing, shanguo = shanqu(yuan, JINYONG + DUANYU)
        pian[bianhao] = {"pianming": DI_MING[bianhao], "wen": jing, "shanguo": shanguo}
    zhuti = []
    for jian, biaoti, weizhi in ZHUTI:
        duan = []
        for bianhao, kaitou in weizhi:
            i = pian[bianhao]["wen"].find(kaitou)
            if i < 0:
                raise RuntimeError(f"主题 {jian} 在 {bianhao} 找不到「{kaitou}」")
            duan.append({"pian": bianhao, "kaitou": kaitou, "weizhi": i})
        zhuti.append({"jian": jian, "biaoti": biaoti, "duan": duan})
    return {"pian": pian, "zhuti": zhuti}, oldids


def jiancha(shuju: dict) -> list:
    wenti = []
    pian = shuju["pian"]
    if list(pian) != PIAN:
        wenti.append(f"段数 {len(pian)} != {len(PIAN)}")
    if any(not v["wen"] for v in pian.values()):
        wenti.append("有空段")
    if sum(len(v["wen"]) for v in pian.values()) < 1800:
        wenti.append("正文过短，疑整理出错")
    for zh in shuju["zhuti"]:
        if not zh["duan"]:
            wenti.append(f"主题 {zh['jian']} 无定位")
    return wenti


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--huancun", default="/tmp/classics_cache")
    huancun = Path(parser.parse_args(argv).huancun)
    huancun.mkdir(parents=True, exist_ok=True)
    shuju, oldids = goujian(huancun)
    wenti = jiancha(shuju)
    if wenti:
        print("整理失败:", *wenti, sep="\n  ")
        return 1
    lu = xie_shuju("fengshui/zangshu.json", {
        "yuanxinxi": {
            "shuming": "葬书",
            "bieming": ["葬经"],
            "menlei": "fengshui",
            "banben": "地理眞詮本（吴澄删定十篇，带句读），四库本与刘则章注本参校",
            "laiyuan": [f"https://zh.wikisource.org/wiki/{t}" for t in ZHU_TI],
            "oldid": oldids,
            "xuke": XUKE + "正文据《地理眞詮》吴澄删定本，四库本与注本粗体原文参校，异文裁定见 jiaokan。",
            "goujian_riqi": date.today().isoformat(),
            "goujianqi": "dianji.zhengli.fengshui.zangshu",
            "jiaokan": JIAOKAN,
            "guolv_ci": JINYONG + DUANYU,
        },
        **shuju,
    })
    zishu = sum(len(v["wen"]) for v in shuju["pian"].values())
    print(f"写入 {lu.name}：{len(shuju['pian'])} 段 {zishu} 字，{len(shuju['zhuti'])} 个主题")
    return 0


if __name__ == "__main__":
    sys.exit(main())
