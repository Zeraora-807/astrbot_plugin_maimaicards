import re


STANDARD_LINE_COLORS = {
    "1号线": "#E71F24",
    "2号线": "#0167B1",
    "3号线": "#00863E",
    "4号线": "#F79826",
    "5号线": "#C0D92E",
    "6号线": "#C99FCD",
    "7号线": "#F1CC40",
    "8号线": "#64AEE3",
    "S1线": "#BAA284",
}


def normalize_line_name(line_name: str) -> str:
    """Return the canonical line key used by data lookup and color mapping.

    Numeric lines use ``1号线`` while suburban lines use ``S1线``.
    Both ``S1号线`` and ``S1线`` therefore resolve to the same key.
    """
    value = re.sub(r"\s+", "", str(line_name or "")).upper()
    value = value.removeprefix("轨道交通").removeprefix("地铁")

    suburban = re.fullmatch(r"S(\d+)(?:号)?线?", value)
    if suburban:
        return f"S{suburban.group(1)}线"

    numeric = re.fullmatch(r"(\d+)(?:号)?线?", value)
    if numeric:
        return f"{numeric.group(1)}号线"

    return value


def get_line_badge(line_name: str) -> str:
    """Return the compact text shown inside the route badge."""
    canonical = normalize_line_name(line_name)
    if canonical.endswith("号线"):
        return canonical[:-2]
    if canonical.endswith("线"):
        return canonical[:-1]
    return canonical
