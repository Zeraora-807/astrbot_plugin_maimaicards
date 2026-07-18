from pathlib import Path
import base64
from datetime import datetime
import random

from jinja2 import Environment, FileSystemLoader


TEMPLATE_DIR = Path(__file__).parent.parent / "templates"
LOGO_PATH = Path(__file__).parent.parent / "logo.png"


def _load_logo_data_uri() -> str:
    """把 logo 内嵌到 HTML，避免 Playwright about:blank 无法解析相对路径。"""
    if not LOGO_PATH.exists():
        return ""
    try:
        b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    except Exception:
        return ""


_LOGO_DATA_URI = _load_logo_data_uri()

# 子色池刻意来自自然光、食物与城市材料，不用常见的霓虹紫蓝渐变。
# 每一套都含背景纸色，毛玻璃在不同情绪下仍然有足够的明暗层次。
_PALETTE_POOLS = {
    "dawn": [
        {"name": "桃雾晨曦", "primary": "#D96C75", "accent": "#F0A36A", "highlight": "#7FA6A1", "paper": "#F5E9E3"},
        {"name": "杏仁天光", "primary": "#C97963", "accent": "#E8B86D", "highlight": "#73989B", "paper": "#F3E9DC"},
        {"name": "海盐日出", "primary": "#B96872", "accent": "#E7A675", "highlight": "#6D9A91", "paper": "#F1E6E1"},
    ],
    "morning": [
        {"name": "青柚露水", "primary": "#3D8B7D", "accent": "#D7A84B", "highlight": "#D7785B", "paper": "#E9F0E8"},
        {"name": "苔庭晴光", "primary": "#517C68", "accent": "#D19B52", "highlight": "#B96555", "paper": "#EBEFE5"},
        {"name": "湖畔白茶", "primary": "#477E83", "accent": "#C9A45A", "highlight": "#C87561", "paper": "#E7EFEC"},
    ],
    "noon": [
        {"name": "柠檬汽水", "primary": "#287F87", "accent": "#E3A93F", "highlight": "#D45E4C", "paper": "#E8F1ED"},
        {"name": "蓝晒海风", "primary": "#397B91", "accent": "#D9A248", "highlight": "#C75F55", "paper": "#E7EEF0"},
        {"name": "橄榄日影", "primary": "#667B43", "accent": "#D69A38", "highlight": "#B95E4B", "paper": "#EEF0E2"},
    ],
    "sunset": [
        {"name": "柿子晚霞", "primary": "#C85D45", "accent": "#E7A34B", "highlight": "#725B73", "paper": "#F3E2D8"},
        {"name": "玫瑰暮云", "primary": "#B95861", "accent": "#D99158", "highlight": "#665A79", "paper": "#F0DFDD"},
        {"name": "落日砖墙", "primary": "#B85C44", "accent": "#D8A055", "highlight": "#596D72", "paper": "#EFE1D5"},
    ],
    "night": [
        {"name": "靛夜金灯", "primary": "#3F5873", "accent": "#D49A45", "highlight": "#9A5F63", "paper": "#E6E7E8"},
        {"name": "雨夜车窗", "primary": "#405F68", "accent": "#C58A4B", "highlight": "#8D5D6F", "paper": "#E2E7E6"},
        {"name": "月下松烟", "primary": "#455E55", "accent": "#C69A59", "highlight": "#795D69", "paper": "#E5E7E1"},
    ],
    "quiet": [
        {"name": "空场薄荷", "primary": "#4F8A7B", "accent": "#C9A35B", "highlight": "#A76E63", "paper": "#EAF0EA"},
        {"name": "无人站台", "primary": "#5D7E87", "accent": "#C4A269", "highlight": "#9A6B60", "paper": "#E9EDEC"},
    ],
    "lively": [
        {"name": "橘子唱片", "primary": "#C66A45", "accent": "#E0A33E", "highlight": "#467B76", "paper": "#F1E5D9"},
        {"name": "周末果市", "primary": "#B95D52", "accent": "#D8A442", "highlight": "#4D7B69", "paper": "#F0E5DB"},
    ],
    "crowded": [
        {"name": "红砖热浪", "primary": "#B84F43", "accent": "#D78336", "highlight": "#4E6D68", "paper": "#F0DFD6"},
        {"name": "剧场散场", "primary": "#A84F55", "accent": "#CF8A3E", "highlight": "#4F6872", "paper": "#EEDDDD"},
    ],
}


def _time_pool(hour: int) -> str:
    if 5 <= hour < 8:
        return "dawn"
    if 8 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "noon"
    if 17 <= hour < 20:
        return "sunset"
    return "night"


def _crowd_pool(total_count: int) -> str:
    if total_count <= 10:
        return "quiet"
    if total_count <= 35:
        return "lively"
    return "crowded"


def get_palette(total_count=None, basis="time", now=None, rng=None) -> dict:
    """先按查询时间或总人数进入子色池，再在池内抽取一套完整配色。"""
    now = now or datetime.now()
    rng = rng or random.SystemRandom()
    if basis == "crowd" and total_count is not None:
        pool_name = _crowd_pool(max(0, int(total_count)))
    else:
        pool_name = _time_pool(now.hour)

    palette = dict(rng.choice(_PALETTE_POOLS[pool_name]))
    palette["pool"] = pool_name
    palette["primary_ink"] = _darken_hex(palette["primary"], 0.32)
    palette["primary_soft"] = _hex_alpha(palette["primary"], 0.14)
    palette["accent_soft"] = _hex_alpha(palette["accent"], 0.16)
    palette["highlight_soft"] = _hex_alpha(palette["highlight"], 0.14)
    return palette


def _darken_hex(hex_color: str, factor: float) -> str:
    c = (hex_color or "").lstrip("#")
    if len(c) != 6:
        return hex_color
    try:
        rgb = [int(c[index:index + 2], 16) for index in (0, 2, 4)]
    except ValueError:
        return hex_color
    rgb = [int(channel * (1 - factor)) for channel in rgb]
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def _hex_alpha(hex_color: str, alpha: float) -> str:
    c = (hex_color or "").lstrip("#")
    if len(c) != 6:
        return hex_color
    try:
        r, g, b = [int(c[index:index + 2], 16) for index in (0, 2, 4)]
    except ValueError:
        return hex_color
    return f"rgba({r}, {g}, {b}, {alpha})"


env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=True)


def render_template(template_name: str, data: dict = None) -> str:
    data = dict(data or {})
    data.setdefault("logo_data_uri", _LOGO_DATA_URI)
    total_count = data.get("total_count")
    palette_basis = data.pop("palette_basis", "time")
    data.setdefault("palette", get_palette(total_count, palette_basis))
    return env.get_template(template_name).render(**data)
