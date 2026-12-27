"""
紫微斗数排盘：以农历生日安命身宫、十二宫、五行局、十四主星、常用辅星、生年四化与大限。

规则依《紫微斗数全书》卷二「安身命例」及安星诀：
  - 命宫：寅上起正月顺数至生月，再从该宫起子时逆数至生时；身宫从子时顺数；
  - 十二宫自命宫逆布（兄弟、夫妻、子女、财帛、疾厄、迁移、仆役、官禄、田宅、福德、父母）；
  - 宫干按五虎遁（年干起寅宫），五行局以命宫干支纳音为准：水二、木三、金四、土五、火六；
  - 紫微以局数与生日安星（借数奇逆偶顺），紫微系、天府系主星依南北斗诀顺逆布列；
  - 闰月生人依古法作次月论；大限阳男阴女顺行、阴男阳女逆行，起限岁数同局数。
"""
from datetime import date, datetime
from typing import Optional

from .jiben import qiu_nayin
from .jichu import DIZHI, TIANGAN
from .lifa import lichun_nian_ganzhi, nongli_nian, nongli_riqi

GONG_MING = ["命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄", "迁移", "交友", "官禄", "田宅", "福德", "父母"]

# 紫微系逆行、天府系顺行的偏移（相对紫微 / 天府所在宫）
ZIWEI_XI = [("紫微", 0), ("天机", -1), ("太阳", -3), ("武曲", -4), ("天同", -5), ("廉贞", -8)]
TIANFU_XI = [("天府", 0), ("太阴", 1), ("贪狼", 2), ("巨门", 3), ("天相", 4), ("天梁", 5), ("七杀", 6), ("破军", 10)]

WUXING_JU = {"水": 2, "木": 3, "金": 4, "土": 5, "火": 6}
JU_MING = {2: "水二局", 3: "木三局", 4: "金四局", 5: "土五局", 6: "火六局"}

# 安天魁天钺诀：甲戊庚牛羊，乙己鼠猴乡，丙丁猪鸡位，壬癸兔蛇藏，六辛逢马虎（前魁后钺）
KUI_YUE = {
    "甲": ("丑", "未"), "戊": ("丑", "未"), "庚": ("丑", "未"),
    "乙": ("子", "申"), "己": ("子", "申"),
    "丙": ("亥", "酉"), "丁": ("亥", "酉"),
    "辛": ("午", "寅"),
    "壬": ("卯", "巳"), "癸": ("卯", "巳"),
}
# 安禄存星诀
LUCUN = {"甲": "寅", "乙": "卯", "丙": "巳", "戊": "巳", "丁": "午", "己": "午",
         "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}
# 安火铃二星诀：寅午戌、申子辰、巳酉丑、亥卯未（前火后铃）
HUO_LING = {
    "寅": ("丑", "卯"), "午": ("丑", "卯"), "戌": ("丑", "卯"),
    "申": ("寅", "戌"), "子": ("寅", "戌"), "辰": ("寅", "戌"),
    "巳": ("卯", "戌"), "酉": ("卯", "戌"), "丑": ("卯", "戌"),
    "亥": ("酉", "戌"), "卯": ("酉", "戌"), "未": ("酉", "戌"),
}
# 安天马星诀
TIANMA = {"寅": "申", "午": "申", "戌": "申", "申": "寅", "子": "寅", "辰": "寅",
          "巳": "亥", "酉": "亥", "丑": "亥", "亥": "巳", "卯": "巳", "未": "巳"}
# 安禄权科忌四星变化诀（论生年干）：禄、权、科、忌
SIHUA = {
    "甲": ("廉贞", "破军", "武曲", "太阳"),
    "乙": ("天机", "天梁", "紫微", "太阴"),
    "丙": ("天同", "天机", "文昌", "廉贞"),
    "丁": ("太阴", "天同", "天机", "巨门"),
    "戊": ("贪狼", "太阴", "右弼", "天机"),
    "己": ("武曲", "贪狼", "天梁", "文曲"),
    "庚": ("太阳", "武曲", "太阴", "天同"),
    "辛": ("巨门", "太阳", "文曲", "文昌"),
    "壬": ("天梁", "紫微", "左辅", "武曲"),
    "癸": ("破军", "巨门", "太阴", "贪狼"),
}
# 安命主（按命宫地支）
MINGZHU = {"子": "贪狼", "丑": "巨门", "寅": "禄存", "卯": "文曲", "辰": "廉贞", "巳": "武曲",
           "午": "破军", "未": "武曲", "申": "廉贞", "酉": "文曲", "戌": "禄存", "亥": "巨门"}
# 安身主（按生年地支）
SHENZHU = {"子": "火星", "午": "火星", "丑": "天相", "未": "天相", "寅": "天梁", "申": "天梁",
           "卯": "天同", "酉": "天同", "辰": "文昌", "戌": "文昌", "巳": "天机", "亥": "天机"}

HUAS = ("禄", "权", "科", "忌")
YANG_GAN = "甲丙戊庚壬"


def _gong_gan(nian_gan: str, branch_index: int) -> str:
    """五虎遁定十二宫宫干：甲己丙寅、乙庚戊寅、丙辛庚寅、丁壬壬寅、戊癸甲寅。"""
    yin = DIZHI.index("寅")
    qishi = {"甲": 2, "己": 2, "乙": 4, "庚": 4, "丙": 6, "辛": 6, "丁": 8, "壬": 8, "戊": 0, "癸": 0}[nian_gan]
    return TIANGAN[(qishi + (branch_index - yin) % 12) % 10]


def _ziwei_index(ju: int, day: int) -> int:
    """局数与农历生日定紫微：借数使其整除局数，商数自寅宫顺数，借数奇则逆、偶则顺。"""
    yin = DIZHI.index("寅")
    jieshu = (-day) % ju
    shang = (day + jieshu) // ju
    idx = (yin + shang - 1) % 12
    return (idx - jieshu) % 12 if jieshu % 2 else (idx + jieshu) % 12


def _sihua_map(gan: str) -> dict:
    return {star: hua for hua, star in zip(HUAS, SIHUA[gan])}


def pai_ziwei(chusheng: datetime, xingbie: str, jinri: Optional[date] = None) -> dict:
    """按出生时刻与性别排紫微斗数命盘（农历生日由出生时刻换算）。"""
    jinri = jinri or date.today()
    shengri = nongli_riqi(chusheng)
    nian_gan, nian_zhi = shengri["year_ganzhi"]
    yue = shengri["month"] + 1 if shengri["is_leap"] else shengri["month"]
    yue = (yue - 1) % 12 + 1
    ri = shengri["day"]
    shi_zhi = shengri["hour_zhi"]

    yin = DIZHI.index("寅")
    shi_xu = DIZHI.index(shi_zhi)
    yue_gong = (yin + yue - 1) % 12
    ming_idx = (yue_gong - shi_xu) % 12
    shen_idx = (yue_gong + shi_xu) % 12

    ming_ganzhi = _gong_gan(nian_gan, ming_idx) + DIZHI[ming_idx]
    ju_wuxing = qiu_nayin(ming_ganzhi)[-1]
    ju = WUXING_JU[ju_wuxing]

    ziwei_idx = _ziwei_index(ju, ri)
    tianfu_idx = (4 - ziwei_idx) % 12

    stars = {}

    def put(idx: int, name: str, kind: str):
        stars.setdefault(idx % 12, []).append({"name": name, "kind": kind})

    for name, offset in ZIWEI_XI:
        put(ziwei_idx + offset, name, "main")
    for name, offset in TIANFU_XI:
        put(tianfu_idx + offset, name, "main")

    # 辅星：昌曲、左右、魁钺、禄存、羊陀、火铃、空劫、天马
    put(DIZHI.index("戌") - shi_xu, "文昌", "aux")
    put(DIZHI.index("辰") + shi_xu, "文曲", "aux")
    put(DIZHI.index("辰") + yue - 1, "左辅", "aux")
    put(DIZHI.index("戌") - (yue - 1), "右弼", "aux")
    kui, yue_star = KUI_YUE[nian_gan]
    put(DIZHI.index(kui), "天魁", "aux")
    put(DIZHI.index(yue_star), "天钺", "aux")
    lucun_idx = DIZHI.index(LUCUN[nian_gan])
    put(lucun_idx, "禄存", "aux")
    put(lucun_idx + 1, "擎羊", "aux")
    put(lucun_idx - 1, "陀罗", "aux")
    huo, ling = HUO_LING[nian_zhi]
    put(DIZHI.index(huo), "火星", "aux")
    put(DIZHI.index(ling), "铃星", "aux")
    put(DIZHI.index("亥") + shi_xu, "地劫", "aux")
    put(DIZHI.index("亥") - shi_xu, "地空", "aux")
    put(DIZHI.index(TIANMA[nian_zhi]), "天马", "aux")

    star_hua = _sihua_map(nian_gan)
    palace_names = {(ming_idx - i) % 12: name for i, name in enumerate(GONG_MING)}

    # 大限：阳男阴女顺行，阴男阳女逆行，起限岁数为局数
    yang = nian_gan in YANG_GAN
    shun = (yang and xingbie == "boy") or ((not yang) and xingbie == "girl")
    direction = 1 if shun else -1
    daxian = {}
    for k in range(12):
        idx = (ming_idx + direction * k) % 12
        daxian[idx] = {"start_age": ju + 10 * k, "end_age": ju + 10 * k + 9}

    age = nongli_nian(jinri) - shengri["year"] + 1
    current_daxian_idx = None
    if ju <= age < ju + 120:
        current_daxian_idx = (ming_idx + direction * ((age - ju) // 10)) % 12

    liunian_ganzhi = lichun_nian_ganzhi(jinri)
    liunian_idx = DIZHI.index(liunian_ganzhi[1])

    palaces = []
    for i in range(12):
        idx = (ming_idx - i) % 12
        items = stars.get(idx, [])
        main = [{"name": s["name"], "hua": star_hua.get(s["name"], "")} for s in items if s["kind"] == "main"]
        aux = [{"name": s["name"], "hua": star_hua.get(s["name"], "")} for s in items if s["kind"] == "aux"]
        duigong = (idx + 6) % 12
        jie = [] if main else [s["name"] for s in stars.get(duigong, []) if s["kind"] == "main"]
        palaces.append({
            "name": palace_names[idx],
            "branch": DIZHI[idx],
            "gan": _gong_gan(nian_gan, idx),
            "ganzhi": _gong_gan(nian_gan, idx) + DIZHI[idx],
            "is_ming": idx == ming_idx,
            "is_shen": idx == shen_idx,
            "main_stars": main,
            "aux_stars": aux,
            "borrow": {"palace": palace_names[duigong], "branch": DIZHI[duigong], "stars": jie},
            "daxian": dict(daxian[idx], current=idx == current_daxian_idx),
        })

    current_daxian = next((p for p in palaces if p["daxian"]["current"]), None)
    liunian_palace = next(p for p in palaces if p["branch"] == liunian_ganzhi[1])
    liunian_sihua = _sihua_map(liunian_ganzhi[0])

    return {
        "nongli_birth": shengri["miaoshu"],
        "year_ganzhi": shengri["year_ganzhi"],
        "gender": "男" if xingbie == "boy" else "女",
        "wuxing_ju": JU_MING[ju],
        "ju": ju,
        "qiyun_age": ju,
        "ming_gong": {"branch": DIZHI[ming_idx], "ganzhi": ming_ganzhi},
        "shen_gong": {
            "palace": palace_names[shen_idx],
            "branch": DIZHI[shen_idx],
            "ganzhi": _gong_gan(nian_gan, shen_idx) + DIZHI[shen_idx],
        },
        "ming_zhu": MINGZHU[DIZHI[ming_idx]],
        "shen_zhu": SHENZHU[nian_zhi],
        "sihua": _sihua_map(nian_gan),
        "age": age,
        "current_daxian": None if current_daxian is None else {
            "palace": current_daxian["name"],
            "branch": current_daxian["branch"],
            "start_age": current_daxian["daxian"]["start_age"],
            "end_age": current_daxian["daxian"]["end_age"],
        },
        "liunian": {
            "year": nongli_nian(jinri),
            "ganzhi": liunian_ganzhi,
            "palace": liunian_palace["name"],
            "branch": liunian_palace["branch"],
            "main_stars": [s["name"] for s in liunian_palace["main_stars"]],
            "borrow_stars": liunian_palace["borrow"]["stars"],
            "sihua": liunian_sihua,
        },
        "palaces": palaces,
    }
