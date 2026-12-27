"""
整理《紫微斗数全书》数据 → dianji/shuju/ziwei/ziwei_doushu.json（离线维护用）。

底本：维基文库《紫微斗數全書》卷一、卷二、卷三（清刻本录入本，繁简混杂，原书卷四卷五未录入）。
收录范围（只做资料与检索，不做紫微排盘）：
  - xingyao：诸星问答论（各星性情、所主）＋ 卷三「诸星同垣」庙旺表与格局诀；
  - gong：卷二「十二宫论」各宫所见的星曜宜忌；
  - geju：卷一「定富局」「定贵局」「定杂局」；
  - anxing：卷二「安身命例」及各安星诀原文（技术规则，不含断语）。
不收：卷二 OCR 排盘表（<nowiki> 区块，字迹错乱）、女命骨髓赋、定富贵贫贱十等论及失陷贫贱论等纯评断篇章。
处理：繁转简（乾、徵不简化）、统一异体与录入错字（贪狠→贪狼、廉真→廉贞等）；
   每段逐句删去含宿命断语（夭寿、疾病、贫贱、孤克、淫贱、僧道、刑狱等）与男女命吉凶诀、限运吉凶诀的小句，
   连续删去处合为「……」；整条删空的不收。

    cd api && python -m dianji.zhengli ziwei.ziwei_doushu [--huancun /tmp/classics_cache]
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

from dianji.zhengli.gongju import XUKE, shanqu, xie_shuju, zhuanhuan, zhua_wikitext

ZHU_TI = ["紫微斗數全書/卷一", "紫微斗數全書/卷二", "紫微斗數全書/卷三"]

# 底本异体 / 录入错字
FIXES = {"贪狠": "贪狼", "廉真": "廉贞", "廉貞": "廉贞", "陀羅": "陀罗", "鈴星": "铃星",
         "斗數": "斗数", "祿存": "禄存", "天鉞": "天钺",
         # 录入错字（据《六十花甲子纳音歌》通行本校正）
         "甲戊乙亥": "甲戌乙亥", "戊戌已亥": "戊戌己亥", "剑峰金": "剑锋金", "桑拓木": "桑柘木"}
# 常见繁简归并不稳的字，先占位保护
PROTECT = {"乾": "\ue100", "徵": "\ue101", "巳": "\ue102"}

# 宿命断语与评断类词：含这些小句整句删去（以「……」标示）
JINYONG_ZIWEI = [
    # 通用（同 gongju.JINYONG_CI）：夭寿、疾病、克妻克夫、贫贱、僧道、下格、盗贼、娼妓、刑狱等
    "夭", "寿", "殀", "必死", "早死", "死于", "善终", "残疾", "瞽", "目疾", "疾病", "病凶", "僧道", "僧",
    "下格", "盗贼", "嫖", "赌", "破家", "克妻", "克夫", "刑妻", "刑夫", "无子", "不肖", "娼", "妓", "狱", "凶厄",
    "女必", "女则", "孤", "贫", "贱",
    # 紫微斗数特有
    "女命", "男命", "女人", "为妾", "婢", "淫", "风尘", "空门", "和尚", "夭折", "短命", "克害", "克子", "克父",
    "克母", "克夫", "克妻", "刑克", "刑伤", "刑杖", "刑囚", "牢", "囚", "杖", "流放", "劳碌", "奔波", "辛苦",
    "寒儒", "下贱", "贫寒", "孤寡", "寡", "死", "亡", "祸", "灾", "凶", "厄", "败", "破败", "横破", "横死",
    "残废", "疯", "癫", "痴", "瞎", "聋", "哑", "跛", "破财", "病", "吊", "丧", "哭", "虚耗", "是非",
]
# 庙旺表与安星诀等技术文字用较松的过滤（不收含上述断语的句子）
JI_CI = ["女命", "男命", "僧道", "夭", "寿", "死", "贫", "贱", "淫", "娼", "刑", "孤", "灾", "祸", "病"]

# 诸星问答论里以小标题定位的星名（原题 → 展示名）
DA_YUE = re.compile(r"^====\s*問?问?(.+?)所主.*?====\s*$")
# 卷三同垣节头行，如「紫微 庙丑未午 旺寅申卯酉巳亥 平子 无陷」
TONGYUAN_TOU = re.compile(r"^([\u4e00-\u9fff]{2,3})\s+(庙|旺|地|陷|平|利|无)")
# 卷二十二宫各节里以星名起头的段落
XING_MING = ["紫微", "天机", "太阳", "武曲", "天同", "廉贞", "天府", "太阴", "贪狼", "巨门", "天相",
             "天梁", "七杀", "破军", "文昌", "文曲", "左辅", "右弼", "禄存", "天马", "擎羊", "陀罗",
             "火星", "铃星", "天空", "地劫", "天伤", "天使", "天刑", "天姚", "天哭", "天虚", "天魁",
             "天钺", "魁钺", "化禄", "化权", "化科", "化忌", "岁君", "斗君"]
GONG_MING = ["命宫", "兄弟", "妻妾", "子女", "财帛", "疾厄", "迁移", "奴仆", "官禄", "田宅", "福德", "父母"]
GONG_BIAO = {"命宫": "命宫", "兄弟": "兄弟宫", "妻妾": "夫妻宫", "子女": "子女宫", "财帛": "财帛宫",
             "疾厄": "疾厄宫", "迁移": "迁移宫", "奴仆": "交友宫", "官禄": "官禄宫", "田宅": "田宅宫",
             "福德": "福德宫", "父母": "父母宫"}
GEJU_KE = ["定富局", "定贵局", "定杂局"]
ZUI_GAO = 420  # 单条星曜/宫位文字上限


def guifan(wen: str) -> str:
    wen = wen.replace("乾", PROTECT["乾"]).replace("徵", PROTECT["徵"])
    wen = zhuanhuan.convert(wen)
    for k in PROTECT:
        if k != "巳":
            wen = wen.replace(PROTECT[k], k)
    for a, b in FIXES.items():
        wen = wen.replace(a, b)
    wen = wen.replace("於", "于").replace("歳", "岁").replace("钺", "钺")
    return re.sub(r"\s+", "", wen)


def qu_cu(wen: str) -> str:
    """去 wiki 标记（保留正文）；<nowiki> 区块整块丢弃（卷二 OCR 排盘表）。"""
    wen = re.sub(r"<nowiki>.*?</nowiki>", "", wen, flags=re.S)
    wen = wen.replace("<poem>", "\n<poem>\n").replace("</poem>", "\n</poem>\n")
    wen = re.sub(r"<[^>]+>", lambda m: m.group(0) if m.group(0) in ("<poem>", "</poem>") else "", wen)
    wen = re.sub(r"\{\{[^{}]*\}\}", "", wen)
    wen = wen.replace("'''", "").replace("''", "")
    return wen


def qu_jie(wikitext: str, ceng: int = 3) -> dict:
    """按指定级标题拆节（保留原文顺序）。返回 {标题: 正文}，标题去空格。"""
    biaoji = "=" * ceng
    zheng = wikitext.split("<onlyinclude>", 1)[-1].split("</onlyinclude>", 1)[0]
    pattern = re.compile(rf"^{biaoji}\s*([^=\n]+?)\s*{biaoji}\s*$", re.M)
    hits = list(pattern.finditer(zheng))
    res = {}
    for i, h in enumerate(hits):
        jiewei = hits[i + 1].start() if i + 1 < len(hits) else len(zheng)
        res[h.group(1).strip()] = zheng[h.end():jiewei]
    return res


def qu_si_ji(wikitext: str) -> dict:
    """诸星问答论的四级小标题：按 ==== 拆。"""
    biaoji = "===="
    zheng = wikitext.split("<onlyinclude>", 1)[-1].split("</onlyinclude>", 1)[0]
    pattern = re.compile(rf"^{biaoji}\s*([^=\n]+?)\s*{biaoji}\s*$", re.M)
    hits = list(pattern.finditer(zheng))
    res = {}
    for i, h in enumerate(hits):
        jiewei = hits[i + 1].start() if i + 1 < len(hits) else len(zheng)
        res[h.group(1).strip()] = zheng[h.end():jiewei]
    return res


def shan_duan(wen: str, jinyong: list, shangxian: int = ZUI_GAO) -> str:
    """按句过滤并截断：含宿命断语的小句删去，剩余部分合为一段，超过上限时截到最后一个句号。"""
    jieguo, _ = shanqu(wen, jinyong)
    jieguo = jieguo.replace("……。", "……").strip("，、；：")
    if not jieguo or not any(ch not in "……。，、；：" for ch in jieguo):
        return ""
    if len(jieguo) > shangxian:
        kou = jieguo.rfind("。", 0, shangxian)
        jieguo = jieguo[: kou + 1] if kou > shangxian // 2 else jieguo[:shangxian].rstrip("，、；：") + "……"
    if not jieguo.endswith(("。", "！", "？", "…")):
        jieguo += "。"
    return jieguo


def xingyao_cong_wenda(wikitext: str) -> dict:
    """卷一《诸星问答论》：每个小标题一问，取「答曰」「希夷先生曰」「玉蟾先生曰」正文，不收歌诀。"""
    biaoti_list = list(qu_si_ji(wikitext).items())
    jieguo = {}
    for biaoti, neirong in biaoti_list:
        if "流年昌曲" in biaoti or "流年昌曲" in biaoti:
            continue
        biaoti_h = guifan(biaoti)
        ming = re.sub(r"^问", "", biaoti_h)
        ming = re.sub(r"星?(所主若何|所主如何|所主为何)", "", ming).strip("？? ")
        ming = ming.replace("廉贞", "廉贞")
        if not ming:
            continue
        neirong = qu_cu(neirong)
        # 「歌曰」之后是韵文歌诀，不收
        neirong = neirong.split("歌曰")[0]
        duanluo = []
        for d in neirong.split("\n"):
            d = d.strip()
            if d and d != "歌曰":
                duanluo.append(guifan(d))
        wen = shan_duan("".join(duanluo), JINYONG_ZIWEI)
        if wen:
            jieguo[ming] = wen
    return jieguo


def xingyao_cong_tongyuan(wikitext: str) -> dict:
    """卷三《论诸星同垣……》：每星一行「庙旺」表头，随后诗诀；取庙旺与过滤后的诀。"""
    zheng = wikitext.split("<onlyinclude>", 1)[-1].split("</onlyinclude>", 1)[0]
    zheng = qu_cu(zheng)
    jieguo = {}
    dangqian, miaowang, ju = None, {}, []

    def shou():
        nonlocal dangqian, miaowang, ju
        if dangqian:
            jieguo[dangqian] = {"miaowang": miaowang, "jue": ju}
        dangqian, miaowang, ju = None, {}, []

    for hang in zheng.split("\n"):
        h = hang.strip()
        if not h or h.startswith("===") or h in ("<poem>", "</poem>"):
            continue
        tou = TONGYUAN_TOU.match(h)
        if tou and " " in h and "居" not in h[:6]:
            shou()
            dangqian = tou.group(1)
            for g in re.finditer(r"(无失陷|无陷|庙|旺|地|陷|平|利)\s*([\u4e00-\u9fff]+)", h[len(dangqian):]):
                key = {"无失陷": "无陷"}.get(g.group(1), g.group(1))
                zhi = g.group(2)
                if key == "无陷" and zhi in ("失陷",):
                    zhi = ""
                if key == "无陷":
                    miaowang["陷"] = []
                elif zhi:
                    miaowang[key] = list(zhi)
            continue
        if dangqian and not h.startswith("女命"):
            ju.append(h)
    shou()
    res = {}
    for ming, v in jieguo.items():
        ming = FIXES.get(ming, ming)
        ju = [shan_duan(guifan(x), JINYONG_ZIWEI, 160) for x in v["jue"]]
        ju = [x for x in ju if x]
        if ju:
            v["jue"] = ju
            res[ming] = v
    return res


def gong_cong_juaner(wikitext: str) -> dict:
    """
    卷二十二宫论。结构分两种：
    a) 命宫：每星一段散文正文，随后「入男命/女命/限吉凶诀」诗诀与庙旺诗行，二者都在 <poem> 内或由「吉凶诀」起头，不收。
    b) 其余十一宫：<poem> 内按星名起头逐行列星曜入该宫宜忌；不入 poem 的是凡例。
    星名起头行即新星段落，直到下一个星名或吉凶诀。
    """
    zheng = qu_cu(wikitext.split("<onlyinclude>", 1)[-1].split("</onlyinclude>", 1)[0])
    jie = {}
    pattern = re.compile(r"^===\s*([一二三四五六七八九十]+)\s*([\u4e00-\u9fff]+?)\s*===\s*$", re.M)
    hits = list(pattern.finditer(zheng))
    for i, h in enumerate(hits):
        jiewei = hits[i + 1].start() if i + 1 < len(hits) else len(zheng)
        jie[h.group(2).strip()] = zheng[h.end():jiewei]

    res = {}
    for gongming, neirong in jie.items():
        if gongming not in GONG_MING:
            continue
        shu = {}
        dangqian, daan = None, []

        def cun():
            nonlocal dangqian, daan
            if dangqian is not None:
                v = shan_duan("".join(guifan(x) for x in daan), JINYONG_ZIWEI, 150)
                if v:
                    shu[dangqian] = v
            dangqian, daan = None, []

        minggong = gongming == "命宫"
        in_poem = False
        for h0 in neirong.split("\n"):
            h = h0.strip()
            if not h:
                continue
            if h == "<poem>":
                in_poem = True
                continue
            if h == "</poem>":
                in_poem = False
                continue
            if in_poem and minggong:
                continue
            if "吉凶诀" in h:
                cun()
                continue
            m = re.match(rf"^({'|'.join(XING_MING)})", h)
            if m and not re.match(rf"^({'|'.join(XING_MING)})入", h):
                cun()
                dangqian = m.group(1)
                daan = [h]
                continue
            if dangqian is not None:
                daan.append(h)
        cun()
        if shu:
            res[gongming] = {"ming": GONG_BIAO.get(gongming, gongming), "xiang": shu}
    return res


def geju_cong_juan1(wikitext: str) -> list:
    """卷一 定富局 / 定贵局 / 定杂局：每行「格局名 说明」。"""
    jie = qu_jie(wikitext, 3)
    res = []
    for ke in GEJU_KE:
        neirong = jie.get(ke)
        if not neirong:
            continue
        for h in qu_cu(neirong).split("\n"):
            h = h.strip()
            if not h:
                continue
            pipei = re.match(r"^([\u4e00-\u9fff]{2,8}?)\s+(.+)$", h)
            if not pipei:
                continue
            ming, shuoming = guifan(pipei.group(1)), guifan(pipei.group(2))
            shuoming = shan_duan(shuoming, JINYONG_ZIWEI, 120)
            if shuoming:
                res.append({"ke": ke.replace("定", "").replace("局", ""), "ming": ming, "shuoming": shuoming})
    return res


def anxing_cong_juaner(wikitext: str) -> list:
    """卷二「安身命例」及各安星诀（技术规则）。粗体小标题与独立成行的短标题（安/论/定/起开头）切段。"""
    zheng = wikitext.split("<onlyinclude>", 1)[-1].split("</onlyinclude>", 1)[0]
    jie = qu_jie(zheng, 3)
    zhengwen = jie.get("安身命例", "")
    zhengwen = re.sub(r"<nowiki>.*?</nowiki>", "", zhengwen, flags=re.S)
    # 粗体标题单独成段
    zhengwen = re.sub(r"'\'\'([^']{1,40})'\'\'", r"\n@@\1\n", zhengwen)
    zhengwen = qu_cu(zhengwen)
    duan, biaoti = [], ""
    for hang in zhengwen.split("\n"):
        h = hang.strip()
        if not h or h in ("<poem>", "</poem>"):
            continue
        if h.startswith("@@"):
            biaoti = h[2:].strip()
            continue
        if h.startswith("论本生") or h.startswith("论流"):
            # 附注条件（如「论本生时」「论本生年支」），不算独立条目；跟在前一标题后的附在标题里
            if biaoti:
                biaoti = re.sub(r"\s+论.*$", "", biaoti)
            continue
        if len(h) <= 22 and re.match(r"^(安|论|定|起)[\u4e00-\u9fff]+(诀|例|歌|主|法)?( .+)?$", h) and not h.endswith(("。", "，", "；")):
            biaoti = re.sub(r"\s+论(本生|流).*$", "", h)
            continue
        if biaoti and " 论本生" in biaoti:
            # 行尾附注条件已过，去掉
            pass
        wen = guifan(h)
        wen = shan_duan(wen, JI_CI, 320)
        if wen:
            duan.append({"biaoti": biaoti, "wen": wen})
    return duan


def goujian(huancun: Path) -> tuple:
    wen, oldids = {}, {}
    for t in ZHU_TI:
        wikitext, oldid = zhua_wikitext(t, huancun)
        wen[t] = wikitext
        oldids[t] = oldid

    j1, j2, j3 = wen["紫微斗數全書/卷一"], wen["紫微斗數全書/卷二"], wen["紫微斗數全書/卷三"]
    wenda = xingyao_cong_wenda(j1)
    tongyuan = xingyao_cong_tongyuan(j3)
    # 星名归一：问答标题里的星名（去掉问号后的名）与同垣节标题对齐
    xingyao = {}
    for ming, wen_ in wenda.items():
        xingyao[ming] = {"wen": wen_}
    BIE_MING = {"火": "火星", "铃": "铃星", "天哭天虚二": "天哭天虚"}
    for ming, v in tongyuan.items():
        ming = BIE_MING.get(ming, ming)
        xingyao.setdefault(ming, {})
        xingyao[ming]["miaowang"] = v["miaowang"]
        xingyao[ming]["jue"] = v["jue"]
    gong = gong_cong_juaner(j2)
    geju = geju_cong_juan1(j1)
    anxing = anxing_cong_juaner(j2)
    return {"xingyao": xingyao, "gong": gong, "geju": geju, "anxing": anxing}, oldids


def jiancha(shuju: dict) -> list:
    wenti = []
    if len(shuju["xingyao"]) < 20:
        wenti.append(f"星曜条数过少：{len(shuju['xingyao'])}")
    for ming in ("紫微", "天府", "太阳", "太阴", "贪狼", "七杀"):
        if ming not in shuju["xingyao"] or "miaowang" not in shuju["xingyao"][ming]:
            wenti.append(f"缺主星庙旺或问答：{ming}")
    if len(shuju["gong"]) != 12:
        wenti.append(f"十二宫不全：{sorted(set(GONG_MING) - set(shuju['gong']))}")
    if not shuju["geju"]:
        wenti.append("无格局")
    if sum(len(d["wen"]) for d in shuju["anxing"]) < 800:
        wenti.append("安星诀过短")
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
    xie_shuju("ziwei/ziwei_doushu.json", {
        "yuanxinxi": {
            "shuming": "紫微斗数全书",
            "bieming": ["紫微斗数"],
            "menlei": "ziwei",
            "banben": "维基文库清刻本录入本卷一至卷三（繁简混杂，已统一为简体）",
            "laiyuan": [f"https://zh.wikisource.org/wiki/{t}" for t in ZHU_TI],
            "oldid": oldids,
            "xuke": XUKE + "已统一繁简、校正录入错字，删去宿命断语，不收卷二 OCR 排盘表。",
            "goujian_riqi": date.today().isoformat(),
            "goujianqi": "dianji.zhengli.ziwei.ziwei_doushu",
            "guolv_ci": JINYONG_ZIWEI,
        },
        **shuju,
    })
    print(f"写入 ziwei_doushu.json：星曜 {len(shuju['xingyao'])}，十二宫 {len(shuju['gong'])}，"
          f"格局 {len(shuju['geju'])}，安星诀 {len(shuju['anxing'])} 段")
    return 0


if __name__ == "__main__":
    sys.exit(main())
