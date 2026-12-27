"""
风水典籍检索：按阴宅 / 阳宅主题与二十四山确定性地取原文（不用向量检索）。

阴宅《葬书》：按主题（生气、藏风得水、形势、五不葬、四势龙虎、水口、穴土、三吉六凶等）取对应段落；
阳宅《宅经》：卷上按主题（总论、二十四路、福德刑祸、五虚五实、修造、月生气等），卷下按二十四山取条目。
"""
from dianji.yuanwen.fengshui import zangshu, zhaijing

# 自然语言主题 → 检索键
YINZHAI_ZHUTI = {
    "生气": "shengqi", "藏风得水": "cangfeng", "风水": "cangfeng", "形势": "xingshi", "龙势": "xingshi",
    "五不葬": "wubuzang", "童断石过独": "wubuzang", "青龙白虎": "longhu", "四势": "longhu", "龙虎": "longhu",
    "水口": "shuishikou", "过水": "shuishikou", "土质": "xue", "穴土": "xue", "三吉六凶": "sanjixiong",
    "六凶": "sanjixiong", "四势八方": "sishi", "择特": "shunxu", "支垅": "shunxu",
}
YANGZHAI_ZHUTI = {
    "总论": "zonglun", "二十四路": "ershisilu", "龙门": "longtou", "福德": "fudezhi", "修造": "xiuzao",
    "刑祸": "xinghuo", "五虚五实": "wuxu", "五虚": "wuxu", "五实": "wuxu", "形法": "jiajing",
    "月生气": "yueqi", "生气死气": "yueqi",
}


def zha_yinzai_zhuti(zhuti: str) -> dict:
    """阴宅按主题取《葬书》原文。zhuti 可为中文主题名或检索键。"""
    jian = YINZHAI_ZHUTI.get(zhuti, zhuti)
    jieguo = zangshu.cha_zhuti(jian)
    if jieguo is None:
        raise KeyError(f"未知阴宅主题：{zhuti}（可选：{sorted(YINZHAI_ZHUTI)}）")
    return jieguo


def zha_yangzhai_zhuti(zhuti: str) -> dict:
    """阳宅按主题取《宅经》卷上原文，同时附卷下卷首总说。"""
    jian = YANGZHAI_ZHUTI.get(zhuti, zhuti)
    jieguo = zhaijing.cha_shang(jian)
    if jieguo is None:
        raise KeyError(f"未知阳宅主题：{zhuti}（可选：{sorted(YANGZHAI_ZHUTI)}）")
    return jieguo


def zha_yangzhai_shan(shan: str, duan: int = 1) -> dict:
    """阳宅按二十四山取《宅经》卷下条目（duan=1 前段、2 后段）。"""
    jieguo = zhaijing.cha_shan(shan, duan)
    if jieguo is None:
        raise KeyError(f"未知山向：{shan}")
    return jieguo


def fengshui_jiansuo(men: str, jian: str) -> list:
    """
    统一入口，给提示词或页面取原文。
    :param men: "yin" 阴宅 / "yang" 阳宅
    :param jian: 主题名，或阳宅时可为二十四山名（配合 men="yang" 直接取山条）
    :return: [{"chuchu": 出处, "wen": 原文}]
    """
    if men == "yin":
        jg = zha_yinzai_zhuti(jian)
        return [{"chuchu": d["chuchu"], "wen": d["wen"]} for d in jg["duan"]]
    if men == "yang":
        if jian in zhaijing.ERSHISI_SHAN or jian in zhaijing.BIEMING:
            d1 = zhaijing.cha_shan(jian, 1)
            d2 = zhaijing.cha_shan(jian, 2)
            return [{"chuchu": x["chuchu"], "wen": x["wen"]} for x in (d1, d2) if x and x["wen"]]
        jg = zha_yangzhai_zhuti(jian)
        return [{"chuchu": jg["chuchu"], "wen": jg["wen"]}]
    raise ValueError(f"未知门类：{men}")
