"""
书籍整理统一入口：按书名运行对应的整理脚本，把原文处理成 dianji/shuju 下的数据文件。

    cd api && python -m dianji.zhengli                       # 整理全部已收录书籍
    cd api && python -m dianji.zhengli fengshui.zhaijing     # 只整理一本
    cd api && python -m dianji.zhengli --huancun DIR         # 指定维基文库页面缓存目录

每本书一个模块 dianji/zhengli/<门类>/<书名>.py（见 SHUMU），整理产物 dianji/shuju/<门类>/<书名>.json，
两处同名同路径；运行时读取在 dianji/yuanwen/<门类>/<书名>.py，检索在 dianji/jiansuo/<门类>.py。
只在维护数据时运行，线上不依赖本包（需要 opencc-python-reimplemented）。
"""
import argparse
import importlib

SHUMU = {
    "bazi.ditiansui": "dianji.zhengli.bazi.ditiansui",
    "bazi.qiongtong": "dianji.zhengli.bazi.qiongtong",
    "bazi.liangtouqian": "dianji.zhengli.bazi.liangtouqian",
    "fengshui.zangshu": "dianji.zhengli.fengshui.zangshu",
    "fengshui.zhaijing": "dianji.zhengli.fengshui.zhaijing",
    "ziwei.ziwei_doushu": "dianji.zhengli.ziwei.ziwei_doushu",
}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dianji.zhengli", description="整理典籍原文数据")
    parser.add_argument("shuming", nargs="*", help=f"要整理的书目，留空则全部：{', '.join(SHUMU)}")
    parser.add_argument("--huancun", default="/tmp/classics_cache")
    args = parser.parse_args(argv)

    mingdan = args.shuming or list(SHUMU)
    if not args.shuming:
        # 不带书名时按各自默认缓存目录运行（两头钳默认 /tmp/ltq_cache）
        args.huancun = None

    cuowu = 0
    for ming in mingdan:
        if ming not in SHUMU:
            print(f"未知书目：{ming}（可选：{', '.join(SHUMU)}）")
            cuowu += 1
            continue
        jiekou = importlib.import_module(SHUMU[ming])
        print(f"==> {ming}")
        if args.huancun is None:
            # 使用模块自己 main 的默认参数
            jieguo = jiekou.main([])
        else:
            jieguo = jiekou.main(["--huancun", args.huancun])
        cuowu += jieguo or 0
    return 1 if cuowu else 0


if __name__ == "__main__":
    raise SystemExit(main())
