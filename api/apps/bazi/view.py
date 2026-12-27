from fastapi import APIRouter, Depends
from fastapi.exceptions import HTTPException

from dianji.jiansuo.ziwei import fu_miaowang
from dianji.yuanwen.bazi.liangtouqian import cha_ge
from apps.ops.jishu import ji, ji_duoge
from suanfa.lifa import ShengriCuowu, jiexi_shengri, nongli_miaoshu, pai_sizhu
from suanfa.mingpan import biaomian_wuxing_zhanbi, fenxi_sizhu, pai_mingpan, sizhu_tiangan_shishen
from suanfa.ziwei import pai_ziwei
from utils.access_limit import check_ip_access
from utils.llm import chat
from utils.logs import logger
from utils.prompting import build_messages
from utils.streaming import sse_response
from .prompt import FOCUS_KEYS, normalize_focus, render_user_message
from .schemas import FenxiRequest, PaipanRequest, PaipanResponse

app = APIRouter()


def paipan_jieguo(riqi_str: str, shi_nongli: bool, xingbie: str, shi_runyue: bool = False) -> dict:
    """排盘接口的返回内容：四柱、天干十神、表面五行占比、公农历描述、完整命盘与两头钳格局。"""
    chusheng = jiexi_shengri(riqi_str, shi_nongli, shi_runyue)
    sizhu = pai_sizhu(chusheng)
    return {
        "bazi": sizhu,
        "shishen": sizhu_tiangan_shishen(sizhu),
        "wuxing": biaomian_wuxing_zhanbi(sizhu),
        "new_birth": f"{chusheng.year}年{chusheng.month}月{chusheng.day}日{chusheng.hour}时",
        "old_birth": nongli_miaoshu(chusheng),
        "chart": fenxi_sizhu(sizhu, xingbie, chusheng=chusheng),
        "liangtouqian": cha_ge(sizhu[0][0], sizhu[3]),
        "ziwei": fu_miaowang(pai_ziwei(chusheng, xingbie)),
    }


@app.post("/bazi/paipan", response_model=PaipanResponse)
async def paipan(request: PaipanRequest):
    try:
        jieguo = paipan_jieguo(request.birth, request.is_lunar, request.gender.value, request.is_leap_month)
    except ShengriCuowu as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    await ji("paipan")
    return {"gender": request.gender, **jieguo}


def build_fenxi_messages(request: FenxiRequest) -> list:
    gender = request.gender.value
    ziwei = None
    if request.birth:
        try:
            chusheng = jiexi_shengri(request.birth, request.is_lunar, request.is_leap_month)
        except ShengriCuowu as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        mingpan = pai_mingpan(chusheng, gender)
        ziwei = fu_miaowang(pai_ziwei(chusheng, gender))
    else:
        mingpan = fenxi_sizhu(request.bazi, gender)
    focus = normalize_focus(request.demand)
    return build_messages("bazi", FOCUS_KEYS[focus], render_user_message(mingpan, focus, ziwei))


@app.post("/bazi/fenxi")
async def bazifenxi(request: FenxiRequest, ip_check=Depends(check_ip_access)):
    logger.info(ip_check)
    if ip_check["status"] == "limited":
        await ji("blocked")
        return ip_check
    response = await chat.ainvoke(build_fenxi_messages(request))
    await ji_duoge("xiangpi_bazi", "member_xiangpi") if ip_check.get("member") else await ji("xiangpi_bazi")
    return {
        "status": "success",
        "result": response.content
    }


@app.post("/bazi/fenxi/stream")
async def bazifenxi_stream(request: FenxiRequest, ip_check=Depends(check_ip_access)):
    logger.info(ip_check)
    if ip_check["status"] == "limited":
        await ji("blocked")
        return ip_check
    return sse_response(build_fenxi_messages(request), tag="bazi", on_done=(lambda: ji_duoge("xiangpi_bazi", "member_xiangpi")) if ip_check.get("member") else (lambda: ji("xiangpi_bazi")))
