"""
广告公开接口：
- GET  /ads/{slot}        取当前展示的广告（记一次展示）
- POST /ads/{slot}/click  记一次点击
后台管理接口在 apps/admin/view.py。
"""
from fastapi import APIRouter
from fastapi.responses import Response

from apps.ads.guanggao import ji_dianji, qu_gongkai
from apps.ops.jishu import ji

app = APIRouter(prefix="/ads")


@app.get("/{slot}")
async def get_ad(slot: str):
    ad = qu_gongkai(slot)
    if ad is None:
        return {"status": "none", "ad": None}
    await ji("ad_show")
    return {"status": "success", "ad": ad}


@app.post("/{slot}/click", status_code=204)
async def click_ad(slot: str):
    if ji_dianji(slot):
        await ji("ad_click")
    return Response(status_code=204)
