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
- `maij_token`：MaiJ 查卡器 API Token，可为空

管理员 ID 仍从 AstrBot 主配置的 `admins_id` 读取。

## 依赖

```bash
pip install -r requirements.txt
python -m playwright install chromium
apt install -y libnspr4 libnss3
```

当前 Python 依赖只保留实际使用的：`aiohttp`、`jinja2`、`playwright`。

## 项目结构

```text
command/      AstrBot 命令处理
libraries/    MaiJ API、地铁数据、模板渲染、Playwright 截图
static/       地铁线路 JSON 数据
templates/    图片输出用 HTML 模板
```
