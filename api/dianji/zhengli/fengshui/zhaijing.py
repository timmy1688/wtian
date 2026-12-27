"""
构建《宅经》（旧题黄帝宅经）数据 dianji/shuju/fengshui/zhaijing.json（只在维护数据时运行）。

底本：维基文库《宅經（四庫全書本）》卷上、卷下（四库本原无句读）；
句读据维基文库带标点的《宅經》录入本，按字对齐后移到四库本上；对齐差异在 JIAOKAN 中逐条裁定，正文以四库本为准。
处理：繁转简（乾、徵不简化）；卷上按主题分条，卷下按二十四山拆条；含宿命断语的小句删去（以「……」标示）。

    cd api && python -m dianji.zhengli fengshui.zhaijing [--huancun /tmp/classics_cache]
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

from dianji.zhengli.gongju import XUKE, chu_biaodian, xie_shuju, zhuanhuan, zhua_wikitext

ZHENGWEN = ["宅經/卷上", "宅經/卷下", "宅經 (四庫全書本)/卷上", "宅經 (四庫全書本)/卷下"]
# 四库本异体字统一为简体正字（乾、徵保留）
FIXES = {"隂": "阴", "𤣥": "玄", "㝠": "冥", "㬉": "暖", "徳": "德", "髙": "高", "宻": "密", "夘": "卯",
         "夀": "寿", "逺": "远", "戸": "户", "毎": "每", "䕶": "护", "穏": "稳", "鬬": "斗", "鬭": "斗",
         "脇": "胁", "㕔": "厅", "㓜": "幼", "厰": "厂", "廏": "厩", "浄": "净", "増": "增", "藂": "丛",
         "寳": "宝", "懐": "怀", "賔": "宾", "虵": "蛇", "嚢": "囊", "兊": "兑", "徴": "徵", "慜": "悯",
         "悮": "误", "㑹": "会", "嵗": "岁", "㝷": "寻", "斈": "学", "峯": "峰", "巖": "岩", "羣": "群",
         "緑": "绿", "爲": "为", "於": "于", "髪": "发", "倣": "仿", "摉": "搜", "勗": "勖", "逈": "迥"}

JIAOKAN = [
    "卷上「凡人所居，无不在宅」带句读本误作「不在客」，从四库本",
    "卷上「大者大说（悦）小者小论」带句读本误作「大训」，从四库本",
    "卷上「八卦宅经」「八卦九宫」带句读本误作「八分」，从四库本",
    "卷上「例皆违犯大经」带句读本作「便皆」，从四库本",
    "卷上「顺之则亨，逆之则否」带句读本误作「逆之测否」，从四库本",
    "卷上「此实养生灵之圣法也」带句读本误作「宝」，从四库本",
    "卷上「坤将三女巽离兑」带句读本误作「箕离克」，从四库本",
    "卷上「从酉向卯」「从卯向酉」带句读本误作「卵」「犯」，「从艮向坤」误作「从奶粉向坤」，从四库本",
    "卷上「即家破逃散」带句读本作「即有」，从四库本",
    "卷上「勤依天道天德月德」带句读本衍「貌岸然」三字，从四库本",
    "卷上「又此二宅修造」带句读本误作「悠扬造」，从四库本",
    "卷上「黄幡黑方」带句读本误作「黄播」，从四库本",
    "卷上带句读本一段夹注重出（「凡诸刑杀在刑祸方者……」与四库注文同），不收",
    "卷上「其田虽良，薅锄乃芳，其宅虽善」带句读本误作「虽艮」「其它」，从四库本",
    "卷上「龙骧虎步」带句读本误作「龙骇」，「物业」误作「牧业」，从四库本",
    "卷上「宫羽徵三姓」带句读本误作「微」，从四库本",
    "卷上「朱衣紫绶」带句读本误作「朱农紫缓」，「客死蒿蓬」误作「篙蓬」，从四库本",
    "卷上四库本有标题「凡修宅次第法」，带句读本脱，据四库本补",
    "卷上「八卦九宫分形列象」带句读本误作「八势」，从四库本",
    "卷上「移南徙北」带句读本误作「徒」，「阴阳交分」误作「父分」，从四库本",
    "卷上「搜神记」带句读本作「摉」，「鬼魅」误作「鬼魁」，「阴阳虚无，岂为常定」误作「阴肉虚无，岂为党定」，从四库本",
    "卷上「是事俨雅」带句读本误作「伊雅」，「未尝安」误作「未当安」，从四库本",
    "卷上带句读本「上官求和」「向名福德方往东」「龟头月」「见宅」「大树」「帝略」「防此」「又天」「已丙」等误字，均从四库本",
    "卷下带句读本脱「地府青龙左手主三元宜子孙恒令清净」一句及「硙」「资」「豪」等字，从四库本",
    "卷下「延迓宾朋」带句读本作「延迟」，「兴达」作「兴远」，从四库本",
    "卷下「足跽跛蹇」带句读本作「足踞破塞」，从四库本",
    "卷下「痼疾」句：底本「牢狱气满火怪」等从四库本",
    "卷下后段「已朱雀」四库本作「已」，按二十四山次第（巳）录作「巳」",
    "卷下后段「甲宅得」四库本作「得」，带句读本作「德」，据下文「甲宅德」及「宜置碓」从四库本；「乙金匮」从四库本，带句读本作「金匠」",
]

ERSHISI_SHAN = ["壬", "子", "癸", "丑", "艮", "寅", "甲", "卯", "乙", "辰", "巽", "巳",
                "丙", "午", "丁", "未", "坤", "申", "庚", "酉", "辛", "戌", "乾", "亥"]

# 宿命断语 / 疾病、牢狱、贫贱、克害一类的小句不收；只保留形势、宜忌、「经曰」一类
JINYONG = [
    "害命坐人", "损家长", "大病", "头项", "死丧", "失魂", "伤目", "水灾", "口舌", "斗讼", "罚狱",
    "官狱", "盗贼", "鬼魅", "火光", "怪异", "偏枯", "淋肿", "伤胎", "系狱", "被盗", "亡败", "伤折",
    "刑伤", "惊伤", "跛蹇", "筋急", "惊恐", "吐血", "颠狂", "疮病", "霹雳", "流血", "六畜伤死",
    "家破", "逃散", "绝后", "绝嗣", "绝种", "先灵", "七世亡魂", "悲忧", "受苦", "零落", "客死",
    "移乡", "妨主", "易主", "杀父", "杀母", "杀子孙", "火殃", "飞灾", "飞祸", "贫穷", "贫薄",
    "贫耗", "受殃", "当凶", "天寿", "寿考", "必易主", "蛇畜作怪", "刀兵",
    "命座", "犯之", "犯者", "命犯", "心痛", "讼狱", "狱讼", "灾咎",
]
FENJU = re.compile(r"[^，。；：！？、]+[，。；：！？、]?")

# 卷上按主题分条（检索键用拼音，标题、起点按原文）
JUANSHANG_TIAO = [
    ("zonglun", "宅者阴阳之枢纽", "夫宅者", "二十四路者"),
    ("ershisilu", "二十四路与阴阳之位", "二十四路者", "凡之阳宅"),
    ("longtou", "阳宅阴宅之龙与修造方位", "凡之阳宅", "故福德之方"),
    ("fudezhi", "福德之方宜清洁阔厚", "故福德之方", "再入阴入阳"),
    ("fude", "阴阳往来的修造次第", "再入阴入阳", "又云：刑祸之方"),
    ("xinghuo", "刑祸之方宜狭薄、福德之方宜开拓", "又云：刑祸之方", "又云：宅有五虚"),
    ("wuxu", "五虚五实", "又云：宅有五虚", "又云：宅乃渐昌"),
    ("xiuzao", "修造次第与先修刑祸后修福德", "又云：宅乃渐昌", "又宅书云"),
    ("jiajing", "宅以形势为身体", "又宅书云", "又云每年有十二月"),
    ("yueqi", "十二月生气死气方位", "又云每年有十二月", None),
]

# 卷下分两段，各以二十四山为序。每段列 (山, 原文领起字)。
# 前段自「天门阳首」（乾）起，后段自「乾天门」起；前段地府青龙为戌，后段「已朱雀」为巳。
DUAN_YI = [
    ("乾", "天门阳首"), ("亥", "亥为朱雀"), ("壬", "壬为大祸"), ("子", "子为死丧"), ("癸", "癸为罚狱"),
    ("丑", "丑为官狱"), ("艮", "鬼门宅"), ("寅", "寅为天刑"), ("甲", "甲为宅刑"), ("卯", "卯龙右胁"),
    ("乙", "乙螣蛇"), ("辰", "辰为白虎"), ("巽", "风门宜"), ("巳", "巳天福"), ("丙", "丙明堂"),
    ("午", "午吉昌"), ("丁", "丁天仓"), ("未", "未天府"), ("坤", "人门龙肠"), ("申", "申玉堂"),
    ("庚", "庚宅德"), ("酉", "酉大德"), ("辛", "辛金匮"), ("戌", "地府青龙"),
]
DUAN_ER = [
    ("乾", "乾天门"), ("亥", "亥为天福"), ("壬", "壬宅福"), ("子", "子吉昌"), ("癸", "癸天仓"),
    ("丑", "丑天府"), ("艮", "艮鬼门"), ("寅", "寅玉堂"), ("甲", "甲宅得"), ("卯", "卯大德"),
    ("乙", "乙金匮"), ("辰", "辰地府"), ("巽", "巽风宜"), ("巳", "巳朱雀"), ("丙", "丙大祸"),
    ("午", "午为死丧"), ("丁", "丁罚狱"), ("未", "未为官狱"), ("坤", "坤人门"), ("申", "申天刑"),
    ("庚", "庚宅刑"), ("酉", "酉刑狱"), ("辛", "辛为螣蛇"), ("戌", "戌白虎"),
]
WAIYUAN_KAITOU = {1: "外巽之位", 2: "外乾院"}


def qu_siku_wen(wikitext: str, juan: str) -> str:
    zheng = wikitext.split("<onlyinclude>", 1)[1].split("</onlyinclude>", 1)[0]
    zheng = re.sub(r"\{\{SK notes\|.*?\}\}", "", zheng)
    zheng = re.sub(r"\{\{[^}]*\}\}", "", zheng)
    zheng = re.sub(r"<[^>]+>", "", zheng).replace("　", "")
    zheng = zheng.replace("欽定四庫全書", "")
    return zheng.replace(f"宅經{juan}", "").strip()


def qu_biaodian_wen(wikitext: str) -> str:
    zheng = wikitext.split("<onlyinclude>", 1)[1].split("</onlyinclude>", 1)[0]
    zheng = re.sub(r"\{\{\*\|.*?\}\}", "", zheng)
    zheng = re.sub(r"<[^>]+>", "", zheng)
    return re.sub(r"\s+", "", zheng)


def jian_hua(wen: str) -> str:
    wen = wen.replace("乾", "\ue100").replace("徵", "\ue101")
    wen = zhuanhuan.convert(wen)
    wen = wen.replace("\ue100", "乾").replace("\ue101", "徵")
    for k, v in FIXES.items():
        wen = wen.replace(k, v)
    return wen


def bu_judu(wen: str) -> str:
    """对齐后可能留下两句紧贴处，补上句读（均为句意停顿，不改字）。"""
    for a, b in [
        ("从戌向辰移从乾向巽", "从戌向辰移。从乾向巽"),
        ("故不为灾又云", "故不为灾。又云"),
        ("故不可独信命也先修", "故不可独信命也。先修"),
        ("有稍高竖屋亦不利。诀", "有稍高竖屋亦不利。诀"),
        ("忌高及龟头厅丁天仓", "忌高及龟头厅。丁天仓"),
        ("舍屋宜平而薄外天德", "舍屋宜平而薄。外天德"),
        ("并大吉。外玉堂", "并大吉。外玉堂"),
        ("大便。外大德", "大德。外大德"),
        ("外金匮青龙", "外金匮、青龙"),
        ("已朱雀", "巳朱雀"),
    ]:
        wen = wen.replace(a, b)
    return wen


def shanqu_xiaoshuo(wen: str) -> tuple:
    """删去含祸福断语的小句，连续删去处合为一个「……」。整条删空的条目返回空串，不保留。"""
    from dianji.zhengli.gongju import shanqu
    jieguo, shanguo = shanqu(wen, JINYONG)
    jieguo = jieguo.strip("，、；：")
    if jieguo in ("", "……") or not any(ch not in "……。，、；：" for ch in jieguo):
        return "", shanguo
    if not jieguo.endswith(("。", "！", "？", "…")):
        jieguo += "。"
    return jieguo, shanguo


def fen_ershisishan(juan_xia: str) -> dict:
    """卷下拆为前段（天门阳首起）、后段（乾天门起）：每段二十四山条目 + 段末外院总说。"""
    first = juan_xia.find("天门阳首")
    second = juan_xia.find("乾天门")
    if first < 0 or second < 0:
        raise RuntimeError("can not find volume 2 boundaries")
    xulun = juan_xia[:first]
    segs = {1: juan_xia[first:second], 2: juan_xia[second:]}
    duans = {}
    for duanhao, (chuku, biaoti) in {1: (DUAN_YI, "前段（天门阳首起）"), 2: (DUAN_ER, "后段（乾天门起）")}.items():
        seg = segs[duanhao]
        kaishi = [seg.find(kaitou) for _, kaitou in chuku]
        if any(i < 0 for i in kaishi):
            que = [shan for (shan, kaitou), i in zip(chuku, kaishi) if i < 0]
            raise RuntimeError(f"missing mountains in segment {duanhao}: {que}")
        if kaishi != sorted(kaishi):
            raise RuntimeError(f"mountains out of order in segment {duanhao}")
        wai_i = seg.find(WAIYUAN_KAITOU[duanhao])
        if wai_i < 0:
            raise RuntimeError(f"missing outer section in segment {duanhao}")
        shan = {}
        for idx, (shanming, _) in enumerate(chuku):
            jieshu = kaishi[idx + 1] if idx + 1 < len(kaishi) else wai_i
            shan[shanming] = seg[kaishi[idx]:jieshu]
        duans[f"duan{duanhao}"] = {
            "biaoti": biaoti,
            "shan": shan,
            "waiyuan": seg[wai_i:],
        }
    return {"xulun": xulun, **duans}


def goujian(huancun: Path) -> tuple:
    """返回 (宅经数据字典, oldid 字典)。"""
    wen, oldids = {}, {}
    for t in ZHENGWEN:
        wikitext, oldid = zhua_wikitext(t, huancun)
        wen[t] = wikitext
        oldids[t] = oldid
    juan = {}
    for j in ("卷上", "卷下"):
        siku = qu_siku_wen(wen[f"宅經 (四庫全書本)/{j}"], j)
        biaodian = qu_biaodian_wen(wen[f"宅經/{j}"])
        peibiao, _ = chu_biaodian(siku, biaodian)
        juan[j] = bu_judu(jian_hua(peibiao))

    shang_wen = juan["卷上"]
    tiao = []
    for jian, biaoti, kaitou, xiayitiao in JUANSHANG_TIAO:
        i = shang_wen.find(kaitou)
        if i < 0:
            raise RuntimeError(f"卷上 missing topic {jian}: {kaitou}")
        j = shang_wen.find(xiayitiao, i + 1) if xiayitiao else len(shang_wen)
        if j < 0:
            raise RuntimeError(f"卷上 missing next topic after {jian}: {xiayitiao}")
        yuanwen = shang_wen[i:j].strip()
        wen_j, shanguo = shanqu_xiaoshuo(yuanwen)
        tiao.append({"jian": jian, "biaoti": biaoti, "wen": wen_j, "shanguo": shanguo})

    duan = fen_ershisishan(juan["卷下"])
    xulun, shanguo = shanqu_xiaoshuo(duan["xulun"])
    duan["xulun"] = xulun
    for key in ("duan1", "duan2"):
        shan = {}
        for ming, yuanwen in duan[key]["shan"].items():
            shan[ming], _ = shanqu_xiaoshuo(yuanwen)
        duan[key]["shan"] = shan
        duan[key]["waiyuan"], _ = shanqu_xiaoshuo(duan[key]["waiyuan"])
    return {"juan_shang": {"tiao": tiao}, "juan_xia": duan}, oldids


def jiancha(shuju: dict) -> list:
    wenti = []
    shang = shuju["juan_shang"]["tiao"]
    if len(shang) != len(JUANSHANG_TIAO):
        wenti.append(f"卷上条数 {len(shang)} != {len(JUANSHANG_TIAO)}")
    if any(not t["wen"] for t in shang):
        wenti.append("卷上有空条目")
    for key in ("duan1", "duan2"):
        shan = shuju["juan_xia"][key]["shan"]
        if set(shan) != set(ERSHISI_SHAN):
            wenti.append(f"卷下 {key} 山名不全: {sorted(set(ERSHISI_SHAN) - set(shan))}")
        if len(shan) != len(ERSHISI_SHAN):
            wenti.append(f"卷下 {key} 缺山")
        if not shuju["juan_xia"][key]["waiyuan"]:
            wenti.append(f"卷下 {key} 缺外院")
    if not shuju["juan_xia"]["xulun"]:
        wenti.append("卷下缺卷首总说")
    return wenti


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--huancun", default="/tmp/classics_cache")
    huancun = Path(parser.parse_args(argv).huancun)
    huancun.mkdir(parents=True, exist_ok=True)
    shuju, oldids = goujian(huancun)
    wenti = jiancha(shuju)
    if wenti:
        print("build failed:", *wenti, sep="\n  ")
        return 1
    lu = xie_shuju("fengshui/zhaijing.json", {
        "yuanxinxi": {
            "shuming": "宅经",
            "bieming": ["黄帝宅经"],
            "menlei": "fengshui",
            "banben": "四库全书本（正文与句读底本），带标点录入本参校",
            "laiyuan": [f"https://zh.wikisource.org/wiki/{t}" for t in ZHENGWEN],
            "oldid": oldids,
            "xuke": XUKE + "另参校维基文库带标点本，异文裁定见 jiaokan。",
            "goujian_riqi": date.today().isoformat(),
            "goujianqi": "dianji.zhengli.fengshui.zhaijing",
            "jiaokan": JIAOKAN,
            "guolv_ci": JINYONG,
        },
        **shuju,
    })
    kong = sum(not v for key in ("duan1", "duan2") for v in shuju["juan_xia"][key]["shan"].values())
    print(f"wrote {lu.name}: 卷上 {len(shuju['juan_shang']['tiao'])} 条, 卷下 2 段 × {len(shuju['juan_xia']['duan1']['shan'])} 山（其中 {kong} 条原文全为断语，不收）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
