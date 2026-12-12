# astrbot_plugin_maimaicards

基于 AstrBot 和 MaiJ 查卡器 API 的舞萌机厅排卡插件，当前聚焦合肥机厅人数查询、更新、公告、趋势和地铁沿线机厅展示。

## 功能

- `机厅名 +2` / `机厅名 -1` / `机厅名 ++` / `机厅名 --`：增减当前机厅人数
- `机厅名 3卡`：直接设置当前人数
- `机厅名几人` / `机厅名j` / `查询 机厅名`：查询单个机厅详情图
- `机厅几人` / `机厅列表` / `jtj` / `jtlb`：查看全市机厅人数排行图
- `看公告`：查看有公告的机厅
- `写公告 机厅名 内容`：发布机厅公告
- `续期 机厅名 公告ID`：续期公告
- `stat 机厅名`：查看文本趋势统计
- `趋势 机厅名` / `trend 机厅名`：生成趋势图
- `地铁 1` / `地铁 1号线`：查看地铁沿线机厅

## 配置

在 AstrBot 插件配置中设置：

- `bot_name`：输出中显示的 Bot 名称，默认 `Bot`
- `maij_token`：MaiJ 查卡器 API Token，必填；所有接口均强制鉴权

Token 申请方式及接口说明见 [MaiJ 官方开发文档](https://docs.argonariod.tech/maij/)。

## 依赖

### 运行环境

- Python 3.12 或更高版本
- AstrBot（插件宿主，需先完成安装并可正常启动）
- MaiJ API Token（必填）
- 可访问 MaiJ API 和趋势图所引用的 ECharts CDN 的网络环境

### Python 依赖

| 依赖 | 最低版本 | 用途 |
| --- | --- | --- |
| `aiohttp` | 3.12.0 | 异步请求 MaiJ API |
| `jinja2` | 3.1.0 | 渲染机厅、排行和地铁 HTML 模板 |
| `playwright` | 1.52.0 | 使用无头浏览器将 HTML 渲染为图片 |

安装全部 Python 运行依赖：

```bash
pip install -r requirements.txt
```

### 浏览器依赖

图片输出依赖 Playwright Chromium。安装 Python 包后还需要执行：

```bash
python -m playwright install chromium
```

在部分 Linux 或容器环境中，可以同时安装 Chromium 所需的系统库：

```bash
python -m playwright install --with-deps chromium
```

如果镜像较精简，需额外确认已安装 Chromium 运行所需的 NSS/NSPR 库和字体：

```bash
apt-get update
apt-get install -y \
  libnspr4 \
  libnss3 \
  fontconfig \
  fonts-noto-cjk \
  fonts-noto-color-emoji
fc-cache -fv
```

其中：

- `libnspr4`：Chromium 使用的 NSPR 运行库
- `libnss3`：Chromium 的 NSS 安全与证书运行库
- `fontconfig`：Linux 字体发现和缓存工具
- `fonts-noto-cjk`：中文、日文和韩文字形，避免图片中的中文变成方框
- `fonts-noto-color-emoji`：为公告等内容提供 Emoji 字形

如使用自定义 `.ttf`、`.otf` 或 `.ttc` 字体文件，可将其复制到系统字体目录后刷新缓存：

```bash
mkdir -p /usr/local/share/fonts/maimaicards
cp /path/to/fonts/* /usr/local/share/fonts/maimaicards/
fc-cache -fv
```

可通过以下命令确认中文字体和依赖库已经可用：

```bash
fc-match "Noto Sans CJK SC"
ldconfig -p | grep -E "libnspr4|libnss3"
```

### 开发与测试依赖

运行项目测试和静态检查时还需要：

| 依赖 | 用途 |
| --- | --- |
| `pytest` | 运行 API 契约测试 |
| `ruff` | Python 静态检查 |

```bash
pip install pytest ruff
pytest -q
ruff check .
```

Python 标准库依赖包括 `asyncio`、`datetime`、`json`、`os`、`pathlib`、`re`、`tempfile`、`typing` 和 `urllib.parse`，无需额外安装。

## 项目结构

```text
command/      AstrBot 命令处理
libraries/    MaiJ API、地铁数据、模板渲染、Playwright 截图
static/       地铁线路 JSON 数据
templates/    图片输出用 HTML 模板
```

## MaiJ 连接与重试

升级时请先更新依赖（aiohttp 3.12.0 起支持这里使用的客户端中间件）。插件首次请求时创建连接池，最多并发使用 8 条连接，卸载时关闭。各次请求使用当前 Token，不保留 Cookie，不跟随重定向。

查询收到 502、503、504 时最多额外请求一次，共用 20 秒超时。人数调整和公告写操作禁止自动重发，包括底层对 PUT 的断线重试。写入时若断线，服务端可能已经受理，请先查询现状。

在仓库根目录执行 `python -m unittest discover -s tests -v`，测试仅连接本地模拟服务。
