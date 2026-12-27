# 问天AI (WenTian AI)

[![Stars](https://img.shields.io/github/stars/timmy1688/wtian?style=social)](https://github.com/timmy1688/wtian/stargazers)
[![Forks](https://img.shields.io/github/forks/timmy1688/wtian?style=social)](https://github.com/timmy1688/wtian/network/members)
[![License](https://img.shields.io/github/license/timmy1688/wtian)](LICENSE)

在线体验：[https://wtian.cloud/](https://wtian.cloud/)（兼容手机端）

一个把**传统命理算法**、**典籍原文**与**大语言模型**结合起来的八字排盘与六爻占卜应用。

排盘、起卦、取用全部由程序依古法推算，结果确定可复现；大模型只在这些结果之上，引用《周易》《滴天髓》《穷通宝鉴》《鬼谷子两头钳》原文做解读。

## 🌟 项目特色

- **代码算、模型讲**：四柱、藏干、十神、旺衰喜用、大运流年、本卦变卦与动爻取用全部由自研算法完成，模型不做任何「心算」
- **引经据典**：内置 64 卦 / 384 爻原文与《滴天髓》《穷通宝鉴》《鬼谷子两头钳》《紫微斗数全书》，按命盘与卦象确定性检索，解读只能引用给定原文
- **紫微斗数**：八字排盘同时排出紫微命盘（十二宫、主星庙旺、四化、大限流年），解读中「紫微参看」一节与子平互相印证
- **八字排盘**：公历 / 农历输入，节气精确定月，五行力量量化、日主旺衰、喜用神、合冲刑害、十年大运与流年
- **六爻占卜**：三枚铜钱摇卦，按朱熹《易学启蒙·考变占》定位应占之辞
- **流式解读**：DeepSeek（OpenAI 兼容协议，可替换其他模型）SSE 流式输出；提示词按「通用 + 领域 + 关注方向」模块组装，配有离线检查与在线评测
- **极简道家风格界面**：玄黑、宋体、留白，桌面与手机端自适应
- **一键部署**：`./deploy.sh` 完成构建、发布与健康检查

## 📸 效果展示

<table>
  <tr>
    <td colspan="2" align="center"><b>首页</b><br><img src="images/screenshots/home.png" alt="首页"></td>
    <td rowspan="3" align="center" width="24%"><b>手机端</b><br><img src="images/screenshots/mobile.png" alt="手机端"></td>
  </tr>
  <tr>
    <td align="center" width="38%"><b>八字排盘</b><br><img src="images/screenshots/bazi-chart.png" alt="八字排盘"></td>
    <td align="center" width="38%"><b>八字解读</b><br><img src="images/screenshots/bazi-reading.png" alt="八字解读"></td>
  </tr>
  <tr>
    <td align="center"><b>六爻起卦</b><br><img src="images/screenshots/gua-cast.png" alt="六爻起卦"></td>
    <td align="center"><b>六爻解读</b><br><img src="images/screenshots/gua-reading.png" alt="六爻解读"></td>
  </tr>
</table>

## 🏗️ 软件架构

```
wtian/
├── api/
│   ├── suanfa/   # 算法层：八字排盘、易经起卦与取用（纯计算）
│   ├── dianji/   # 典籍层：shuju/（纯数据）、yuanwen/（按书读取）、jiansuo/（按领域检索）、zhengli/（离线整理书籍）
│   ├── apps/     # 接口层：路由、请求校验、提示词渲染；ops/auth/admin/ads 为计数的后台功能
│   ├── prompts/  # 提示词模块
│   ├── utils/    # 大模型客户端、SSE、限流、日志
│   └── evals/    # 离线检查与在线评测
├── ui/           # Vue3 前端（Vue CLI + Ant Design Vue）
├── docker/       # 生产部署：docker-compose（api/redis/mysql/nginx）、nginx
├── docs/         # 文档（算法说明）
├── service.sh    # 开发环境：启停、检查、评测、整理数据
└── deploy.sh     # 生产部署：构建镜像、发布、状态
```

### 推理分工：代码算、模型讲

| 环节 | 由谁完成 | 位置 |
|------|----------|------|
| 四柱干支、节气时刻、农历换算 | lunar_python、lunardate | `api/suanfa/lifa.py` |
| 藏干、十神、十二长生、纳音、旬空、五行力量、日主旺衰、喜用、合冲刑害、大运起运、流年 | 自研算法 | `api/suanfa/` |
| 起卦、本卦/变卦推导、动爻取用（朱熹《易学启蒙·考变占》） | 自研算法 | `api/suanfa/qigua.py`、`quyong.py` |
| 紫微斗数排盘（命身宫、十二宫、五行局、十四主星、辅星、四化、大限） | 自研算法 | `api/suanfa/ziwei.py` |
| 典籍原文检索（《周易》《滴天髓》《穷通宝鉴》《两头钳》《葬书》《宅经》《紫微斗数全书》） | 静态数据 + 自研规则 | `api/dianji/` |
| 解读与建议 | DeepSeek | `api/prompts/` |

算法规则、公式与函数位置见 **[docs/算法说明.md](docs/算法说明.md)**。

提示词按「通用规则 + 领域方法 + 关注方向模块」组装（`api/utils/prompting.py`），静态部分在前，可命中上下文缓存；
解读接口支持 SSE 流式输出（`/bazi/fenxi/stream`、`/zhanbu/analyze_hexagram/stream`）。

### 古籍数据

- 《周易》：整理自 [open-iching](https://github.com/john-walks-slow/open-iching)，与 [liuyao-divination](https://github.com/Johnson-Jia/liuyao-divination) 交叉校对。
- 《滴天髓》《穷通宝鉴》《葬书》《宅经》《紫微斗数全书》：取自[维基文库](https://zh.wikisource.org/)，繁转简并删去宿命断语。
- 《鬼谷子两头钳》：据 [enter.tw](https://enter.tw/001.htm) 与[韩国朗月命理学堂](https://nangwol.com/post/4921) 录入本校对。

整理脚本在 `api/dianji/zhengli/`，需安装 `opencc-python-reimplemented`，执行 `./service.sh dianji [书目...]` 重新生成 `api/dianji/shuju/<门类>/<书>.json`。

### 技术栈

- 后端：Python 3.10+、FastAPI、LangChain、Pydantic
- 前端：Vue 3、Vue Router、Ant Design Vue
- 部署：Docker Compose（redis + mysql + api + nginx）；页面打进 api 镜像，nginx 负责反代
- LLM：DeepSeek（通过 `DEEPSEEK_API_KEY` 配置，兼容 OpenAI 协议模型）

## 🚀 快速开始

开发用 `./service.sh`，生产发布用 `./deploy.sh`，`--help` 可看用法。

### 本地开发

```bash
cd api && pip install -r requirements.txt && cd ..
cp api/.env.example api/.env   # 填写 DEEPSEEK_API_KEY
./service.sh start             # 拉起 Redis/MySQL 开发容器、后端、前端；默认管理员 admin / admin123
./service.sh status            # 查看状态与访问地址（前端 :8080，接口 :8000/docs）
./service.sh logs api          # 跟踪日志（api 或 ui）
./service.sh check             # 离线检查
./service.sh eval --judge      # 在线评测
./service.sh stop              # 停止后端与前端
```

登录入口：`http://<本机IP>:8080/login`。管理员在同一入口登录后可进入 `/admin` 后台；开发环境默认管理员
`admin` / `admin123`（可用 `ADMIN_USER`、`ADMIN_PASSWORD` 覆盖）。

### 服务器部署

1. 在服务器部署目录创建 `.env`（参考 `docker/.env.example`），填写 MySQL、Redis、`ADMIN_USER`、
   `ADMIN_PASSWORD_HASH`（在 `api` 目录执行 `python -m apps.auth.mima 你的密码` 生成）等配置
2. 本地 `cp .deploy.env.example .deploy.env`，填写服务器地址与 SSH 端口
3. 执行发布：

```bash
./deploy.sh            # 构建前端并打进镜像 → 发布 → 更新 compose / nginx → 检查状态
./deploy.sh api TAG    # 只切换镜像版本
./deploy.sh status     # 容器状态与接口连通性
```

后台在 `/admin`：会员在后台开通，登录后 AI 解读不限次数；四个广告位（`home_top`、`bazi_result`、
`gua_result`、`reading_bottom`）在后台配置，按启用与起止时间展示。登录态存在 HttpOnly Cookie 里，库中只存令牌摘要。

`/ops` 不在导航里，默认仅服务器本机可访问，需在 `~/nginx/conf/ops-allow.conf` 添加允许的 IP 后重载 nginx。

回滚：把服务器 `.env` 中的 `API_TAG` 改回旧版本并执行 `sudo docker compose up -d`。

## 📖 使用说明

**八字**：选择公历或农历、性别、出生日期与时辰、关注方向 → 「开始排盘」查看四柱、五行、大运 → 「详批命盘」获取解读。

**六爻**：选择性别与占卜事项，可填写具体问题 → 「诚心起卦」得到本卦、变卦与动爻 → 「解卦」获取解读。

解读每个 IP 每日有次数限制（`ACCESS_LIMIT_PER_DAY`），管理员与登录会员不受限制；内容仅供娱乐参考。

## 🤝 参与贡献

欢迎提交 Issue 或 PR。Fork 本仓库后新建特性分支开发，提交 Pull Request 即可。

## 📄 许可证

[MIT License](LICENSE)
