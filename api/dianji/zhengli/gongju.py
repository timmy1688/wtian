"""
典籍整理层（dianji/zhengli）的公共工具：维基文库抓取（记录固定版本 oldid）、繁转简、wikitext 清洗、分句摘取、写数据文件。

只在维护数据时运行（需要 opencc-python-reimplemented），线上不依赖本包。
"""
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from opencc import OpenCC

WIKI_API = "https://zh.wikisource.org/w/api.php"
USER_AGENT = "wtian-classics-builder/1.0 (https://github.com/timmy1688/wtian)"
DATA_DIR = Path(__file__).resolve().parents[1] / "shuju"
QINGQIU_JIANGE = 1.0
XUKE = "古籍原文属公有领域；录入文本取自维基文库（CC BY-SA 4.0），已繁转简并截取。"

CUOZI_JIAOZHENG = {"逄": "逢", "郤": "却", "倣": "仿", "囍": "喜", "豋": "登", "隹": "佳", "祇": "只", "籐": "藤", "縢": "藤"}
# A clause containing any of these ends the excerpt: the app must not relay fatalistic verdicts
JINYONG_CI = [
    "夭", "寿", "必死", "早死", "死于", "善终", "男命", "女命", "不忠", "残疾", "瞽", "目疾", "疾病", "病凶", "僧道", "孤", "贫", "贱", "下格",
    "盗贼", "嫖", "赌", "破家", "克妻", "克夫", "刑妻", "刑夫", "无子", "不肖", "娼", "妓", "狱", "凶厄",
    "女必", "女则",
]
FENJU = re.compile(r"[^，。；：！？、]+[，。；：！？、]?")

zhuanhuan = OpenCC("t2s")


def zhua_wikitext(biaoti: str, huancun: Path) -> tuple:
    """
    抓取维基文库页面源码并缓存到 huancun。返回 (wikitext, oldid)，
    oldid 是本次抓到的固定版本号，写入数据元信息便于日后对照。
    """
    wenjian = huancun / (urllib.parse.quote(biaoti, safe="") + ".json")
    payload = None
    if wenjian.exists():
        payload = json.loads(wenjian.read_text(encoding="utf-8"))
        if "parse" in payload and payload["parse"].get("revid") is None:
            # 旧缓存只存了源码，补查版本号，不改正文
            query = urllib.parse.urlencode({
                "action": "query", "titles": biaoti, "prop": "revisions", "rvprop": "ids",
                "format": "json", "formatversion": 2,
            })
            request = urllib.request.Request(f"{WIKI_API}?{query}", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                cha = json.loads(response.read())
            try:
                payload["parse"]["revid"] = cha["query"]["pages"][0]["revisions"][0]["revid"]
                wenjian.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            except (KeyError, IndexError):
                pass
            time.sleep(QINGQIU_JIANGE)
    if payload is None:
        query = urllib.parse.urlencode({
            "action": "parse", "page": biaoti, "prop": "wikitext|revid", "format": "json", "formatversion": 2,
        })
        request = urllib.request.Request(f"{WIKI_API}?{query}", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=30) as response:
            wenjian.write_bytes(response.read())
        time.sleep(QINGQIU_JIANGE)
        payload = json.loads(wenjian.read_text(encoding="utf-8"))
    if "parse" not in payload:
        raise RuntimeError(f"wikisource returned no content for {biaoti}: {payload.get('error')}")
    return payload["parse"]["wikitext"], payload["parse"].get("revid")


def guifan(wen: str) -> str:
    """繁转简、校正录入错字、去空白。"""
    wen = zhuanhuan.convert(wen)
    for cuo, zheng in CUOZI_JIAOZHENG.items():
        wen = wen.replace(cuo, zheng)
    return re.sub(r"\s+", "", wen)


def qu_biaoji(wen: str) -> str:
    """去掉 wiki 表格、模板与 HTML 标签。"""
    wen = re.sub(r"\{\|.*?\|\}", "", wen, flags=re.S)
    wen = re.sub(r"\{\{color\|[^|]+\|", "", wen)
    wen = wen.replace("{{+|", "")
    wen = re.sub(r"\{\{[^{}]*\}\}", "", wen)
    wen = wen.replace("}}", "").replace("{{", "")
    wen = re.sub(r"<[^>]+>", "", wen)
    return wen


def zhaiqu(wen: str, shangxian: int, jiezhi_ci=None) -> tuple:
    """
    按分句摘取：遇到含截止词的分句或超过上限即停止。
    :return: (摘取的文字, 是否被截断)
    """
    jiezhi_ci = JINYONG_CI if jiezhi_ci is None else jiezhi_ci
    baoliu = ""
    for fenju in FENJU.findall(wen):
        if any(ci in fenju for ci in jiezhi_ci) or len(baoliu) + len(fenju) > shangxian:
            return baoliu.rstrip("，、；：") + ("……" if baoliu else ""), True
        baoliu += fenju
    return baoliu, False


def shanqu(wen: str, jinyong_ci: list) -> tuple:
    """删去含禁用词的分句，连续删去处合为一个「……」；用于流程图式、题解式的原文。"""
    baoliu, shanguo, gang_shan = [], False, False
    for fenju in FENJU.findall(wen):
        if any(ci in fenju for ci in jinyong_ci):
            shanguo = True
            if not gang_shan:
                baoliu.append("……")
            gang_shan = True
            continue
        baoliu.append(fenju)
        gang_shan = False
    jieguo = "".join(baoliu).strip("，、；：")
    jieguo = re.sub(r"[，、；：]……", "……", jieguo)
    if jieguo == "……":
        jieguo = ""
    return jieguo, shanguo


def qu_sha256(shuju: dict) -> str:
    """数据集（不含 yuanxinxi）的规范化摘要，用来发现误改或未记录的变动。"""
    zhengwen = {k: v for k, v in shuju.items() if k != "yuanxinxi"}
    coded = json.dumps(zhengwen, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(coded.encode("utf-8")).hexdigest()


def xie_shuju(relpath: str, shuju: dict) -> Path:
    """写数据到 dianji/shuju/<relpath>，并在 yuanxinxi 里记录内容摘要。"""
    shuju["yuanxinxi"]["sha256"] = qu_sha256(shuju)
    lujing = DATA_DIR / relpath
    lujing.parent.mkdir(parents=True, exist_ok=True)
    lujing.write_text(json.dumps(shuju, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return lujing


# 句读书里常见、但繁转简会归并的异体字，比对底本时先统一
YITI = {"隂": "阴", "𤣥": "玄", "㝠": "冥", "㬉": "暖", "徳": "德", "髙": "高", "宻": "密", "夘": "卯",
        "夀": "寿", "逺": "远", "戸": "户", "毎": "每", "䕶": "护", "徴": "征", "兌": "兑", "兊": "兑",
        "穏": "稳", "鬬": "斗", "鬭": "斗", "脇": "胁", "㕔": "厅", "㓜": "幼", "厰": "厂", "廏": "厩",
        "浄": "净", "増": "增", "藂": "丛", "寳": "宝", "懐": "怀", "賔": "宾", "虵": "蛇", "㑹": "会",
        "擧": "举", "峯": "峰", "巖": "岩", "羣": "群", "裡": "里", "㝷": "寻", "甞": "尝", "嵗": "岁"}
BAODIAN = "，。；：！？、《》"


def _bijiao_wen(wen: str) -> str:
    wen = zhuanhuan.convert(wen)
    for k, v in YITI.items():
        wen = wen.replace(k, v)
    return re.sub(r"[^\u4e00-\u9fff\u3400-\u4dbf]", "", wen)


def chu_biaodian(diben: str, cankao: str) -> tuple:
    """
    给不标点的底本（如四库本）配上句读：参考带标点的录入本，按字对齐后把标点移到对应字后。
    :return: (配好标点的文本, 对不齐的差异列表)
    """
    import difflib
    a, b = _bijiao_wen(diben), _bijiao_wen(cankao)
    # 记录底本每个「可比较字」在原文中的位置
    weizhi, n = [], 0
    for ch in diben:
        if _bijiao_wen(ch):
            weizhi.append(n)
        n += 1
    # 参考本：每个可比较字后面的标点
    huo = ""
    for j, ch in enumerate(cankao):
        if _bijiao_wen(ch):
            k = j + 1
            while k < len(cankao) and cankao[k] in " \n\u3000":
                k += 1
            biaodian = ""
            while k < len(cankao) and cankao[k] in BAODIAN:
                biaodian += cankao[k]
                k += 1
            huo += ch + biaodian
    # 逐字对应：用 difflib 在 a 与 b 上对位
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    pai = [None] * len(a)
    chayi = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                pai[i] = j
        else:
            chayi.append((a[i1:i2], b[j1:j2], a[max(0, i1 - 4):i2 + 4]))
    # 用参考本 huo 里的字+标点（按可比较字序）
    # huo 拆成 [(字, 标点)]
    dui = []
    for ch in huo:
        if _bijiao_wen(ch):
            dui.append([ch, ""])
        elif dui:
            dui[-1][1] += ch
    # 若参考本多出的标点（如替换后），按对齐填回
    shuchu, shang = [], None
    for i in range(len(a)):
        shuchu.append(diben[weizhi[i]] if i < len(weizhi) else "")
        bd = ""
        if pai[i] is not None and pai[i] < len(dui):
            bd = dui[pai[i]][1]
        elif i > 0 and pai[i - 1] is not None and pai[i - 1] + 1 < len(dui):
            # 底本多出的字：不带标点
            bd = ""
        shuchu.append(bd)
    # 句末与其它未被覆盖的原文字符（如底本里的说明文字）直接按原序拼接不现实，这里只服务纯正文
    return "".join(shuchu), chayi
