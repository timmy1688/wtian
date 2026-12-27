"""
典籍整理层（dianji/zhengli）：把公版古籍原文整理成 dianji/shuju 下的纯数据（离线维护用，需 opencc、会联网抓维基文库并缓存）。

顺序：先按 dianji/zhengli/<门类>/<书名>.py 整理出 dianji/shuju/<门类>/<书名>.json，
再据此写运行时读取与检索的 dianji/yuanwen/<门类>/<书名>.py 与 dianji/jiansuo/<门类>.py。
yuanwen 只读整理后的数据，不碰原文抓取与清洗。

    cd api && python -m dianji.zhengli [书目 ...] [--huancun DIR]
"""
